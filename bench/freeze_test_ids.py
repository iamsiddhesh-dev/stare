"""Freeze the benchmark's test subset before any system exists.

Samples 300 case ids from the official LexGLUE ECtHR test split (same ids for tasks A and B) and
writes bench/test_ids.json. An existing file is checked, never overwritten.
"""

import hashlib
import json
import random
from collections import Counter
from pathlib import Path

from core.data import ecthr

SEED = 42
COUNT = 300
OUTPUT = Path(__file__).resolve().parent / "test_ids.json"


def facts_digest(cases: list[ecthr.Case]) -> str:
    """A content hash of the split, independent of how it was downloaded or cached."""
    payload = json.dumps([case["facts"] for case in cases], ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()


def sample_ids(population: int) -> list[int]:
    return sorted(random.Random(SEED).sample(range(population), COUNT))


def print_distribution(task: str, cases: list[ecthr.Case], ids: list[int]) -> None:
    sample = [cases[i] for i in ids]
    print(f"\ntask {task}: share of cases per label, full test ({len(cases)}) vs sample ({COUNT})")
    full_counts = Counter(label for case in cases for label in case["labels"])
    sample_counts = Counter(label for case in sample for label in case["labels"])
    for name in ecthr.label_names(task):
        full_share = full_counts[name] / len(cases)
        print(f"  {name:>5}  {full_share:6.1%}  {sample_counts[name] / len(sample):6.1%}")
    full_empty = sum(not case["labels"] for case in cases) / len(cases)
    sample_empty = sum(not case["labels"] for case in sample) / len(sample)
    print(f"   none  {full_empty:6.1%}  {sample_empty:6.1%}")


def main() -> None:
    splits = {task: ecthr.load_split(task, "test") for task in ecthr.TASKS}
    facts = facts_digest(splits["a"])
    if facts_digest(splits["b"]) != facts:
        raise SystemExit("tasks a and b do not list the same cases in the same order")

    ids = sample_ids(len(splits["a"]))
    frozen = {
        "dataset": ecthr.REPO,
        "revision": ecthr.REVISION,
        "split": "test",
        "tasks": list(ecthr.TASKS.values()),
        "split_size": len(splits["a"]),
        "facts_sha256": facts,
        "seed": SEED,
        "sampler": "sorted(random.Random(seed).sample(range(split_size), count))",
        "count": len(ids),
        "ids": ids,
    }

    if OUTPUT.exists():
        if json.loads(OUTPUT.read_text(encoding="utf-8")) != frozen:
            raise SystemExit(
                f"{OUTPUT.name} differs from what this code would produce; not touched"
            )
        print(f"{OUTPUT.name} already frozen and matches")
    else:
        OUTPUT.write_bytes((json.dumps(frozen, indent=2) + "\n").encode())
        print(f"froze {len(ids)} ids to {OUTPUT}")

    for task, cases in splits.items():
        print_distribution(task, cases, ids)


if __name__ == "__main__":
    main()
