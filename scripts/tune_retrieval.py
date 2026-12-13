"""Pick the case retriever and k for RAG without spending LLM calls.

For every case of the full dev split (1,000), retrieve the top 50 training cases with each
retriever, then score similarity-weighted label voting (bench/metrics.py, LexGLUE convention)
over a grid of k and vote thresholds. The retriever whose neighbours carry the most label
signal is the one the RAG prompt (and P2's graph seeds) should start from. Dev only.

    uv run python scripts/tune_retrieval.py [--retrievers tfidf bge hybrid]
"""

import argparse
import json
import time
from pathlib import Path

from bench import metrics
from bench.run import load_cases, load_config
from core.prompts import truncate_facts
from core.retrievers.rag import Retriever, vote

OUT = Path(__file__).resolve().parents[1] / "bench" / "results" / "retrieval_tuning.json"
KS = [1, 3, 5, 10, 20, 30, 50]
THRESHOLDS = [0.2, 0.3, 0.4, 0.5]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--retrievers", nargs="+", default=["tfidf", "bge", "hybrid"])
    args = parser.parse_args()
    budget = load_config()["facts_max_chars"]
    cases = load_cases("dev")
    results = json.loads(OUT.read_text()) if OUT.exists() else {}
    for kind in args.retrievers:
        retriever = Retriever(kind)
        started = time.time()
        neighbours = [retriever.cases(truncate_facts(c["facts"], budget), max(KS)) for c in cases]
        print(f"{kind}: retrieved in {time.time() - started:.0f}s", flush=True)
        grid = []
        for k in KS:
            for threshold in THRESHOLDS:
                row = {"k": k, "threshold": threshold}
                for task in ("b", "a"):
                    preds = []
                    for found in neighbours:
                        ids, scores = [c for c, _ in found[:k]], [s for _, s in found[:k]]
                        shares = vote(ids, scores, task)
                        preds.append([lab for lab, s in shares.items() if s >= threshold])
                    s = metrics.score([c[f"gold_{task}"] for c in cases], preds)
                    row[f"{task}_micro"] = round(s["micro_f1"], 4)
                    row[f"{task}_macro"] = round(s["macro_f1"], 4)
                grid.append(row)
        # Recall@k: share of gold B labels present among the top-k neighbours' labels.
        recall = {}
        for k in KS:
            hit = total = 0
            for case, found in zip(cases, neighbours, strict=True):
                ids = [c for c, _ in found[:k]]
                seen = {lab for lab, s in vote(ids, [1.0] * len(ids), "b").items() if s > 0}
                hit += len(set(case["gold_b"]) & seen)
                total += len(case["gold_b"])
            recall[k] = round(hit / total, 4)
        best = max(grid, key=lambda r: r["b_micro"])
        results[kind] = {"grid": grid, "label_recall_b": recall, "best_b_micro": best}
        print(f"  best for B micro: {best}")
        print(f"  label recall (B) by k: {recall}", flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=1) + "\n")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
