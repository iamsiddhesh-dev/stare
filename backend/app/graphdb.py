"""Read-only access to the Stare graph in HydraDB (one SelfGraph namespace)."""

import json
from functools import cache
from typing import Any

from selfgraph.stores.hydradb import _sk

from backend.app import ROOT
from core.graph import client
from core.graph.schema import NAMESPACE

BUILD_LOG = ROOT / "bench" / "results" / "graph_build.json"


@cache
def driver():
    return client.connect()


def run(query: str, **params: Any) -> list[dict[str, Any]]:
    return client.run(driver(), query, **params)


def node_id(sid: str) -> int:
    """SelfGraph's integer node id in HydraDB for a string id such as ``case:42``."""
    return _sk(NAMESPACE, sid)


def doc(text: str | None) -> dict[str, Any]:
    return json.loads(text) if text else {}


def source_text(source_id: str) -> str | None:
    """The text SelfGraph stored for one source (its first chunk)."""
    versions = run(
        "MATCH (v:SourceVersion) WHERE v.ns = $ns AND v.source_id = $s RETURN v.sid AS sid",
        ns=NAMESPACE,
        s=source_id,
    )
    if not versions:
        return None
    rows = run(
        "MATCH (c:Chunk) WHERE c.id IN $ids RETURN c.doc AS doc",
        ids=[node_id(f"{versions[0]['sid']}:chunk:0")],
    )
    return doc(rows[0]["doc"]).get("text") if rows else None


def counts() -> tuple[int | None, int | None]:
    """Entities and relations (history included), as the last graph build counted them.

    Counting live means scanning every edge, which takes longer than HydraDB's query timeout.
    """
    if not BUILD_LOG.exists():
        return None, None
    found = json.loads(BUILD_LOG.read_text(encoding="utf-8"))["counts"]
    return found["nodes"]["Entity"], found["edges"]["all_relates_incl_history"]


def snapshot_date() -> str:
    """The day the article nodes were last written by the graph build."""
    rows = run(
        "MATCH (a:Entity) WHERE a.id IN $ids RETURN a.doc AS doc", ids=[node_id("article:5")]
    )
    return doc(rows[0]["doc"]).get("updated_at", "")[:10] if rows else ""
