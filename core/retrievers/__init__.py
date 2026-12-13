"""Systems differ only in the context block they add to the shared prompt (core/prompts.py)."""

from typing import Any


def make_system(name: str, params: dict[str, Any]):
    if name == "llm_only":
        from core.retrievers.llm_only import LLMOnly

        return LLMOnly(**params)
    if name in ("rag", "knn"):
        from core.retrievers.rag import KNNVote, VectorRAG

        return VectorRAG(**params) if name == "rag" else KNNVote(**params)
    if name in ("graph", "graph_vote"):
        from core.retrievers.graph import GraphRAG, GraphVote

        return GraphRAG(**params) if name == "graph" else GraphVote(**params)
    raise ValueError(f"unknown system {name!r}")
