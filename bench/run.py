"""Run one system over a split and log scores, tokens, cost and latency.

    uv run python -m bench.run --system rag --ids tune --set k_cases=5 --tag k5
    uv run python -m bench.run --suite            # replay bench/config.yaml eval_suite offline

One LLM call per case predicts both tasks (B: alleged, A: found violated), so every run scores
both. Each real run appends one line to bench/results/runs.jsonl and writes its per-case
predictions to bench/results/preds/<run_id>.jsonl. `--split test` is refused unless `--final`.
"""

import argparse
import hashlib
import json
import random
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from bench import metrics

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "bench"
RESULTS = BENCH / "results"
RUNS_LOG = RESULTS / "runs.jsonl"
CONFIG_PATH = BENCH / "config.yaml"


def load_config() -> dict[str, Any]:
    return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))


def dev_ids(config: dict[str, Any]) -> dict[str, list[int]]:
    """The fixed, seeded dev sample (and its tuning subset). Created once, then only read."""
    spec = config["dev_sample"]
    path = ROOT / spec["file"]
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    rng = random.Random(spec["seed"])
    sample = sorted(rng.sample(range(1000), spec["size"]))  # the official dev split has 1,000
    tune = sorted(rng.sample(sample, spec["tune_size"]))
    data = {
        "source": "LexGLUE ECtHR validation split, seeded sample (bench/run.py dev_ids)",
        "seed": spec["seed"],
        "dev": sample,
        "tune": tune,
    }
    path.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    return data


def git_sha() -> str:
    try:
        sha = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT
        ).stdout.strip()
        # the run log and the cache grow during a run; only other changes make a run "dirty"
        dirty = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no", "--", "."]
            + [":(exclude)bench/results", ":(exclude)bench/cache"],
            capture_output=True,
            text=True,
            cwd=ROOT,
        ).stdout.strip()
        return sha + ("-dirty" if dirty else "")
    except OSError:
        return "unknown"


def chunk(ids: list[int], offset: int = 0, limit: int | None = None) -> list[int]:
    """ids[offset:offset + limit]: the test ids are run in chunks, in their frozen order."""
    return ids[offset : offset + limit] if limit else ids[offset:]


def make_run_id(
    split: str, ids: str, system: str, tag: str, params: dict[str, Any], offset: int = 0
) -> str:
    digest = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()[:6]
    name = f"{split}-test_ids" if split == "test" else f"{split}-{ids}"
    at = f"-at{offset:03d}" if split == "test" or offset else ""
    return f"{name}-{system}-{tag or 'run'}{at}-{digest}"


def system_params(config: dict[str, Any], system: str, sets: list[str] | None) -> dict[str, Any]:
    return {**(config["systems"].get(system) or {}), **parse_sets(sets or [])}


def parse_sets(pairs: list[str]) -> dict[str, Any]:
    out = {}
    for pair in pairs:
        key, _, value = pair.partition("=")
        out[key] = yaml.safe_load(value)  # "5" -> 5, "true" -> True, "bge" -> "bge"
    return out


def load_cases(split: str) -> list[dict[str, Any]]:
    from core.data import ecthr

    cases_b, cases_a = ecthr.load_split("b", split), ecthr.load_split("a", split)
    out = []
    for b, a in zip(cases_b, cases_a, strict=True):
        if b["facts"] != a["facts"]:
            raise SystemExit(f"tasks a and b disagree on the facts of {split} case {b['id']}")
        out.append(
            {"id": b["id"], "facts": b["facts"], "gold_b": b["labels"], "gold_a": a["labels"]}
        )
    return out


def percentile(values: list[float], q: float) -> float | None:
    return round(float(np.percentile(values, q)), 3) if values else None


def summarise(rows: list[dict[str, Any]], model: str, config: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"n": len(rows)}
    for task in ("b", "a"):
        gold = [r[f"gold_{task}"] for r in rows]
        pred = [r[f"pred_{task}"] for r in rows]
        s = metrics.score(gold, pred)
        ci = metrics.bootstrap_ci(gold, pred)
        out[f"ecthr_{task}"] = {
            "micro_f1": round(s["micro_f1"], 4),
            "macro_f1": round(s["macro_f1"], 4),
            "micro_ci": [round(x, 4) for x in ci["micro_f1"]],
            "macro_ci": [round(x, 4) for x in ci["macro_f1"]],
        }
    prompt = sum(r.get("prompt_tokens", 0) for r in rows)
    completion = sum(r.get("completion_tokens", 0) for r in rows)
    price = config["prices_usd_per_million_tokens"].get(model, {"input": 0, "output": 0})
    cost = (prompt * price["input"] + completion * price["output"]) / 1e6
    latencies = [r["latency_s"] for r in rows if r.get("latency_s") is not None]
    out.update(
        {
            "prompt_tokens": prompt,
            "completion_tokens": completion,
            "tokens_per_case": round((prompt + completion) / max(len(rows), 1), 1),
            "cost_usd_paid_tier": round(cost, 4),
            "cost_usd_actual": 0.0,
            "latency_p50_s": percentile(latencies, 50),
            "latency_p95_s": percentile(latencies, 95),
            "parse_failures": sum(r.get("ok", True) is False for r in rows),
            "parse_repaired": sum(r.get("ok") == "repaired" for r in rows),
        }
    )
    return out


def run(args: argparse.Namespace, config: dict[str, Any], log: bool = True) -> dict[str, Any]:
    from core.llm import LLM, CacheMiss
    from core.prompts import PROMPT_VERSION, build_messages, parse_answer, truncate_facts
    from core.retrievers import make_system

    if args.split == "test" and not args.final:
        raise SystemExit("refusing --split test without --final (test runs once per final system)")
    if args.split == "test":
        ids = json.loads((BENCH / "test_ids.json").read_text(encoding="utf-8"))["ids"]
    elif args.ids == "all":
        ids = list(range(1000))
    elif args.ids == "rest":  # the 150 dev-sample ids outside the tune subset
        sample = dev_ids(config)
        ids = [i for i in sample["dev"] if i not in set(sample["tune"])]
    else:
        ids = dev_ids(config)[args.ids]
    offset = getattr(args, "offset", 0)
    ids = chunk(ids, offset, args.limit)

    params = system_params(config, args.system, args.set)
    system = make_system(args.system, params)
    model = args.model or config["llm"]["model"]
    provider = args.provider or config["llm"]["provider"]
    llm = LLM(
        model=model,
        provider=provider,
        temperature=config["llm"]["temperature"],
        offline=args.offline,
        refresh=args.refresh,
        min_interval=config["llm"]["min_interval_s"] if provider == "gemini" else None,
    )
    if provider != config["llm"]["provider"] or model != config["llm"]["model"]:
        # Another model never produces a benchmark number. Gemini proxy runs (prompt exploration on
        # a model with its own free quota) are committed so every variant tried can be replayed;
        # Groq debug answers are not.
        proxy = provider == "gemini"
        llm.cache_dir = BENCH / ("cache_proxy" if proxy else "cache_debug")
    budget = config["facts_max_chars"]

    by_id = {c["id"]: c for c in load_cases(args.split)}
    rows, started = [], time.time()
    for n, case_id in enumerate(ids, start=1):
        case = by_id[case_id]
        facts = truncate_facts(case["facts"], budget)
        row: dict[str, Any] = {"id": case_id, "gold_b": case["gold_b"], "gold_a": case["gold_a"]}
        t0 = time.perf_counter()
        if system.uses_llm:
            context, info = system.context(facts)
            row["retrieval_s"] = round(time.perf_counter() - t0, 3)
            try:
                reply = llm.chat(build_messages(facts, context))
            except CacheMiss as exc:
                raise SystemExit(f"{exc}; run without --offline (needs GEMINI_API_KEY)") from exc
            answer = parse_answer(reply.text)
            row.update(
                pred_b=answer["alleged"],
                # "violated" must be a subset of "alleged" by definition; enforce it.
                pred_a=[a for a in answer["violated"] if a in answer["alleged"]],
                ok=answer["ok"],
                rationale=answer["rationale"],
                prompt_tokens=reply.prompt_tokens,
                completion_tokens=reply.completion_tokens,
                latency_s=reply.first_latency_s,  # recorded call time, also for cache hits
                cached=reply.cached,
            )
        else:
            preds, info = system.predict(facts)
            row.update(pred_b=preds["b"], pred_a=preds["a"], retrieval_s=0.0)
            row["retrieval_s"] = round(time.perf_counter() - t0, 3)
        row.update(info)
        rows.append(row)
        if not args.quiet and (n % 10 == 0 or n == len(ids)):
            fresh = llm.calls_made
            print(
                f"  {n}/{len(ids)}  fresh calls {fresh}  {time.time() - started:.0f}s", flush=True
            )

    summary = summarise(rows, model, config)
    record = {
        "system": args.system,
        "tag": args.tag,
        "split": args.split,
        "ids": "test_ids" if args.split == "test" else args.ids,
        "params": params,
        "model": model if system.uses_llm else None,
        "provider": provider if system.uses_llm else None,
        "prompt_version": PROMPT_VERSION if system.uses_llm else None,
        "facts_max_chars": budget,
        **summary,
    }
    if args.split == "test" or offset:
        record.update(offset=offset, limit=args.limit)
    run_id = make_run_id(args.split, args.ids, args.system, args.tag, params, offset)
    record = {
        "run_id": run_id,
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "git": git_sha(),
        "final": bool(args.final),
        "fresh_calls": llm.calls_made,
        "cache_hits": sum(bool(r.get("cached")) for r in rows),
        "retrieval_p50_s": percentile([r["retrieval_s"] for r in rows], 50),
        "wall_s": round(time.time() - started, 1),
        **record,
    }
    if log and llm.calls_made == 0 and already_logged(run_id):
        # A rerun that only replayed the cache (e.g. after an interrupted run was resumed and
        # logged) is the same run: keep one line per run in the log.
        print(f"  {run_id} is already in {RUNS_LOG.name}; replay not logged again", flush=True)
        log = False
    if log:
        preds_dir = RESULTS / "preds"
        preds_dir.mkdir(parents=True, exist_ok=True)
        with (preds_dir / f"{run_id}.jsonl").open("w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        with RUNS_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    record["_rows"] = rows
    return record


def already_logged(run_id: str) -> bool:
    if not RUNS_LOG.exists():
        return False
    with RUNS_LOG.open(encoding="utf-8") as f:
        return any(json.loads(line).get("run_id") == run_id for line in f if line.strip())


def fmt_pct(x: float) -> str:
    return f"{100 * x:.1f}"


def write_suite_report(records: list[dict[str, Any]]) -> Path:
    """bench/results/dev.md: deterministic (no timestamps), so a replay reproduces it exactly."""
    lines = [
        "# Dev results (LexGLUE ECtHR, fixed 200-case dev sample)",
        "",
        "Regenerated by `make eval` from the committed LLM cache. Micro / macro F1 in %, with "
        "95% bootstrap CI (1,000 resamples, seed 0). One LLM call per case predicts both tasks.",
        "",
        "| run | system | cases | ECtHR-B micro | ECtHR-B macro | ECtHR-A micro | ECtHR-A macro | "
        "tokens/case | cost/1k cases (paid) | p50 / p95 latency s |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in records:
        b, a = r["ecthr_b"], r["ecthr_a"]
        cell = lambda t, m: (  # noqa: E731
            f"{fmt_pct(t[m + '_f1'])} [{fmt_pct(t[m + '_ci'][0])}, {fmt_pct(t[m + '_ci'][1])}]"
        )
        per_k = 1000 * r["cost_usd_paid_tier"] / max(r["n"], 1)
        lat = (
            f"{r['latency_p50_s']} / {r['latency_p95_s']}"
            if r["latency_p50_s"] is not None
            else "-"
        )
        lines.append(
            f"| {r['tag']} | {r['system']} | {r['n']} ({r['ids']}) | {cell(b, 'micro')} | "
            f"{cell(b, 'macro')} | "
            f"{cell(a, 'micro')} | {cell(a, 'macro')} | {r['tokens_per_case']} | "
            f"${per_k:.2f} | {lat} |"
        )
    pairs = [(x, y) for x in records for y in records if x.get("compare_to") == y["tag"]]
    pairs = [(y, x) for x, y in pairs]
    if pairs:
        lines += ["", "## Paired bootstrap (same cases): later system minus earlier", ""]
        lines.append("| comparison | task | delta micro (95% CI, p) | delta macro (95% CI, p) |")
        lines.append("|---|---|---|---|")
        for base, new in pairs:
            gold_by = {r["id"]: r for r in base["_rows"]}
            new_by = {r["id"]: r for r in new["_rows"]}
            ids = [i for i in gold_by if i in new_by]
            for task in ("b", "a"):
                gold = [gold_by[i][f"gold_{task}"] for i in ids]
                test = metrics.paired_bootstrap(
                    gold,
                    [gold_by[i][f"pred_{task}"] for i in ids],
                    [new_by[i][f"pred_{task}"] for i in ids],
                )
                cells = [
                    f"{100 * t['delta']:+.1f} [{100 * t['ci_low']:+.1f}, {100 * t['ci_high']:+.1f}]"
                    f", p={t['p_value']:.3f}"
                    for t in (test["micro_f1"], test["macro_f1"])
                ]
                lines.append(
                    f"| {new['tag']} vs {base['tag']} | ECtHR-{task.upper()} "
                    f"| {cells[0]} | {cells[1]} |"
                )
    path = RESULTS / "dev.md"
    RESULTS.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def run_suite(args: argparse.Namespace, config: dict[str, Any]) -> None:
    records = []
    for entry in config["eval_suite"]:
        ns = argparse.Namespace(
            system=entry["system"],
            set=[f"{k}={v}" for k, v in (entry.get("set") or {}).items()],
            ids=entry.get("ids", "dev"),
            split="dev",
            tag=entry["tag"],
            limit=None,
            final=False,
            offline=not args.fresh,
            refresh=args.fresh,
            model=None,
            provider=None,
            quiet=True,
        )
        print(f"replaying {entry['tag']} ({entry['system']})", flush=True)
        record = run(ns, config, log=args.fresh)
        record["compare_to"] = entry.get("compare_to")
        records.append(record)
    print(f"wrote {write_suite_report(records).relative_to(ROOT)}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--system", choices=["llm_only", "rag", "knn", "graph", "graph_vote", "graph_rag"]
    )
    parser.add_argument(
        "--task",
        choices=["both", "ecthr_b", "ecthr_a"],
        default="both",
        help="kept for the interface; one call predicts both tasks, so both are always scored",
    )
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument("--ids", choices=["dev", "tune", "rest", "all"], default="dev")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--offset", type=int, default=0, help="skip the first N ids (chunked runs)")
    parser.add_argument("--tag", default="")
    parser.add_argument("--set", action="append", help="override a system parameter: key=value")
    parser.add_argument("--final", action="store_true", help="allow the test split (logged)")
    parser.add_argument("--offline", action="store_true", help="cache only; no API key needed")
    parser.add_argument("--refresh", action="store_true", help="bypass the cache")
    parser.add_argument("--model", help="override the model (debugging only, never reported)")
    parser.add_argument("--provider", choices=["gemini", "groq"])
    parser.add_argument("--no-log", action="store_true", help="do not write runs.jsonl / preds")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--suite", action="store_true", help="replay config eval_suite")
    parser.add_argument("--fresh", action="store_true", help="with --suite: re-call the model")
    args = parser.parse_args(argv)
    config = load_config()
    if args.suite:
        run_suite(args, config)
        return
    if not args.system:
        parser.error("--system is required unless --suite")
    record = run(args, config, log=not args.no_log)
    record.pop("_rows")
    keys = ["run_id", "n", "ecthr_b", "ecthr_a", "tokens_per_case", "cost_usd_paid_tier"]
    keys += ["latency_p50_s", "latency_p95_s", "parse_failures", "fresh_calls", "cache_hits"]
    json.dump({k: record[k] for k in keys}, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
