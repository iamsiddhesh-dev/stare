"""The API end to end with a fake graph and a fake model: no HydraDB, dataset or key."""

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.app import citations, engine, rules, settings
from backend.app.engine import Engine
from backend.app.main import create_app
from backend.app.retrieval import Retrieved
from backend.app.seed import SAMPLE_DATE, SAMPLE_FACTS, SAMPLE_RUN, seed
from backend.app.store import Store
from bench.metrics import LABELS
from core.llm import CacheMiss, Reply
from core.retrievers import graph as G

ROOT = Path(__file__).parents[1]
TYPES = (ROOT / "frontend" / "src" / "api" / "types.ts").read_text("utf-8")
TIMELINE = {
    "rule:filing-limit": [("value:six-months", "1953-09-03", "2022-01-31"),
                          ("value:four-months", "2022-02-01", None)],
    "rule:significant-disadvantage": [("value:sd-absent", "1953-09-03", "2010-05-31"),
                                      ("value:sd-present", "2010-06-01", None)],
    "rule:domestic-tribunal-safeguard": [("value:dts-in-force", "2010-06-01", "2021-07-31"),
                                         ("value:dts-deleted", "2021-08-01", None)],
    "rule:relinquishment-objection": [("value:ro-allowed", "1998-11-01", "2021-07-31"),
                                      ("value:ro-removed", "2021-08-01", None)],
}  # fmt: skip
FACTS = "The applicant was held in detention for 14 months without review."


def interface(name: str) -> set[str]:
    """The field names of one TypeScript interface, so the two sides cannot drift apart."""
    body = re.search(rf"export interface {name}(?: extends \w+)? \{{(.*?)\n\}}", TYPES, re.S)
    assert body, name
    return set(re.findall(r"^  (\w+)\??:", body.group(1), re.M))


class FakeChat:
    def __init__(self, predicted, explained):
        self.replies = [json.dumps({"alleged": predicted, "violated": []}), json.dumps(explained)]
        self.seen = []

    def chat(self, messages):
        self.seen.append(messages)
        reply = self.replies[0 if "predict" in messages[0]["content"] else 1]
        if reply == "null":
            raise CacheMiss("offline")
        return Reply(reply, 0, 0, None, True)

    def forget(self, messages):
        pass


EXPLAINED = {
    "provisions": {
        "5": {"answer": "Detention engages Article 5 [1][2]. See LexGLUE #91277 [2]."},
        "6": {"answer": "Access to a lawyer is open [9].", "review_question": "Was he charged?"},
    },
    "summary": "Article 5 likely applies [1].",
    "outside": [{"article": "13", "note": "Check whether any remedy existed."}],
}


def fake_retrieval(paragraphs):
    seeds = [(i, 0.4 - i / 100) for i in range(10)]
    alleges = {i: (["5"] if i < 6 else ["6"]) for i in range(10)}
    violates = {i: (["5"] if i < 4 else []) for i in range(10)}
    paths = G.Paths(seeds=seeds, alleges=alleges, violates=violates)
    return Retrieved(
        facts=paragraphs,
        context="CONTEXT",
        paths=paths,
        candidates=G.score(paths, G.DEFAULTS),
        table=G.evidence_table(paths, G.DEFAULTS),
        excerpt=lambda case_id: f"Paragraph of case {case_id}.",
        passage=lambda article: ("3", f"Text of article {article}."),
    )


@pytest.fixture
def stubs(monkeypatch):
    priors = {a: 0.05 for a in LABELS} | {"6": 0.60, "5": 0.18}
    monkeypatch.setattr(G, "article_nodes", lambda: {a: {"prior_b": p} for a, p in priors.items()})
    monkeypatch.setattr(
        rules,
        "timeline",
        lambda: {
            rule: [{"value": v, "valid_from": f, "valid_to": t} for v, f, t in versions]
            for rule, versions in TIMELINE.items()
        },
    )
    monkeypatch.setattr(
        citations,
        "resolve",
        lambda ids: {i: {"node": i, "evidence": f"ev:{i}"} for i in ids if i != "case:91277"},
    )
    monkeypatch.setattr(engine, "filing_source_text", lambda: "four months")


def client_for(chat):
    config = settings.load()
    eng = Engine(config, retrieval=fake_retrieval, chat=chat)
    eng.info = {"graph_snapshot": "2026-12-13", "nodes": 10, "edges": 20}
    store = Store(":memory:")
    seed(store)
    return TestClient(create_app(config, eng, store, warm=False))


@pytest.fixture
def client(stubs):
    return client_for(FakeChat(["5", "6"], EXPLAINED))


def analyze(client, **changes):
    body = {"facts": FACTS, "date": "2021-03-03", "pack": "echr", **changes}
    return client.post("/analyze", json=body)


def test_analyze_cites_only_what_resolves(client):
    response = analyze(client)
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == interface("AnalyzeResponse")
    assert body["citations_verified"] is True and body["sample"] is False

    five, six = body["provisions"]
    assert set(five) == interface("Provision")
    assert set(five["graph"]) == interface("GraphCandidate")
    assert set(five["precedents"]) == interface("Precedents")
    assert set(five["precedents"]["supports"][0]) == interface("Precedent")
    assert set(five["sources"][0]) == interface("Source")
    assert set(body["evidence_table"][0]) == interface("EvidenceRow")
    assert set(five["in_force"]) == interface("InForce")

    assert (five["id"], five["status"]) == ("5", "likely")
    assert five["answer"] == "Detention engages Article 5 [1][2]."  # the invented case is gone
    assert "91277" in five["citations"]["hidden"][0]["ref"]
    assert five["citations"]["verified"] == len(five["sources"]) == 4
    assert [s["id"] for s in five["sources"]] == ["echr:5", "case:0", "case:1", "echr:P15-4"]
    assert [p["number"] for p in five["precedents"]["supports"]] == [0, 1, 2]
    assert [p["number"] for p in five["precedents"]["against"]] == [4, 5]
    assert not any(p["violation"] for p in five["precedents"]["against"])

    assert (six["id"], six["status"]) == ("6", "needs_review")  # model yes, graph no
    assert "does not back it" in six["review_reason"]
    assert six["answer"] == "Access to a lawyer is open."  # [9] has no source
    assert six["review_question"] == "Was he charged?"

    numbers = {s["n"] for p in body["provisions"] for s in p["sources"]}
    cited = citations.markers(body["summary"]["text"])
    assert cited <= numbers and len(cited) == 2  # the summary and the dated filing limit
    sentence = "six months if it was taken before 1 February 2022, four months if on or after"
    assert sentence in body["summary"]["text"]
    assert "final domestic decision" in five["in_force"]["notes"]
    assert [o["id"] for o in body["out_of_scope"]] == ["13"]
    assert body["citation_count"] == 11  # 2 articles, 4 cases, 1 protocol + 4 more precedents
    assert client.get(f"/analyses/{body['run_id']}").json()["run_id"] == body["run_id"]


def test_graph_only_needs_no_model(stubs):
    chat = FakeChat([], {})
    body = analyze(client_for(chat), mode="graph_only").json()
    assert chat.seen == [] and body["model"] is None and body["summary"] is None
    assert {p["status"] for p in body["provisions"]} == {"needs_review"}
    assert all(p["answer"] is None and p["sources"] for p in body["provisions"])


def test_model_failure_is_reported(stubs):
    chat = FakeChat(["5"], None)
    response = analyze(client_for(chat))
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "llm_unavailable"


def test_bad_requests_use_the_error_shape(client):
    for changes, code in (
        ({"facts": ""}, "bad_request"),
        ({"facts": "x" * 16_001}, "bad_request"),
        ({"date": "yesterday"}, "bad_request"),
        ({"pack": "in-bns"}, "pack_unavailable"),
    ):
        body = analyze(client, **changes).json()
        assert body["error"]["code"] == code, changes
        assert set(body["error"]) == {"code", "message", "ref", "at"}
    assert client.get("/analyses/nope").json()["error"]["code"] == "not_found"
    assert client.get("/nothing").json()["error"]["code"] == "not_found"


def test_matter_audit_trail_and_law_watch(client):
    run = analyze(client).json()
    created = client.post(
        "/matters",
        json={"title": "A v. B", "facts": FACTS, "relevant_date": "2021-03-03",
              "pack": "echr", "run_id": run["run_id"]},
    ).json()  # fmt: skip
    assert set(created) == interface("MatterSummary") | interface("MatterDetail")
    assert created["open_reviews"] == 1
    assert client.get(f"/analyses/{run['run_id']}").json()["matter_id"] == created["id"]

    verify = {"provision_id": "6", "decision": "kept", "reason": "Charged", "by": "A. Novak"}
    event = client.post(f"/audit/{run['run_id']}/verify", json=verify).json()
    assert set(event) == interface("AuditEvent")
    assert event["event"] == "Counsel kept Article 6"

    matter = client.get(f"/matters/{created['id']}").json()
    assert [e["event"] for e in matter["audit"]] == ["Counsel kept Article 6", "Analysis 01"]
    assert matter["open_reviews"] == 0
    assert matter["analyses"][0]["chips"][1] == {"label": "Art. 6 kept by counsel", "tone": "muted"}

    note = client.post(f"/matters/{created['id']}/notes", json={"by": "A. Novak", "text": "Hi"})
    assert set(note.json()) == interface("MatterNote")
    patched = client.patch(f"/matters/{created['id']}", json={"status": "Filed"}).json()
    assert patched["status"] == "Filed"


def test_law_watch_shows_the_filing_limit_change(client):
    watch = client.get("/matters/ilyin/law-watch").json()
    assert set(watch) == interface("LawWatchResponse")
    (change,) = watch["since_opened"]
    assert set(change) == interface("LawChange")
    assert change["date"] == "2022-02-01" and change["affects"] is True
    assert (
        "six months still applies if its final domestic decision was taken before" in change["text"]
    )
    assert [c["date"] for c in watch["earlier"]] == ["2021-08-01", "2021-08-01", "2010-06-01"]

    listed = client.get("/matters").json()
    assert set(listed["stats"]) == interface("MatterStats")
    assert listed["matters"][0]["id"] == "ilyin" and listed["matters"][0]["law_changes"] == 1


def test_static_endpoints(client, monkeypatch):
    from backend.app import main

    monkeypatch.setattr(main, "train_labels", lambda: [{"labels_a": ["5"], "labels_b": ["5"]}])
    monkeypatch.setattr(main, "train_facts", lambda number: ["1. He was arrested."])
    assert set(client.get("/cases/0").json()) == interface("CaseDetail")
    assert client.get("/cases/9").json()["error"]["code"] == "not_found"
    assert set(client.get("/benchmark").json()) == interface("BenchmarkResponse")
    pack = client.get("/packs/in-bns").json()
    assert set(pack) == interface("IndiaPack") and set(pack["rows"][0]) == interface("PackMapping")
    assert client.get("/health").json()["status"] == "ready"


def test_in_force_follows_the_date(stubs):
    before, after = rules.in_force("2021-03-03"), rules.in_force("2023-01-01")
    assert before["version"].endswith("Protocol No. 14") and before["valid_to"] == "2021-07-31"
    assert after["version"].endswith("Protocol No. 15") and after["valid_to"] is None
    assert rules.version_on("rule:filing-limit", "2022-01-31")["value"] == "value:six-months"
    assert rules.version_on("rule:filing-limit", "2022-02-01")["value"] == "value:four-months"
    assert rules.filing_sentence(4).endswith("four months if on or after that day [4].")
    later = rules.law_watch("echr", "2021-01-01", "2022-03-01")["since_opened"]
    (limit,) = [c for c in later if c["affects"]]
    assert "four months applies" in limit["text"]


def test_the_sample_matter_is_the_one_the_web_app_offers():
    sample = (ROOT / "frontend" / "src" / "api" / "sample.ts").read_text("utf-8")
    assert f"'{SAMPLE_FACTS}'" in sample and f"'{SAMPLE_DATE}'" in sample


def test_the_recorded_sample_analysis_keeps_the_contract():
    run = json.loads(SAMPLE_RUN.read_text(encoding="utf-8"))
    assert set(run) == interface("AnalyzeResponse") and run["citations_verified"] is True
    assert all(set(p) == interface("Provision") for p in run["provisions"])
    numbers = {s["n"] for p in run["provisions"] for s in p["sources"]}
    assert citations.markers(run["summary"]["text"]) <= numbers
    for p in run["provisions"]:
        assert citations.markers(p["answer"]) <= numbers
