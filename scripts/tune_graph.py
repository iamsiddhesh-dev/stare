"""LLM-free tuning and ablations of the graph scoring on all 1,000 dev cases (no API calls).

    uv run python scripts/tune_graph.py           # fetch paths from HydraDB once, then grid
    uv run python scripts/tune_graph.py --cached  # reuse data/index/graph_paths_dev.pkl

Selection integrity: parameters are chosen on the 800 dev cases OUTSIDE the 200-case LLM dev
sample (bench/dev_ids.json), by ECtHR-B micro-F1 (the headline metric). The table then reports
the 800 selection cases, all 1,000, and the 200-case LLM sample. The test split is never read.
Writes bench/results/graph_tuning.json and bench/results/graph_ablation.md.
"""

import argparse
import itertools
import json
import pickle
import time
from pathlib import Path

import numpy as np

from bench.metrics import LABELS, score
from bench.run import load_cases
from core.embed import INDEX_DIR
from core.prompts import truncate_facts
from core.retrievers import graph as G
from core.retrievers.rag import Retriever, vote

ROOT = Path(__file__).resolve().parents[1]
PATHS_FILE = INDEX_DIR / "graph_paths_dev.pkl"
RESULTS = ROOT / "bench" / "results"
MAX_SEEDS = 100


def fetch_all(cases):
    retriever = Retriever("tfidf")
    out, t0 = [], time.time()
    for n, case in enumerate(cases, start=1):
        out.append(G.fetch(truncate_facts(case["facts"], 16000), MAX_SEEDS, retriever))
        if n % 100 == 0:
            print(f"  fetched {n}/{len(cases)} ({time.time() - t0:.0f}s)", flush=True)
    return out, time.time() - t0


def evaluate(preds, cases, idx):
    out = {}
    for task in ("b", "a"):
        s = score([cases[i][f"gold_{task}"] for i in idx], [preds[i][task] for i in idx])
        out[task] = (round(100 * s["micro_f1"], 1), round(100 * s["macro_f1"], 1))
    return out


def graph_preds(paths, params, vt=0.5):
    return [G.predict_from(G.score(p, params), vt) for p in paths]


def knn_preds(paths, k=10, threshold=0.4):
    """P1's knn-vote row recomputed on the same seeds (seeds from the graph = TF-IDF top-k)."""
    out = []
    for p in paths:
        seeds = p.seeds[:k]
        ids, sims = [c for c, _ in seeds], [s for _, s in seeds]
        row = {}
        for task in ("b", "a"):
            shares = vote(ids, sims, task)
            row[task] = [a for a in LABELS if shares[a] >= threshold]
        out.append(row)
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cached", action="store_true")
    args = parser.parse_args()
    cases = load_cases("dev")
    if args.cached and PATHS_FILE.exists():
        paths = pickle.loads(PATHS_FILE.read_bytes())
        fetch_s = None
    else:
        paths, fetch_s = fetch_all(cases)
        PATHS_FILE.write_bytes(pickle.dumps(paths))
    dev200 = set(json.loads((ROOT / "bench" / "dev_ids.json").read_text())["dev"])
    sel = [i for i in range(1000) if i not in dev200]
    d200, every = sorted(dev200), list(range(1000))

    def run(params, vt=0.5):
        preds = graph_preds(paths, params, vt)
        return evaluate(preds, cases, sel), preds

    t0 = time.time()
    # Stage 1: the precedent route (seeds, similarity sharpening, base-rate correction).
    grid1 = []
    off = {"concept_weight": 0.0, "co_alleged_weight": 0.0, "use_rules": False}
    for k, pw, alpha in itertools.product((20, 30, 50, 100), (1, 2, 4), (0.0, 0.25, 0.5)):
        for t in np.round(np.arange(0.25, 0.751, 0.05), 2):
            params = {"k_seeds": k, "sim_power": pw, "alpha": alpha, "threshold": float(t), **off}
            res, _ = run(params)
            grid1.append((res["b"][0], res["b"][1], params))
    grid1.sort(key=lambda r: (-r[0], -r[1]))
    best = dict(grid1[0][2])
    # Stage 2: concept route, co-allegation and the accessory rule on top of the best precedent.
    grid2 = []
    for cw, co, rules in itertools.product(
        (0.0, 0.1, 0.2, 0.3, 0.5), (0.0, 0.1, 0.2, 0.4), (False, True)
    ):
        params = {**best, "concept_weight": cw, "co_alleged_weight": co, "use_rules": rules}
        res, _ = run(params)
        grid2.append((res["b"][0], res["b"][1], params))
    grid2.sort(key=lambda r: (-r[0], -r[1]))
    final = dict(grid2[0][2])
    # Stage 3: task A threshold (share of backing cases where a violation was found).
    grid3 = []
    for vt in (0.3, 0.4, 0.5, 0.6, 0.7):
        res, _ = run(final, vt)
        grid3.append((res["a"][0], res["a"][1], vt))
    grid3.sort(key=lambda r: (-r[0], -r[1]))
    vt = grid3[0][2]
    tune_s = time.time() - t0

    # Ablations: switch one component off at a time from the final config.
    rows = [("knn vote (P1, k=10, t=0.4)", knn_preds(paths))]

    def best_with(key, on):
        """Best stage-2 setting with one component switched on (to show what it costs)."""
        return next(r[2] for r in grid2 if on(r[2][key]))

    def toggle(name, key, off_value):
        if final[key] != off_value:
            return (f"graph without {name}", {**final, key: off_value})
        return (
            f"graph + {name} (best setting; not chosen)",
            best_with(key, lambda v: v != off_value),
        )

    variants = [
        ("graph: precedent only, no base-rate correction", {**final, "alpha": 0.0, **off}),
        ("graph: precedent + base-rate correction", {**final, **off}),
        toggle("concepts", "concept_weight", 0.0),
        toggle("co-allegation", "co_alleged_weight", 0.0),
        toggle("accessory rule (hold back a lone Article 14)", "use_rules", False),
        ("graph full (frozen)", final),
    ]
    for name, params in variants:
        if name.startswith("graph: precedent only"):
            # alpha 0 needs its own threshold: re-pick it on the selection cases
            cands = [
                r
                for r in grid1
                if r[2]["alpha"] == 0.0
                and r[2]["k_seeds"] == final["k_seeds"]
                and r[2]["sim_power"] == final["sim_power"]
            ]
            params = {**params, "threshold": cands[0][2]["threshold"]}
        rows.append((name, graph_preds(paths, params, vt)))
    table = []
    for name, preds in rows:
        table.append(
            {
                "variant": name,
                "selection_800": evaluate(preds, cases, sel),
                "all_1000": evaluate(preds, cases, every),
                "llm_sample_200": evaluate(preds, cases, d200),
            }
        )
    from bench.metrics import paired_bootstrap

    knn, full = rows[0][1], rows[-1][1]
    paired = {}
    for task in ("b", "a"):
        test = paired_bootstrap(
            [cases[i][f"gold_{task}"] for i in every],
            [knn[i][task] for i in every],
            [full[i][task] for i in every],
        )
        paired[task] = {
            m: {k: round(100 * v, 1) if k != "p_value" else round(v, 3) for k, v in test[m].items()}
            for m in ("micro_f1", "macro_f1")
        }
    record = {
        "paired_graph_minus_knn_all_1000": paired,
        "selection": "800 dev ids outside bench/dev_ids.json dev sample; metric ECtHR-B micro",
        "frozen": {**final, "violated_threshold": vt},
        "fetch_seconds_1000": round(fetch_s, 1) if fetch_s else None,
        "tune_seconds": round(tune_s, 1),
        "configs_tried": len(grid1) + len(grid2) + len(grid3),
        "stage1_top": [[r[0], r[1], r[2]] for r in grid1[:10]],
        "stage2_top": [[r[0], r[1], r[2]] for r in grid2[:10]],
        "stage3": grid3,
        "ablation": table,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "graph_tuning.json").write_text(
        json.dumps(record, indent=1) + "\n", encoding="utf-8"
    )
    lines = [
        "# Graph scoring: LLM-free ablation (dev split, no API calls)",
        "",
        "Generated by `scripts/tune_graph.py`. Micro / macro F1 %. Parameters chosen on the 800 "
        "dev cases outside the 200-case LLM sample, by ECtHR-B micro; frozen config: "
        f"`{json.dumps(record['frozen'])}`.",
        "",
        "| variant | B (800 sel.) | A (800 sel.) | B (all 1,000) | A (all 1,000) "
        "| B (200 LLM sample) | A (200 LLM sample) |",
        "|---|---|---|---|---|---|---|",
    ]
    fmt = lambda x: f"{x[0]} / {x[1]}"  # noqa: E731
    for r in table:
        s, a, d = r["selection_800"], r["all_1000"], r["llm_sample_200"]
        lines.append(
            f"| {r['variant']} | {fmt(s['b'])} | {fmt(s['a'])} | {fmt(a['b'])} | {fmt(a['a'])} "
            f"| {fmt(d['b'])} | {fmt(d['a'])} |"
        )
    lines += ["", "Paired bootstrap on all 1,000 dev cases, graph full minus knn vote:", ""]
    for task in ("b", "a"):
        for m in ("micro_f1", "macro_f1"):
            t = paired[task][m]
            lines.append(
                f"- ECtHR-{task.upper()} {m.split('_')[0]}: {t['delta']:+.1f} "
                f"[{t['ci_low']:+.1f}, {t['ci_high']:+.1f}], p={t['p_value']:.3f}"
            )
    (RESULTS / "graph_ablation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(json.dumps({k: record[k] for k in ("frozen", "configs_tried", "tune_seconds")}, indent=1))


if __name__ == "__main__":
    main()
