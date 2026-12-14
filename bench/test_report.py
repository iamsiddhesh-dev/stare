"""bench/results/test.md: the frozen systems on the frozen test ids, replayed from the cache.

    uv run python -m bench.test_report      # no API key; graph_rag needs HydraDB and the graph

The cases reported are the longest prefix of bench/test_ids.json that both rag and graph_rag have
completed (pre-registered); llm_only is added when it covers the same prefix.
"""

import argparse
import json
from typing import Any

from bench import metrics
from bench import run as bench_run
from bench.final_run import FREEZE, TAG

HEADLINE = ["rag", "graph_rag"]  # both define the reported case count
SYSTEMS = ["llm_only", *HEADLINE]
PAIRS = [("rag", "graph_rag"), ("llm_only", "rag"), ("llm_only", "graph_rag")]
OUTPUT = bench_run.RESULTS / "test.md"


def completed_prefix(records: list[dict[str, Any]], system: str) -> int:
    """How many ids from the start of the frozen order have a logged test run for a system."""
    done: set[int] = set()
    for r in records:
        if r["split"] == "test" and r["final"] and r["system"] == system and r["tag"] == TAG:
            done.update(range(r["offset"], r["offset"] + r["n"]))
    n = 0
    while n in done:
        n += 1
    return n


def replay(system: str, n: int, config: dict[str, Any]) -> dict[str, Any]:
    args = argparse.Namespace(
        system=system, set=None, ids="dev", split="test", tag=TAG, limit=n, offset=0,
        final=True, offline=True, refresh=False, model=None, provider=None, quiet=True,
    )  # fmt: skip
    return bench_run.run(args, config, log=False)


def pct(x: float) -> str:
    return f"{100 * x:.1f}"


def cell(task: dict[str, Any], name: str) -> str:
    low, high = task[f"{name}_ci"]
    return f"{pct(task[name + '_f1'])} [{pct(low)}, {pct(high)}]"


def paired_rows(records: dict[str, dict[str, Any]]) -> list[str]:
    out = []
    for base, new in PAIRS:
        if base not in records or new not in records:
            continue
        a_rows, b_rows = records[base]["_rows"], records[new]["_rows"]
        if [r["id"] for r in a_rows] != [r["id"] for r in b_rows]:
            raise SystemExit(f"{base} and {new} are not on the same cases")
        for task in ("b", "a"):
            gold = [r[f"gold_{task}"] for r in a_rows]
            test = metrics.paired_bootstrap(
                gold,
                [r[f"pred_{task}"] for r in a_rows],
                [r[f"pred_{task}"] for r in b_rows],
            )
            cells = [
                f"{100 * t['delta']:+.1f} [{100 * t['ci_low']:+.1f}, {100 * t['ci_high']:+.1f}], "
                f"p={t['p_value']:.3f}"
                for t in (test["micro_f1"], test["macro_f1"])
            ]
            pairs = zip(a_rows, b_rows, strict=True)
            differ = sum(x[f"pred_{task}"] != y[f"pred_{task}"] for x, y in pairs)
            out.append(
                f"| {new} − {base} | ECtHR-{task.upper()} | {cells[0]} | {cells[1]} | {differ} |"
            )
    return out


def report(records: dict[str, dict[str, Any]], n: int, total: int, model: str) -> str:
    lines = [
        "# Test results (LexGLUE ECtHR, frozen test ids)",
        "",
        f"**N = {n} of the {total} frozen test cases** (`bench/test_ids.json`, seed 42, frozen "
        f"before any system existed). Model `{model}`, temperature 0, one call per case for both "
        f"tasks. Prompts and configs frozen at `{FREEZE}` before the first test call; each system "
        "was run once. Micro / macro F1 in %, with 95% bootstrap CI (1,000 resamples, seed 0). "
        "ECtHR-B micro-F1 is the pre-registered headline. Regenerated offline by `make eval`.",
        "",
        "| system | cases | **ECtHR-B micro** | ECtHR-B macro | ECtHR-A micro | ECtHR-A macro | "
        "tokens / question | cost / question (paid price; actual $0) | p50 / p95 latency s | "
        "answers repaired / unreadable |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for system, r in records.items():
        b, a = r["ecthr_b"], r["ecthr_a"]
        lines.append(
            f"| {system} | {r['n']} | {cell(b, 'micro')} | {cell(b, 'macro')} | "
            f"{cell(a, 'micro')} | {cell(a, 'macro')} | {r['tokens_per_case']:,.0f} | "
            f"${r['cost_usd_paid_tier'] / r['n']:.5f} | "
            f"{r['latency_p50_s']} / {r['latency_p95_s']} | "
            f"{r['parse_repaired']} / {r['parse_failures']} |"
        )
    lines += [
        "",
        "Latency is the wall time of the model API call only (retrieval and rate-limit waits "
        "excluded).",
        "",
        "## Paired bootstrap (same cases)",
        "",
        "p is one-sided: the share of 1,000 resamples in which the first-named system does **not** "
        "beat the second (near 1 means it trails).",
        "",
        "| comparison | task | delta micro (95% CI, p) | delta macro (95% CI, p) | "
        "cases with different labels |",
        "|---|---|---|---|---|",
        *paired_rows(records),
        "",
        "## Published reference points (not directly comparable)",
        "",
        "These numbers were measured on other case sets (the full 1,000-case test split, or "
        "1,000 cases for ChatGPT), with other models and prompts. They give scale, not a ranking.",
        "",
        "| published system (test) | ECtHR-B micro / macro | ECtHR-A micro / macro |",
        "|---|---|---|",
        "| random | 15.0 / 12.5 | 12.2 / 10.3 |",
        "| ChatGPT zero-shot (arXiv 2304.12202) | 62.8 / 55.3 | 55.3 / 50.6 |",
        "| TF-IDF + SVM (LexGLUE) | 73.0 / 63.8 | 62.6 / 48.9 |",
        "| Legal-BERT, fine-tuned (LexGLUE) | 80.4 / 74.7 | 70.0 / 64.0 |",
        "| RoBERTa-large, fine-tuned (LexGLUE README) | - | 73.8 / 67.6 |",
        "",
        "## Supplementary: as-of date check (our own, not part of LexGLUE)",
        "",
        "33 questions generated by code from the official Protocol 14 and 15 texts, frozen before "
        "any run; same model for both (`gemini-3.1-flash-lite`, not the model above), same prompt "
        "and documents. Graph 33/33 (100%) vs vector RAG 21/33 (63.6%), sign test p = 0.0005. "
        "Caveat (`docs/adr/0011`): the graph's dated rules were written from the same clauses the "
        "questions come from. Details: [asof.md](asof.md), `make asof`.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    config = bench_run.load_config()
    total = json.loads((bench_run.BENCH / "test_ids.json").read_text(encoding="utf-8"))["count"]
    with bench_run.RUNS_LOG.open(encoding="utf-8") as f:
        logged = [json.loads(line) for line in f if line.strip()]
    prefix = {s: completed_prefix(logged, s) for s in SYSTEMS}
    n = min(prefix[s] for s in HEADLINE)
    if n == 0:
        print("no completed test runs yet; test.md not written")
        return
    records = {}
    for system in SYSTEMS:
        if prefix[system] >= n:
            print(f"replaying {system} on {n} test ids", flush=True)
            records[system] = replay(system, n, config)
    OUTPUT.write_text(
        report(records, n, total, config["llm"]["model"]), encoding="utf-8", newline="\n"
    )
    print(f"wrote {OUTPUT.relative_to(bench_run.ROOT)}")


if __name__ == "__main__":
    main()
