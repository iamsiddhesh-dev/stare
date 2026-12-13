"""Prove SelfGraph works on top of HydraDB: insert, retrieve with evidence, and dated supersede.

No LLM: the "balanced" level extracts with spaCy, which is free and local.
"""

import contextlib

from selfgraph import SyncSelfGraph
from selfgraph.errors import ConflictError
from selfgraph.stores.hydradb import HydraDBStore

from core.graph import client

TEXT = "The European Court of Human Rights in Strasbourg heard an application against France."
SCHEMA = {
    "entities": [{"name": "Person"}, {"name": "Company"}],
    "relations": [
        {
            "type": "WORKS_AT",
            "from": {"types": ["Person"], "max_count": 1},
            "to": {"types": ["Company"]},
        }
    ],
}


def open_graph(namespace: str, **options) -> SyncSelfGraph:
    uri, token = client.settings()
    store = HydraDBStore(uri, auth=("neo4j", token))
    return SyncSelfGraph(store, namespace=namespace, level="balanced", **options)


def insert_and_retrieve() -> None:
    with open_graph("smoke-text") as graph:
        graph.insert.text(TEXT, source_id="smoke:note-1")
        result = graph.retrieve("Which court heard the application?", numbered=True)

    print(f"evidence ({len(result.evidence)} items):")
    for item in result.evidence:
        print(f"  [{item.n}] {item.kind}: {item.text}")
    if not result.evidence:
        raise SystemExit("FAIL: retrieve returned no evidence")


def seed_employment(graph: SyncSelfGraph) -> None:
    """Record two dated employers once; a rerun finds them and writes nothing."""
    for name, kind, entity_id in (
        ("Ann", "Person", "person:ann"),
        ("Acme", "Company", "company:acme"),
        ("Globex", "Company", "company:globex"),
    ):
        with contextlib.suppress(ConflictError):
            graph.entities.create(name, kind, id=entity_id)

    history = graph.relations.iterate(from_entity="person:ann", include_invalidated=True)
    recorded = {relation.to_entity for relation in history}
    for company, since in (("company:acme", "2024-01-01"), ("company:globex", "2025-01-01")):
        if company not in recorded:
            graph.relations.create("person:ann", "WORKS_AT", company, event_time=since)


def supersede_and_read_as_of() -> None:
    with open_graph("smoke-time", schema=SCHEMA, contradiction="supersede") as graph:
        seed_employment(graph)
        current = graph.retrieve("Ann").subgraph.relations
        past = graph.retrieve("Ann", as_of="2024-06-01").subgraph.relations

    now = [r.to_entity for r in current]
    then = [r.to_entity for r in past]
    print(f"employer now: {now}")
    print(f"employer on 2024-06-01: {then}")
    if len(now) != 1 or len(then) != 1 or now == then:
        raise SystemExit("FAIL: supersede / as_of did not separate the two employers")


def main() -> None:
    insert_and_retrieve()
    supersede_and_read_as_of()
    print("OK: selfgraph works on hydradb")


if __name__ == "__main__":
    main()
