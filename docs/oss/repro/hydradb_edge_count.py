"""Time count(*) over relationships as the graph grows (HydraDB 0.5.0).

Needs only the neo4j driver. Writes its own ReproNode / REPRO_LINK data, so it can share a
node with other graphs, but use a throwaway one if you want clean numbers.

    python hydradb_edge_count.py                       # bolt://127.0.0.1:7687
    HYDRADB_URI=... HYDRADB_TOKEN=... python hydradb_edge_count.py
"""

import os
import platform
import time

from neo4j import GraphDatabase

URI = os.environ.get("HYDRADB_URI", "bolt://127.0.0.1:7687")
TOKEN = os.environ.get("HYDRADB_TOKEN", "local-development-token-32-bytes")
SIZES = [int(x) for x in os.environ.get("SIZES", "2000,5000,10000,20000,30000").split(",")]
PAD = "x" * int(os.environ.get("PAD_BYTES", "600"))  # a JSON record on each edge
BATCH = 1000
NODES = 2000
BASE = 7_000_000_000  # node ids well away from anything else in the store

LOAD_NODES = "UNWIND $rows AS row MERGE (n {id: row.id}) SET n:ReproNode, n.name = row.name"
LOAD_EDGES = (
    "UNWIND $rows AS row MATCH (a:ReproNode {id: row.src}), (b:ReproNode {id: row.dst}) "
    "MERGE (a)-[r:REPRO_LINK {id: row.id}]->(b) "
    "SET r.kind = row.kind, r.current = row.current, r.doc = row.doc"
)


# each pair differs only in where the `kind` filter is written
def where(kind: str, tail: str) -> str:
    return (
        "MATCH (a:ReproNode)-[r:REPRO_LINK]->(b) "
        f"WHERE r.kind = '{kind}' AND r.current = true RETURN {tail}"
    )


def inline(kind: str, tail: str) -> str:
    return (
        f"MATCH (a:ReproNode)-[r:REPRO_LINK {{kind: '{kind}'}}]->(b) "
        f"WHERE r.current = true RETURN {tail}"
    )


COUNT, FIRST = "count(*) AS n", "a.id AS n LIMIT 10"
QUERIES = {
    "no filter, count": "MATCH (a:ReproNode)-[r:REPRO_LINK]->(b) RETURN count(*) AS n",
    "WHERE common, count": where("common", COUNT),
    "inline common, count": inline("common", COUNT),
    "WHERE common, LIMIT 10": where("common", FIRST),
    "inline common, LIMIT 10": inline("common", FIRST),
    "WHERE rare, count": where("rare", COUNT),
    "inline rare, count": inline("rare", COUNT),
}


def timed(session, query: str) -> str:
    start = time.perf_counter()
    try:
        rows = list(session.run(query))
        n = f"{rows[0]['n']}" if query.endswith("count(*) AS n") else f"{len(rows)} rows"
    except Exception as error:
        reason = "timeout" if "timeout" in str(error) else str(error)[:120]
        return f"{reason} after {time.perf_counter() - start:.1f}s"
    return f"{n} in {time.perf_counter() - start:.1f}s"


def main() -> None:
    with GraphDatabase.driver(URI, auth=("neo4j", TOKEN)) as driver:
        print(f"server: {driver.get_server_info().agent}, client: {platform.platform()}")
        with driver.session(database="default") as session:

            def write(query: str, rows: list[dict]) -> None:
                for i in range(0, len(rows), BATCH):
                    session.run(query, rows=rows[i : i + BATCH]).consume()

            write(LOAD_NODES, [{"id": BASE + i, "name": f"n{i}"} for i in range(NODES)])
            loaded = 0
            for size in SIZES:
                rows = [
                    {
                        "id": BASE + NODES + i,
                        "src": BASE + i % NODES,
                        "dst": BASE + (i * 7 + 1 + i // NODES) % NODES,
                        "kind": "rare" if i % 1000 == 0 else "common" if i % 2 else "other",
                        "current": True,
                        "doc": PAD,
                    }
                    for i in range(loaded, size)
                ]
                write(LOAD_EDGES, rows)
                loaded = size
                print(f"\n{size} REPRO_LINK edges (~half 'common', 0.1% 'rare')")
                for name, query in QUERIES.items():
                    print(
                        f"  {name:24} first: {timed(session, query):26} "
                        f"again: {timed(session, query)}"
                    )


if __name__ == "__main__":
    main()
