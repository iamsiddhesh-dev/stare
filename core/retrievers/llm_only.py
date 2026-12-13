"""LLM-only: the shared prompt with no context block. The floor every retriever must clear."""

from collections.abc import Sequence
from typing import Any


class LLMOnly:
    uses_llm = True

    def context(self, facts: Sequence[str]) -> tuple[str | None, dict[str, Any]]:
        return None, {}
