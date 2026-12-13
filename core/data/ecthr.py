"""LexGLUE ECtHR: facts of a European Court of Human Rights case -> Convention articles.

Task "a" is the articles the court found violated, task "b" the articles the applicant alleged.
Source: https://huggingface.co/datasets/coastalcph/lex_glue (CC BY 4.0).
"""

from collections.abc import Iterable, Mapping, Sequence
from functools import cache
from pathlib import Path
from typing import Any, TypedDict

REPO = "coastalcph/lex_glue"
REVISION = "c23fdff1a6bf74e0e1a71cb86f1e781d37da888c"  # pinned so every run sees the same rows
CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "hf"

TASKS = {"a": "ecthr_a", "b": "ecthr_b"}
SPLITS = {"train": "train", "dev": "validation", "test": "test"}


class Case(TypedDict):
    id: int  # position in the split
    facts: list[str]
    labels: list[str]  # article names such as "3" or "P1-1"; may be empty


def to_cases(rows: Iterable[Mapping[str, Any]], label_names: Sequence[str]) -> list[Case]:
    """Turn raw dataset rows into cases, naming each label index."""
    return [
        Case(id=i, facts=list(row["text"]), labels=[label_names[j] for j in row["labels"]])
        for i, row in enumerate(rows)
    ]


@cache
def _dataset(task: str, split: str):
    from datasets import load_dataset  # slow import; keep it out of pure helpers

    return load_dataset(
        REPO, TASKS[task], split=SPLITS[split], revision=REVISION, cache_dir=str(CACHE_DIR)
    )


def label_names(task: str, split: str = "test") -> list[str]:
    return list(_dataset(task, split).features["labels"].feature.names)


def load_split(task: str, split: str) -> list[Case]:
    """Load task "a" or "b", split "train", "dev" or "test"."""
    if task not in TASKS or split not in SPLITS:
        raise ValueError(f"task must be one of {list(TASKS)} and split one of {list(SPLITS)}")
    return to_cases(_dataset(task, split), label_names(task, split))
