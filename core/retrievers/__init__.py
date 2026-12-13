"""Systems differ only in the context block they add to the shared prompt (core/prompts.py)."""

from typing import Any


def make_system(name: str, params: dict[str, Any]):
    if name == "llm_only":
        from core.retrievers.llm_only import LLMOnly

        return LLMOnly(**params)
    if name in ("rag", "knn"):
        from core.retrievers.rag import KNNVote, VectorRAG

        return VectorRAG(**params) if name == "rag" else KNNVote(**params)
    raise ValueError(f"unknown system {name!r}")
