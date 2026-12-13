"""Graph scoring and output shape, without a running HydraDB (article nodes are stubbed)."""

import pytest

from bench.metrics import LABELS
from core.graph.schema import article_eid, concept_key, label_of, phrases
from core.retrievers import graph as G

PRIORS = {a: 0.05 for a in LABELS} | {"6": 0.60, "3": 0.19, "5": 0.18}


@pytest.fixture(autouse=True)
def stub_articles(monkeypatch):
    monkeypatch.setattr(G, "article_nodes", lambda: {a: {"prior_b": p} for a, p in PRIORS.items()})


def make_paths():
    seeds = [(i, 0.3) for i in range(10)]
    alleges = {i: ["6"] for i in range(10)}
    for i in range(4):
        alleges[i] = ["6", "11"]  # rare article 11 in 4 of 10 neighbours
    violates = {i: (["11"] if i < 3 else []) for i in range(10)}
    concepts = [
        {
            "concept": "trade union",
            "id": "concept:trade-union",
            "article": "11",
            "lift": 6.0,
            "cases": 80,
            "source": "echr:11",
        }
    ]
    return G.Paths(
        seeds=seeds, alleges=alleges, violates=violates, concepts=concepts, accessory={"14"}
    )


def test_ids_round_trip():
    assert article_eid("P1-1") == "article:p1-1"
    assert label_of("article:p1-1") == "P1-1"
    assert concept_key("Pre-trial  Detention") == "pre trial detention"
    assert "pre trial detention" in phrases("He was held in pre-trial detention for years.")


def test_base_rate_correction_and_shape():
    cands = G.score(make_paths(), {"k_seeds": 10, "sim_power": 1, "alpha": 1.0, "threshold": 0.5})
    by = {c.article: c for c in cands}
    # 40% share of a 5%-prior article beats 100% share of a 60%-prior article after correction
    assert by["11"].score > by["6"].score
    assert by["11"].support == "strong"
    assert (
        by["11"].evidence[:3] == ["case:0", "case:1", "case:2"] and "echr:11" in by["11"].evidence
    )
    assert "4 of 10 most similar past cases" in by["11"].path and "trade union" in by["11"].path
    assert set(by["11"].as_dict()) >= {"article", "score", "path", "evidence", "routes"}
    pred = G.predict_from(cands, violated_threshold=0.6)
    assert "11" in pred["b"] and "11" in pred["a"] and "6" not in pred["a"]


def test_accessory_rule_holds_back_a_lone_article():
    paths = G.Paths(seeds=[(0, 0.5)], alleges={0: ["14"]}, violates={0: []}, accessory={"14"})
    params = {"k_seeds": 1, "sim_power": 1, "alpha": 0.0, "threshold": 0.5}
    held = {c.article: c for c in G.score(paths, {**params, "use_rules": True})}["14"]
    free = {c.article: c for c in G.score(paths, {**params, "use_rules": False})}["14"]
    assert held.score < 1 <= free.score
    assert free.routes["rules"]  # the rule is still shown as a path
