"""Run the as-of check: graph (SelfGraph as_of read in HydraDB) vs vector RAG, same model.

OUR OWN SUPPLEMENTARY CHECK, NOT AN OFFICIAL BENCHMARK (questions: bench/asof/questions.json,
frozen before any run). Both systems get the same documents: the consolidated Convention, its
official note on which protocols amended it and when, and the articles of Protocols 14 and 15.
Both use the same prompt; only the context block differs.

- rag: the k Convention / protocol passages closest to the question (bge-small, as in the main
  benchmark's RAG).
- graph: the date is read from the question text, then every timeline rule is read from the
  graph as of that date (core/graph/timeline.py), each with its source quote.

    uv run python bench/asof/run_asof.py --model gemini-3.1-flash-lite
"""

import argparse
import json
import re
import time
from datetime import UTC, date, datetime
from functools import cache
from pathlib import Path

import numpy as np

from core.llm import LLM

ROOT = Path(__file__).resolve().parents[2]
QUESTIONS = ROOT / "bench" / "asof" / "questions.json"
RESULTS = ROOT / "bench" / "results"
CACHE = ROOT / "bench" / "cache_asof"

SYSTEM = """You are an expert on the European Convention on Human Rights and its amending
protocols. Answer the question as the law stood on the date given in the question. Choose
exactly one of the options and copy it exactly. Answer with one JSON object and nothing else:
{"answer": "<one option, copied exactly>", "reason": "<one short sentence>"}"""

MONTHS = "January February March April May June July August September October November December"


def question_date(text: str) -> date:
    """The date written in the question ("1 August 2021"); the gold file is never read for it."""
    m = re.search(rf"(\d{{1,2}}) ({'|'.join(MONTHS.split())}) (\d{{4}})", text)
    if not m:
        raise ValueError(f"no date in question: {text[:80]}")
    return date(int(m.group(3)), MONTHS.split().index(m.group(2)) + 1, int(m.group(1)))


@cache
def corpus() -> list[dict[str, str]]:
    from pypdf import PdfReader

    from core.data.convention import PDF_PATH, load_articles
    from core.data.protocols import protocol_articles

    text = "\n".join(p.extract_text() for p in PdfReader(PDF_PATH).pages[:4])
    text = re.sub(r"\s+", " ", text)
    start = text.find("The text of the Convention is presented as amended")
    end = text.find("The current state of signatures", start)
    chunks = [{"id": "convention-note", "text": text[start:end].strip()}]
    for a in load_articles():
        chunks.append(
            {
                "id": f"convention-{a['id']}",
                "text": f"Article {a['id']} ({a['title']}): {a['text']}",
            }
        )
    for pid in ("P14", "P15"):
        for a in protocol_articles(pid):
            chunks.append(
                {
                    "id": f"{pid}-{a['article']}",
                    "text": f"Protocol No. {pid[1:]}, Article {a['article']}: {a['text']}",
                }
            )
    return chunks


@cache
def corpus_vectors() -> np.ndarray:
    from core.embed import embed

    return embed([c["text"] for c in corpus()])


def rag_context(question: str, k: int) -> tuple[str, list[str]]:
    from core.embed import embed

    q = embed([question])[0]
    top = np.argsort(-(corpus_vectors() @ q), kind="stable")[:k]
    lines = ["RELEVANT TEXT (Convention, its note on amending protocols, Protocols 14 and 15):"]
    ids = []
    for i in top:
        chunk = corpus()[int(i)]
        ids.append(chunk["id"])
        lines.append(f"[{chunk['id']}] {chunk['text'][:1500]}")
    return "\n".join(lines), ids


def graph_context(question: str, graph) -> tuple[str, list[str]]:
    from core.graph.timeline import rules_as_of

    day = question_date(question)
    lines = [f"RULES IN FORCE ON {day.isoformat()} (dated rules in the legal graph, with sources):"]
    ids = []
    for r in rules_as_of(day, graph):
        value = r["value"] or "no recorded value for this date"
        since = f" (in force since {r['valid_from']})" if r["valid_from"] else ""
        quote = f' Source {r["source"]}: "{r["quote"]}"' if r["source"] else ""
        lines.append(f"- {r['name']}: {value}{since}.{quote}")
        ids.append(r["value_id"] or "none")
    return "\n".join(lines), ids


def messages(context: str, q: dict) -> list[dict[str, str]]:
    options = "\n".join(f"- {o}" for o in q["options"])
    user = f"{context}\n\nQUESTION: {q['question']}\nOPTIONS:\n{options}\n\n"
    user += "Return the JSON object now."
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def parse(text: str, options: list[str]) -> str | None:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        answer = str(json.loads(m.group(0) if m else text).get("answer", "")).strip().lower()
    except (ValueError, AttributeError):
        found = re.search(r'"answer"\s*:\s*"([^"]*)"', text)
        answer = found.group(1).strip().lower() if found else ""
    exact = [o for o in options if o.lower() == answer]
    if exact:
        return exact[0]
    loose = [o for o in options if o.lower() in answer or answer and answer in o.lower()]
    return loose[0] if len(loose) == 1 else None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="gemini-3.1-flash-lite")
    parser.add_argument("--k", type=int, default=6)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    data = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    llm = LLM(model=args.model, offline=args.offline, cache_dir=CACHE)
    from core.graph.timeline import open_timeline_graph

    rows, started = [], time.time()
    with open_timeline_graph() as graph:
        for n, q in enumerate(data["questions"], start=1):
            row = {"id": q["id"], "rule": q["rule"], "gold": q["gold"]}
            for name, build in (
                ("rag", lambda q=q: rag_context(q["question"], args.k)),
                ("graph", lambda q=q: graph_context(q["question"], graph)),
            ):
                context, ids = build()
                reply = llm.chat(messages(context, q))
                row[name] = {
                    "answer": parse(reply.text, q["options"]),
                    "context_ids": ids,
                    "tokens": reply.prompt_tokens + reply.completion_tokens,
                }
                row[name]["correct"] = row[name]["answer"] == q["gold"]
            rows.append(row)
            if n % 5 == 0 or n == len(data["questions"]):
                print(f"  {n}/{len(data['questions'])} fresh {llm.calls_made}", flush=True)
    summary = {"model": args.model, "n": len(rows), "k_rag": args.k}
    for name in ("rag", "graph"):
        summary[name] = {
            "accuracy": round(sum(r[name]["correct"] for r in rows) / len(rows), 4),
            "tokens_per_question": round(sum(r[name]["tokens"] for r in rows) / len(rows), 1),
            "by_rule": {
                rule: f"{sum(r[name]['correct'] for r in rows if r['rule'] == rule)}/"
                f"{sum(r['rule'] == rule for r in rows)}"
                for rule in dict.fromkeys(r["rule"] for r in rows)
            },
        }
    only_graph = sum(r["graph"]["correct"] and not r["rag"]["correct"] for r in rows)
    only_rag = sum(r["rag"]["correct"] and not r["graph"]["correct"] for r in rows)
    # exact two-sided sign test on the discordant questions
    from math import comb

    d = only_graph + only_rag
    p = (
        min(1.0, 2 * sum(comb(d, i) for i in range(0, min(only_graph, only_rag) + 1)) / 2**d)
        if d
        else 1.0
    )
    summary.update(only_graph=only_graph, only_rag=only_rag, sign_test_p=round(p, 4))
    record = {
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "questions_sha256": data["sha256_questions"],
        "fresh_calls": llm.calls_made,
        "wall_s": round(time.time() - started, 1),
        **summary,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "asof_preds.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"
    )
    if not args.offline:  # an offline replay reproduces a logged run; it is not a new run
        with (RESULTS / "asof_runs.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
    lines = [
        "# As-of check: graph vs vector RAG (our own supplementary check, not an official "
        "benchmark)",
        "",
        f"{len(rows)} questions generated mechanically from the official Protocol 14 and 15 texts "
        "and frozen before any run (`bench/asof/questions.json`). Same model "
        f"(`{args.model}`), same prompt, same documents; only the context block differs.",
        "",
        "| system | accuracy | tokens / question |",
        "|---|---|---|",
    ]
    for name in ("rag", "graph"):
        s = summary[name]
        lines.append(f"| {name} | {100 * s['accuracy']:.1f}% | {s['tokens_per_question']} |")
    lines += ["", "| rule | rag | graph |", "|---|---|---|"]
    for rule in summary["rag"]["by_rule"]:
        lines.append(
            f"| {rule} | {summary['rag']['by_rule'][rule]} | {summary['graph']['by_rule'][rule]} |"
        )
    lines += [
        "",
        f"Only graph right: {only_graph}; only rag right: {only_rag}; exact sign test "
        f"p = {summary['sign_test_p']}.",
    ]
    (RESULTS / "asof.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
