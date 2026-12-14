"""Put the pack into HydraDB through SelfGraph, with every replacement dated.

    uv run python -m core.packs.india.load          # load (safe to re-run) and print counts

Graph, in its own namespace so it never touches the ECHR graph:

    (ipc:420)    -[REPLACED_BY  {event_time: 2024-07-01}]-> (bns:318(4))
    (ipc:124a)   -[REPEALED_BY  {event_time: 2024-07-01}]-> (act:bns)     deleted
    (bns:111)    -[INTRODUCED_BY {event_time: 2024-07-01}]-> (act:bns)    new

Reading the graph ``as_of`` a day before 2024-07-01 shows none of these edges: the IPC still
stands. BNS 106(2) has no edge because it was not brought into force.
"""

from selfgraph import SyncSelfGraph
from selfgraph.stores.hydradb import HydraDBStore

from core.graph import client
from core.packs.india import pack
from core.packs.india.classify import section_of

NAMESPACE = "india-ipc-bns"
EDGE_TYPES = ("REPLACED_BY", "REPEALED_BY", "INTRODUCED_BY")
BNS_ACT, IPC_ACT = "act:bns", "act:ipc"
BATCH = 200


def open_graph(namespace: str = NAMESPACE) -> SyncSelfGraph:
    uri, token = client.settings()
    store = HydraDBStore(uri, auth=("neo4j", token))
    return SyncSelfGraph(store, namespace=namespace)


def ipc_id(section: str) -> str:
    return f"ipc:{section}".lower()  # SelfGraph ids are lower case


def bns_id(label: str) -> str:
    return f"bns:{label}".lower()


def facts(data: dict) -> tuple[list[dict], list[dict]]:
    """The entities and relations for the whole pack: one node per section, one edge per pair."""
    in_force = data["in_force"]
    entities = {
        IPC_ACT: {"id": IPC_ACT, "type": "Act", "name": "Indian Penal Code, 1860"},
        BNS_ACT: {"id": BNS_ACT, "type": "Act", "name": "Bharatiya Nyaya Sanhita, 2023"},
    }
    relations: dict[tuple[str, str, str], dict] = {}

    def node(eid: str, kind: str, name: str, **properties) -> str:
        entity = entities.setdefault(
            eid, {"id": eid, "type": kind, "name": name, "properties": properties}
        )
        if subject := properties.get("subject"):  # a section met in two rows keeps the first
            entity["properties"].setdefault("subject", subject)
        return eid

    def edge(source: str, etype: str, target: str, mapping: dict, refs: list[str]) -> None:
        relation = relations.setdefault(
            (source, etype, target),
            {
                "from_entity": source,
                "type": etype,
                "to_entity": target,
                "event_time": in_force,
                "properties": {
                    "change_type": mapping["change_type"],
                    "change_kinds": mapping["change_kinds"],
                    "change_summary": mapping["change_summary"],
                    "source_page": mapping["source_page"],
                    "ipc_refs": [],
                },
            },
        )
        relation["properties"]["ipc_refs"] += [r for r in refs if r]

    for m in data["mappings"]:
        if m["bns"] is None:  # deleted
            section = m["ipc"][0]
            source = node(ipc_id(section), "Ipc", f"IPC {section}", subject=m["subject"])
            edge(source, "REPEALED_BY", BNS_ACT, m, [section])
            continue
        extra = {"not_in_force": True} if m.get("not_in_force") else {}
        target = node(bns_id(m["bns"]), "Bns", f"BNS {m['bns']}", subject=m["subject"], **extra)
        if not m["ipc"]:
            if not extra:
                edge(target, "INTRODUCED_BY", BNS_ACT, m, [])
            continue
        for ref in m["ipc"]:
            section = section_of(ref)
            source = node(ipc_id(section), "Ipc", f"IPC {section}")
            edge(source, "REPLACED_BY", target, m, [ref])
    return list(entities.values()), list(relations.values())


def load(graph: SyncSelfGraph) -> dict:
    """Upsert the pack. Re-running with the same mapping.json writes nothing new."""
    entities, relations = facts(pack.load())
    for start in range(0, len(entities), BATCH):
        graph.insert.facts({"entities": entities[start : start + BATCH]})
    for start in range(0, len(relations), BATCH):
        graph.insert.facts({"relations": relations[start : start + BATCH]})
    return {"entities": len(entities), "relations": len(relations)}


def relations_at(graph: SyncSelfGraph, entity_id: str, as_of: str) -> list:
    """The pack's edges touching one section as the law stood on ``as_of`` (YYYY-MM-DD)."""
    result = graph.neighbors(entity_id, depth=1, types=list(EDGE_TYPES), as_of=as_of)
    return list(result.relations)


def counts(namespace: str = NAMESPACE) -> dict:
    """Current edge and node counts of the namespace."""
    out: dict = {}
    with client.connect() as driver:
        nodes = "MATCH (n:Entity) WHERE n.ns = $ns RETURN count(*) AS n"
        out["entities"] = client.run(driver, nodes, ns=namespace)[0]["n"]
        for etype in EDGE_TYPES:
            query = (
                "MATCH (a:Entity)-[r:RELATES]->(b:Entity) WHERE r.ns = $ns AND r.etype = $t "
                "AND r.is_current = true RETURN count(*) AS n"
            )
            out[etype] = client.run(driver, query, ns=namespace, t=etype)[0]["n"]
    return out


def main() -> None:
    with open_graph() as graph:
        print("written:", load(graph))
    print("in the graph:", counts())


if __name__ == "__main__":
    main()
