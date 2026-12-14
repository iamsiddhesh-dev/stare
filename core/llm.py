"""One OpenAI-compatible chat client for every system, with an on-disk cache.

Every call is keyed by sha256(model + messages + params) and stored as one JSON file under
bench/cache/. The cache is committed, so a rerun of the benchmark replays the same answers with
no API key. Latency is the wall-clock time of the HTTP call only: rate-limit sleeps and cache
hits are never counted as latency, and cache hits are flagged so the runner can report both.
"""

import hashlib
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "bench" / "cache"

PROVIDERS = {
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "key_env": "GEMINI_API_KEY",
        "min_interval": 6.5,  # free tier: about 10 requests a minute
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "key_env": "GROQ_API_KEY",
        "min_interval": 2.1,  # free tier: about 30 requests a minute
    },
}


class CacheMiss(RuntimeError):
    """Raised in offline mode when an answer is not in the cache."""


@dataclass
class Reply:
    text: str
    prompt_tokens: int
    completion_tokens: int
    latency_s: float | None  # None for a cache hit (it was measured once, when first called)
    cached: bool
    first_latency_s: float | None = None  # the latency recorded when the answer was first fetched


def cache_key(model: str, messages: list[dict[str, str]], params: dict[str, Any]) -> str:
    payload = json.dumps(
        {"model": model, "messages": messages, "params": params},
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def cache_path(key: str, cache_dir: Path = CACHE_DIR) -> Path:
    # Two-level fan-out keeps directories small and diffs readable.
    return cache_dir / key[:2] / f"{key}.json"


@dataclass
class LLM:
    model: str
    provider: str = "gemini"
    temperature: float = 0.0
    json_mode: bool = True
    offline: bool = False  # never call the API: a cache miss is an error
    refresh: bool = False  # ignore the cache and call the API (the answer is re-cached)
    cache_dir: Path = CACHE_DIR
    min_interval: float | None = None
    max_retries: int = 6
    timeout: float | None = None  # seconds per HTTP call; None keeps the client default
    _client: Any = field(default=None, init=False, repr=False)
    _last_call: float = field(default=0.0, init=False, repr=False)
    calls_made: int = field(default=0, init=False)

    @property
    def params(self) -> dict[str, Any]:
        # 0 and 0.0 must hash the same: a whole number is stored as an int (as YAML gives it).
        t = float(self.temperature)
        params: dict[str, Any] = {"temperature": int(t) if t.is_integer() else t}
        if self.json_mode:
            params["response_format"] = {"type": "json_object"}
        return params

    def _get_client(self):
        if self._client is None:
            from dotenv import load_dotenv
            from openai import OpenAI

            load_dotenv(ROOT / ".env")
            spec = PROVIDERS[self.provider]
            key = os.environ.get(spec["key_env"])
            if not key:
                raise RuntimeError(f"{spec['key_env']} is not set (see .env.example)")
            # Retries are ours (with backoff that respects the free-tier limits).
            extra = {} if self.timeout is None else {"timeout": self.timeout}
            self._client = OpenAI(base_url=spec["base_url"], api_key=key, max_retries=0, **extra)
        return self._client

    def _wait_for_slot(self) -> None:
        interval = self.min_interval
        if interval is None:
            interval = PROVIDERS[self.provider]["min_interval"]
        wait = self._last_call + interval - time.monotonic()
        if wait > 0:
            time.sleep(wait)

    def chat(self, messages: list[dict[str, str]]) -> Reply:
        key = cache_key(self.model, messages, self.params)
        path = cache_path(key, self.cache_dir)
        if path.exists() and not self.refresh:
            entry = json.loads(path.read_text(encoding="utf-8"))
            return Reply(
                text=entry["text"],
                prompt_tokens=entry["prompt_tokens"],
                completion_tokens=entry["completion_tokens"],
                latency_s=None,
                cached=True,
                first_latency_s=entry.get("latency_s"),
            )
        if self.offline:
            raise CacheMiss(f"no cached answer for {key[:12]} (model {self.model})")
        return self._call(messages, key, path)

    def _call(self, messages: list[dict[str, str]], key: str, path: Path) -> Reply:
        import openai

        client = self._get_client()
        for attempt in range(self.max_retries + 1):
            self._wait_for_slot()
            started = time.monotonic()
            self._last_call = started
            try:
                response = client.chat.completions.create(
                    model=self.model, messages=messages, **self.params
                )
            except (openai.RateLimitError, openai.APIConnectionError, openai.InternalServerError):
                if attempt == self.max_retries:
                    raise
                time.sleep(min(120, 10 * 2**attempt))  # 10, 20, 40 ... seconds
                continue
            latency = time.monotonic() - started
            self.calls_made += 1
            text = response.choices[0].message.content or ""
            usage = response.usage
            # The prompt itself is not stored: the code rebuilds it, and the key proves it matched.
            entry = {
                "model": self.model,
                "params": self.params,
                "text": text,
                "prompt_tokens": usage.prompt_tokens if usage else 0,
                "completion_tokens": usage.completion_tokens if usage else 0,
                "latency_s": round(latency, 3),
            }
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(entry, ensure_ascii=False, indent=1), encoding="utf-8")
            return Reply(
                text=text,
                prompt_tokens=entry["prompt_tokens"],
                completion_tokens=entry["completion_tokens"],
                latency_s=latency,
                cached=False,
                first_latency_s=latency,
            )
        raise AssertionError("unreachable")
