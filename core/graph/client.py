"""Thin HydraDB connection helper over the neo4j Bolt driver.

HydraDB accepts a subset of OpenCypher, and only auto-commit queries (no BEGIN/COMMIT), so
everything here goes through ``session.run``. The write shapes that are safe to re-run:

- one edge:     ``MERGE (a:L {id: 1})-[:R]->(b:L {id: 2})``
- node batch:   ``UNWIND $rows AS row MERGE (n {id: row.id}) SET n:L, n.name = row.name``
- edge batch:   ``UNWIND $rows AS row CREATE (a {id: row.src})-[:R]->(b {id: row.dst})``
  (inside UNWIND this deduplicates on source, destination and type; a lone CREATE does not)
- edge batch with properties, upserted on the relationship id (nodes must already exist):
  ``UNWIND $rows AS row MATCH (a:L {id: row.f}), (b:L {id: row.t})
  MERGE (a)-[r:R {id: row.id}]->(b) SET r.weight = row.weight``
"""

import os
from collections.abc import Iterator, Sequence
from itertools import batched
from typing import Any

from dotenv import load_dotenv
from neo4j import Driver, GraphDatabase

DEFAULT_URI = "bolt://127.0.0.1:7687"
DATABASE = "default"
BATCH_SIZE = 1000  # the server rejects UNWIND batches above 1024 rows


def settings() -> tuple[str, str]:
    """Return (uri, token) from the environment or .env."""
    load_dotenv()
    token = os.environ.get("HYDRADB_TOKEN")
    if not token:
        raise RuntimeError("HYDRADB_TOKEN is not set; run `make up` or see .env.example")
    return os.environ.get("HYDRADB_URI", DEFAULT_URI), token


def connect() -> Driver:
    uri, token = settings()
    driver = GraphDatabase.driver(uri, auth=("neo4j", token))
    driver.verify_connectivity()
    return driver


def run(driver: Driver, query: str, **params: Any) -> list[dict[str, Any]]:
    """Run one auto-commit query and return its rows."""
    with driver.session(database=DATABASE) as session:
        return [record.data() for record in session.run(query, params)]


def batches(rows: Sequence[dict[str, Any]], size: int = BATCH_SIZE) -> Iterator[list[dict]]:
    for chunk in batched(rows, size):
        yield list(chunk)


def write_batched(driver: Driver, query: str, rows: Sequence[dict[str, Any]]) -> None:
    """Run an ``UNWIND $rows`` write in batches the server accepts."""
    for chunk in batches(rows):
        run(driver, query, rows=chunk)
