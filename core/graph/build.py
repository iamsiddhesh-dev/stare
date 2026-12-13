"""Build the Stare legal graph in HydraDB, through SelfGraph. Idempotent and resumable.

    uv run python -m core.graph.build            # all steps (make graph)
    uv run python -m core.graph.build --offline  # replay the cached extraction, no API key
    uv run python -m core.graph.build --counts   # print node / edge counts only

Steps (each is an upsert, so a rerun changes nothing):
1. convention: SelfGraph extracts concepts from each Convention article's text with an LLM
   (``insert.text``, level "max"); every concept it finds becomes ``Concept -ENGAGES-> Article``.
2. cases: the 9,000 training cases and their labels (``insert.facts``: no extraction needed,
   the labels are already structured).
3. stats: article base rates, CO_ALLEGED weights and concept lifts from the training labels,
   written as properties of the article nodes and edges.
4. rules: ACCESSORY_TO from the Convention text; the Protocol 14 / 15 timeline with a
   superseded filing time limit (``contradiction="supersede"``, so ``as_of`` works).
"""

import argparse
import contextlib
import json
import re
import time
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path

from selfgraph import SyncSelfGraph
from selfgraph.stores.hydradb import HydraDBStore

from bench.metrics import LABELS
from core.graph import client
from core.graph.llm_adapter import CachedExtractionLLM
from core.graph.schema import (
    CONVENTION_SOURCES,
    EXTRACTION_MODEL,
    INSTRUCTIONS,
    NAMESPACE,
    SCHEMA,
    article_eid,
    case_eid,
    concept_key,
    phrases,
)
from core.prompts import TITLES

ROOT = Path(__file__).resolve().parents[2]
BUILD_LOG = ROOT / "bench" / "results" / "graph_build.json"
CASE_BATCH = 500
MIN_CONCEPT_CASES = 20  # a concept must appear in at least this many training cases to get a lift

# Procedural law over time (Protocol dates verified in P0, see STATE.md).
TIMELINE_SCHEMA = {
    "relations": [
        {
            "type": "HAS_VALUE",
            "from": {"types": ["Rule"], "max_count": 1},
            "to": {"types": ["Value"]},
        }
    ]
}


def open_graph(llm=None, **options) -> SyncSelfGraph:
    uri, token = client.settings()
    store = HydraDBStore(uri, auth=("neo4j", token))
    return SyncSelfGraph(store, namespace=NAMESPACE, llm=llm, **options)


def article_text(article: dict) -> str:
    name = f"Article {article['id']}"
    if article["id"].startswith("P1-"):
        name = f"Article {article['id'][3:]} of Protocol No. 1"
    return f"{name}. {article['title']}\n{article['text']}"


def chunks(items: list, size: int) -> Iterable[list]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


def step_convention(offline: bool) -> tuple[dict[str, dict], dict]:
    """SelfGraph text extraction over the Convention; returns concepts and the LLM cost."""
    from core.data.convention import load_articles

    articles = {a["id"]: a for a in load_articles()}
    llm = CachedExtractionLLM(EXTRACTION_MODEL, offline=offline)
    concepts: dict[str, dict] = {}  # concept entity id -> {name, articles: set}
    with open_graph(
        llm,
        level="max",
        llm_tasks={"preferences": {"enabled": False}, "decisions": {"enabled": False}},
        schema=SCHEMA,
        instructions=INSTRUCTIONS,
    ) as graph:
        for source in CONVENTION_SOURCES:
            article = articles[source]
            result = graph.insert.text(article_text(article), source_id=f"echr:{source}")
            for entity in result.entities:
                if entity.type == "Article" or len(entity.name) < 3:
                    continue
                entry = concepts.setdefault(entity.id, {"name": entity.name, "articles": set()})
                entry["articles"].add(source)
            print(f"  convention {source}: {len(result.entities)} entities", flush=True)
    cost = {
        "model": EXTRACTION_MODEL,
        "calls": llm.calls,
        "fresh_calls": llm.llm.calls_made,
        "prompt_tokens": llm.prompt_tokens,
        "completion_tokens": llm.completion_tokens,
        "unreadable_answers": llm.failures,
        "sources": len(CONVENTION_SOURCES),
    }
    return concepts, cost


def step_cases() -> list[dict]:
    from core.embed import train_labels

    cases = train_labels()
    with open_graph() as graph:
        for batch in chunks(cases, CASE_BATCH):
            entities, relations = [], []
            for case in batch:
                eid = case_eid(case["id"])
                entities.append({"id": eid, "type": "Case", "name": f"Training case {case['id']}"})
                for etype, key in (("ALLEGES", "labels_b"), ("VIOLATES", "labels_a")):
                    relations += [
                        {"from_entity": eid, "type": etype, "to_entity": article_eid(label)}
                        for label in case[key]
                    ]
            graph.insert.facts({"entities": entities, "relations": relations})
            print(f"  cases up to {batch[-1]['id']}", flush=True)
    return cases


def concept_cases(names: dict[str, str]) -> dict[str, list[int]]:
    """Training cases whose facts contain each concept as a whole phrase (normalised words)."""
    from core.retrievers.rag import _train_rows

    max_words = max((len(n.split()) for n in names.values()), default=1)
    by_key: dict[str, list[str]] = defaultdict(list)
    for cid, key in names.items():
        if key:
            by_key[key].append(cid)
    hits: dict[str, list[int]] = defaultdict(list)
    for case_id, facts in enumerate(_train_rows()["text"]):
        for key in phrases(" ".join(facts), max_words) & by_key.keys():
            for cid in by_key[key]:
                hits[cid].append(case_id)
    return hits


def step_articles() -> None:
    """One node per indexed article, with its title and (for the 10 labels) training base rates.

    Written once with its final properties, before the cases point at it: a second writer with
    different properties would make every rebuild a change."""
    from core.data.convention import load_articles
    from core.embed import train_labels

    titles = {a["id"]: a["title"] for a in load_articles()}
    cases = train_labels()
    n = len(cases)
    count_b = Counter(label for c in cases for label in c["labels_b"])
    count_a = Counter(label for c in cases for label in c["labels_a"])
    entities = []
    for a in dict.fromkeys(CONVENTION_SOURCES + list(LABELS)):
        props = {"title": titles[a], "source": f"echr:{a}"}
        if a in LABELS:
            props.update(
                label=a,
                short_title=TITLES[a],
                prior_b=round(count_b[a] / n, 5),
                prior_a=round(count_a[a] / n, 5),
                cases_b=count_b[a],
            )
        entities.append(
            {"id": article_eid(a), "type": "Article", "name": f"Article {a}", "properties": props}
        )
    with open_graph() as graph:
        graph.insert.facts({"entities": entities})


def step_stats(cases: list[dict], concepts: dict[str, dict]) -> dict:
    """CO_ALLEGED and concept lifts: edge properties computed from the training labels."""
    n = len(cases)
    alleged = [set(c["labels_b"]) for c in cases]
    count_b = Counter(label for s in alleged for label in s)
    prior = {a: count_b[a] / n for a in LABELS}
    co = Counter((x, y) for s in alleged for x in s for y in s if x != y)
    co_rel = [
        {
            "from_entity": article_eid(x),
            "type": "CO_ALLEGED",
            "to_entity": article_eid(y),
            "properties": {
                "p": round(co[x, y] / count_b[x], 5),
                "lift": round(co[x, y] / count_b[x] / prior[y], 4),
                "cases": co[x, y],
            },
        }
        for (x, y) in sorted(co)
        if x in LABELS and y in LABELS and co[x, y] >= 5
    ]
    names = {cid: concept_key(c["name"]) for cid, c in concepts.items()}
    hits = concept_cases(names)
    engages = []
    for cid, c in sorted(concepts.items()):
        ids = hits.get(cid, [])
        for a in sorted(c["articles"]):
            props = {"source": f"echr:{a}", "cases": len(ids)}
            if a in LABELS and len(ids) >= MIN_CONCEPT_CASES:
                p = sum(a in alleged[i] for i in ids) / len(ids)
                props.update(p=round(p, 5), lift=round(p / prior[a], 4))
            engages.append(
                {
                    "from_entity": cid,
                    "type": "ENGAGES",
                    "to_entity": article_eid(a),
                    "properties": props,
                }
            )
    with open_graph() as graph:
        graph.insert.facts({"relations": co_rel + engages})
    return {"co_alleged": len(co_rel), "engages": len(engages), "concepts_matched": len(hits)}


def step_rules() -> dict:
    """ACCESSORY_TO from the Convention text, and the dated procedural timeline."""
    from core.data.convention import load_articles

    accessory = [
        a["id"]
        for a in load_articles()
        if a["id"] in LABELS
        and re.search(r"enjoyment of the rights and freedoms set forth", a["text"])
    ]
    relations = [
        {
            "from_entity": article_eid(x),
            "type": "ACCESSORY_TO",
            "to_entity": article_eid(y),
            "properties": {"source": f"echr:{x}", "basis": "secures the other Convention rights"},
        }
        for x in accessory
        for y in LABELS
        if y != x
    ]
    with open_graph() as graph:
        graph.insert.facts({"relations": relations})
    timeline = {
        "entities": [
            {"id": "protocol:14", "type": "Protocol", "name": "Protocol No. 14"},
            {"id": "protocol:15", "type": "Protocol", "name": "Protocol No. 15"},
            {"id": "rule:filing-limit", "type": "Rule", "name": "Time limit to apply to the Court"},
            {"id": "value:six-months", "type": "Value", "name": "six months"},
            {"id": "value:four-months", "type": "Value", "name": "four months"},
            {
                "id": "rule:significant-disadvantage",
                "type": "Rule",
                "name": "No significant disadvantage admissibility criterion",
            },
        ],
        "relations": [
            {
                "from_entity": "protocol:14",
                "type": "INTRODUCES",
                "to_entity": "rule:significant-disadvantage",
                "event_time": "2010-06-01",
            },
            {
                "from_entity": "protocol:15",
                "type": "AMENDS",
                "to_entity": "rule:filing-limit",
                "event_time": "2021-08-01",
            },
            {
                "from_entity": "rule:filing-limit",
                "type": "HAS_VALUE",
                "to_entity": "value:six-months",
                "event_time": "1953-09-03",
            },
        ],
    }
    with open_graph(schema=TIMELINE_SCHEMA, contradiction="supersede") as graph:
        graph.insert.facts(timeline)
        # Added after the six-month value, so supersede retires it from 2022-02-01 on; a rerun
        # finds the four-month value already current and changes nothing.
        current = graph.relations.iterate(from_entity="rule:filing-limit")
        if "value:four-months" not in {r.to_entity for r in current}:
            with contextlib.suppress(Exception):
                graph.relations.create(
                    "rule:filing-limit", "HAS_VALUE", "value:four-months", event_time="2022-02-01"
                )
    return {"accessory_articles": accessory, "accessory_edges": len(relations)}


def counts() -> dict:
    """Node and edge counts of the namespace, by node label and relation type."""
    d = client.connect()
    out: dict = {"nodes": {}, "edges": {}}
    for label in ("Entity", "Source", "SourceVersion", "Chunk", "Evidence"):
        q = f"MATCH (n:{label}) WHERE n.ns = $ns RETURN count(*) AS n"
        out["nodes"][label] = client.run(d, q, ns=NAMESPACE)[0]["n"]
    for etype in ("ALLEGES", "VIOLATES", "ENGAGES", "CO_ALLEGED", "ACCESSORY_TO", "HAS_VALUE"):
        q = (
            "MATCH (a:Entity)-[r:RELATES]->(b:Entity) WHERE r.ns = $ns AND r.etype = $t "
            "AND r.is_current = true RETURN count(*) AS n"
        )
        out["edges"][etype] = client.run(d, q, ns=NAMESPACE, t=etype)[0]["n"]
    q = "MATCH (a)-[r:RELATES]->(b) WHERE r.ns = $ns RETURN count(*) AS n"
    out["edges"]["all_relates_incl_history"] = client.run(d, q, ns=NAMESPACE)[0]["n"]
    d.close()
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--offline", action="store_true", help="cached extraction only")
    parser.add_argument("--counts", action="store_true", help="print counts and exit")
    args = parser.parse_args()
    if args.counts:
        print(json.dumps(counts(), indent=1))
        return
    log: dict = {}
    t0 = time.time()
    concepts, log["extraction"] = step_convention(args.offline)
    log["concepts"] = len(concepts)
    t1 = time.time()
    step_articles()
    cases = step_cases()
    t2 = time.time()
    log["stats"] = step_stats(cases, concepts)
    log["rules"] = step_rules()
    t3 = time.time()
    log["seconds"] = {
        "convention": round(t1 - t0, 1),
        "cases": round(t2 - t1, 1),
        "stats_rules": round(t3 - t2, 1),
    }
    log["counts"] = counts()
    BUILD_LOG.parent.mkdir(parents=True, exist_ok=True)
    BUILD_LOG.write_text(json.dumps(log, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(log, indent=1))


if __name__ == "__main__":
    main()
