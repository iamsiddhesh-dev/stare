"""Plug our cached OpenAI-compatible client into SelfGraph's extraction.

SelfGraph accepts any object with an async ``generate(system=, user=, output=)`` method as its
LLM. Routing extraction through ``core.llm.LLM`` gives it the same guarantees as the benchmark:
every answer is cached on disk (keyed by model + prompt hash), so a rebuild of the graph replays
the same extraction for free and offline, and the build cost is counted call by call.
"""

import asyncio
import json
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from core.llm import LLM

ROOT = Path(__file__).resolve().parents[2]
BUILD_CACHE = ROOT / "bench" / "cache_build"  # committed: the graph rebuilds offline


def _schema_hint(output: type[BaseModel]) -> str:
    return (
        "Answer with one JSON object and nothing else. It must validate against this JSON "
        f"schema:\n{json.dumps(output.model_json_schema(), separators=(',', ':'))}"
    )


class CachedExtractionLLM:
    """SelfGraph LLM client backed by core.llm (disk cache, rate limit, token counts)."""

    concurrency = 1  # the free tier allows about 10 requests a minute: run calls one by one

    def __init__(self, model: str, provider: str = "gemini", offline: bool = False):
        self.llm = LLM(model=model, provider=provider, offline=offline, cache_dir=BUILD_CACHE)
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.calls = 0  # answers used (fresh + cached)
        self.failures = 0

    async def generate(self, *, system: str, user: str, output: type[BaseModel]) -> Any:
        messages = [
            {"role": "system", "content": f"{system}\n\n{_schema_hint(output)}"},
            {"role": "user", "content": user},
        ]
        reply = await asyncio.to_thread(self.llm.chat, messages)
        self.calls += 1
        self.prompt_tokens += reply.prompt_tokens
        self.completion_tokens += reply.completion_tokens
        text = reply.text
        match = re.search(r"\{.*\}", text, re.DOTALL)
        try:
            return output.model_validate_json(match.group(0) if match else text)
        except (ValidationError, ValueError):
            self.failures += 1
            return output()  # an unreadable answer extracts nothing rather than failing the build
