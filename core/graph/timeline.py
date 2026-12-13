"""The ECHR law pack's timeline: procedural rules whose value changed on a known date.

Each rule is a SelfGraph entity with dated ``HAS_VALUE`` relations. The schema caps a rule at
one current value (``max_count: 1``) and the graph runs with ``contradiction="supersede"``, so
creating the values oldest first retires each old value when the next one starts. A read with
``as_of=<date>`` then returns the value in force on that date. Every value carries an evidence
quote from the official Protocol text, which is itself in the graph as a SelfGraph source
(``echr:P14-12``, ``echr:P15-4``, ...).

The values were written from the official texts (sources in bench/asof/make_questions.py);
the dates are the entry-into-force dates and transitional provisions those texts state.
"""

import contextlib
from datetime import date
from typing import Any

from core.graph.schema import NAMESPACE

SCHEMA = {
    "relations": [
        {
            "type": "HAS_VALUE",
            "from": {"types": ["Rule"], "max_count": 1},
            "to": {"types": ["Value"]},
        }
    ]
}

# rule id -> (name, [(valid_from, value id, value text, evidence source id, quote)])
TIMELINE: dict[str, tuple[str, list[tuple[str, str, str, str, str]]]] = {
    "rule:filing-limit": (
        "Time limit for applying to the Court after the final domestic decision (Article 35 § 1)",
        [
            (
                "1953-09-03",
                "value:six-months",
                "six months",
                "echr:P15-4",
                'the words "within a period of six months"',
            ),
            (
                "2022-02-01",
                "value:four-months",
                "four months (for final domestic decisions taken on or after 1 February 2022)",
                "echr:P15-8",
                "Article 4 of this Protocol shall enter into force following the expiration of a "
                "period of six months after the date of entry into force of this Protocol",
            ),
        ],
    ),
    "rule:significant-disadvantage": (
        "Admissibility criterion: the applicant has not suffered a significant disadvantage "
        "(Article 35 § 3(b))",
        [
            (
                "1953-09-03",
                "value:sd-absent",
                "not part of the Convention",
                "echr:P14-20",
                "The new admissibility criterion inserted by Article 12 of this Protocol",
            ),
            (
                "2010-06-01",
                "value:sd-present",
                "in force: the Court may declare an application "
                "inadmissible if the applicant has not suffered a significant disadvantage",
                "echr:P14-12",
                "the applicant has not suffered a significant disadvantage",
            ),
        ],
    ),
    "rule:domestic-tribunal-safeguard": (
        "Safeguard: no application may be rejected for lack of significant disadvantage if it "
        "was not duly considered by a domestic tribunal (Article 35 § 3(b))",
        [
            (
                "1953-09-03",
                "value:dts-na",
                "not applicable: the significant-disadvantage "
                "criterion is not yet in the Convention",
                "echr:P14-20",
                "The new admissibility criterion inserted by Article 12 of this Protocol",
            ),
            (
                "2010-06-01",
                "value:dts-in-force",
                "in force: such a case may not be rejected on that ground",
                "echr:P14-12",
                "provided that no case may be rejected on this ground "
                "which has not been duly considered by a domestic tribunal",
            ),
            (
                "2021-08-01",
                "value:dts-deleted",
                "deleted: the Convention no longer bars rejecting such a case on that ground",
                "echr:P15-5",
                'the words "and provided '
                "that no case may be rejected on this ground which has not been duly considered by "
                'a domestic tribunal" shall be deleted',
            ),
        ],
    ),
    "rule:relinquishment-objection": (
        "Parties' right to object when a Chamber relinquishes jurisdiction to the Grand Chamber "
        "(Article 30)",
        [
            (
                "1998-11-01",
                "value:ro-allowed",
                "a party can prevent relinquishment by objecting",
                "echr:P15-3",
                'the words "unless one of the parties to the case objects"',
            ),
            (
                "2021-08-01",
                "value:ro-removed",
                "removed: parties can no longer prevent "
                "relinquishment (except an objection made before 1 August 2021 in a pending case)",
                "echr:P15-8",
                "shall not apply to any pending case in which one of the parties has "
                "objected, prior to the date of entry into force of this Protocol",
            ),
        ],
    ),
    "rule:judge-age": (
        "Age rule for judges of the Court, by the date the list of candidates is submitted "
        "(Articles 21 and 23)",
        [
            (
                "2010-06-01",
                "value:age-70",
                "terms of office expire when judges reach the age of 70",
                "echr:P14-2",
                "The terms of office of judges shall expire when they reach the age of 70",
            ),
            (
                "2021-08-02",
                "value:under-65",
                "candidates must be less than 65 years of age at the "
                "date the list of three candidates is requested (lists submitted after 1 August "
                "2021); the age-70 limit is deleted",
                "echr:P15-8",
                "shall apply only to candidates on lists submitted to the Parliamentary "
                "Assembly by the High Contracting Parties under Article 22 of the Convention "
                "after the entry into force of this Protocol",
            ),
        ],
    ),
}


def open_timeline_graph(**options):
    from selfgraph import SyncSelfGraph
    from selfgraph.stores.hydradb import HydraDBStore

    from core.graph import client

    uri, token = client.settings()
    return SyncSelfGraph(
        HydraDBStore(uri, auth=("neo4j", token)),
        namespace=NAMESPACE,
        schema=SCHEMA,
        contradiction="supersede",
        **options,
    )


def write() -> dict[str, int]:
    """Ingest the Protocol texts as sources and the dated rule values. Safe to rerun."""
    from core.data.protocols import protocol_articles

    sources = 0
    with open_timeline_graph(level="balanced") as graph:  # spaCy only: no LLM for the sources
        for pid in ("P14", "P15"):
            for art in protocol_articles(pid):
                graph.insert.text(
                    f"Protocol No. {pid[1:]}, Article {art['article']}. {art['text']}",
                    source_id=f"echr:{art['id']}",
                )
                sources += 1
        entities = [
            {"id": rid, "type": "Rule", "name": name} for rid, (name, _) in TIMELINE.items()
        ]
        entities += [
            {"id": vid, "type": "Value", "name": text}
            for _, values in TIMELINE.values()
            for _, vid, text, _, _ in values
        ]
        graph.insert.facts({"entities": entities})
        created = 0
        for rid, (_, values) in TIMELINE.items():
            recorded = {
                r.to_entity
                for r in graph.relations.iterate(from_entity=rid, include_invalidated=True)
            }
            for valid_from, vid, _, source, quote in values:  # oldest first: supersede in order
                if vid in recorded:
                    continue
                with contextlib.suppress(Exception):
                    graph.relations.create(
                        rid,
                        "HAS_VALUE",
                        vid,
                        event_time=valid_from,
                        properties={"valid_from": valid_from, "source": source},
                        evidence=[{"source_id": source, "quote": quote}],
                    )
                    created += 1
    return {"protocol_sources": sources, "rules": len(TIMELINE), "values_created": created}


def rules_as_of(day: date | str, graph=None) -> list[dict[str, Any]]:
    """The value of every timeline rule in force on ``day``, read with SelfGraph ``as_of``."""
    day = date.fromisoformat(day) if isinstance(day, str) else day
    own = graph is None
    graph = graph or open_timeline_graph()
    try:
        result = graph.retrieve(entity_ids=list(TIMELINE), depth=1, as_of=day.isoformat())
        names = {e.id: e.name for e in result.subgraph.entities}
        out = []
        for rid, (name, values) in TIMELINE.items():
            current = [
                r
                for r in result.subgraph.relations
                if r.from_entity == rid and r.type == "HAS_VALUE"
            ]
            spec = {vid: (vf, src, quote) for vf, vid, _, src, quote in values}
            vid = current[0].to_entity if current else None
            valid_from, source, quote = spec.get(vid, (None, None, None))
            out.append(
                {
                    "rule": rid,
                    "name": name,
                    "value": names.get(vid) if vid else None,
                    "value_id": vid,
                    "valid_from": valid_from,
                    "source": source,
                    "quote": quote,
                    "history": [(vf, text) for vf, _, text, _, _ in values],
                }
            )
        return out
    finally:
        if own:
            graph.close()
