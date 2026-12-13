"""Prove HydraDB is reachable and that our write shapes are idempotent."""

from core.graph import client

# fixed ids far from anything else, so repeated runs hit the same nodes
NODES = [{"id": 9_000_001, "name": "a"}, {"id": 9_000_002, "name": "b"}]
EDGES = [{"src": 9_000_001, "dst": 9_000_002}]

MERGE_EDGE = (
    "MERGE (a:SmokeNode {id: 9000001, name: 'a'})"
    "-[:SMOKE_MERGE]->(b:SmokeNode {id: 9000002, name: 'b'})"
)
NODE_BATCH = "UNWIND $rows AS row MERGE (n {id: row.id}) SET n:SmokeNode, n.name = row.name"
EDGE_BATCH = "UNWIND $rows AS row CREATE (a {id: row.src})-[:SMOKE_BATCH]->(b {id: row.dst})"


def count(driver, pattern: str) -> int:
    return client.run(driver, f"MATCH {pattern} RETURN count(*) AS total")[0]["total"]


def counts(driver) -> dict[str, int]:
    return {
        "nodes": count(driver, "(n:SmokeNode)"),
        "merge_edges": count(driver, "(a:SmokeNode)-[:SMOKE_MERGE]->(b)"),
        "batch_edges": count(driver, "(a:SmokeNode)-[:SMOKE_BATCH]->(b)"),
    }


def write(driver) -> None:
    client.run(driver, MERGE_EDGE)
    client.write_batched(driver, NODE_BATCH, NODES)
    client.write_batched(driver, EDGE_BATCH, EDGES)


def main() -> None:
    with client.connect() as driver:
        write(driver)
        first = counts(driver)
        write(driver)
        second = counts(driver)

    print(f"after first write:  {first}")
    print(f"after second write: {second}")
    expected = {"nodes": 2, "merge_edges": 1, "batch_edges": 1}
    if first != expected or second != expected:
        raise SystemExit(f"FAIL: expected {expected} both times")
    print("OK: hydradb writes are idempotent")


if __name__ == "__main__":
    main()
