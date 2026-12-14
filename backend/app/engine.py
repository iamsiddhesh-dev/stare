"""From facts and a date to the analysis the web app shows (docs/api.md).

One request is: one query embedding and TF-IDF search, a handful of Cypher reads, the
benchmarked prediction call, then one call that explains it with citations. Everything a reader
can follow (sources, paths, precedents, dates) is built here from the graph, never by the model.
"""

import logging
import re
import threading
import time
from functools import cache

import openai

from backend.app import citations, explain, graphdb, rules
from backend.app.citations import Allowed
from backend.app.errors import ApiFailure, now
from backend.app.llm import Chat
from backend.app.retrieval import GraphRetrieval, Retrieved
from backend.app.settings import Settings
from bench.metrics import LABELS
from core.graph.schema import CONVENTION_SOURCES, case_eid
from core.llm import CacheMiss
from core.prompts import TITLES, build_messages, parse_answer
from core.retrievers.graph import CASE_EDGES_QUERY, Candidate

log = logging.getLogger("stare")

CONVENTION_URL = "https://www.echr.coe.int/documents/d/echr/convention_ENG"
ARTICLES = {n.removeprefix("P1-") for n in CONVENTION_SOURCES}
PROTOCOLS = {"1", "14", "15"}
PRECEDENTS_PER_SIDE = 3
CASE_SOURCES = 2


def paragraphs(text: str) -> list[str]:
    """User text as the dataset's facts are: a list of paragraphs."""
    return [p.strip() for p in re.split(r"\n+", text) if p.strip()]


def shorten(text: str, limit: int) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:") + " …"


def article_word(article: str) -> str:
    if article.startswith("P1-"):
        return f"Article {article[3:]} of Protocol No. 1"
    return f"Article {article}"


def joined(items: list[str]) -> str:
    if len(items) < 2:
        return "".join(items)
    return f"{', '.join(items[:-1])} and {items[-1]}"


def labels_word(labels: list[str]) -> str:
    if not labels:
        return "no article"
    ordered = sorted(labels, key=LABELS.index)
    return f"Article{'s' if len(ordered) > 1 else ''} {joined(ordered)}"


@cache
def filing_source_text() -> str:
    text = graphdb.source_text(rules.FILING_SOURCE) or ""
    # SelfGraph's chunk starts with the "Protocol No. 15, Article 4." heading the build added.
    return re.sub(r"^Protocol No\. \d+, Article \d+\.\s*", "", text)


# ---------- which provisions, and why ----------


def backed(candidate: Candidate | None) -> bool:
    """The graph agrees: strong support, or more common than usual among similar cases."""
    return candidate is not None and (candidate.score >= 1 or candidate.lift >= 1.2)


def plan(candidates: list[Candidate], predicted: list[str] | None) -> list[dict]:
    """Ranked provisions with status. ``predicted`` is None for a graph-only result.

    The model and the graph agreeing is "likely"; either one alone is for counsel to decide.
    """
    by_article = {c.article: c for c in candidates}
    score = lambda a: by_article[a].score if a in by_article else 0.0  # noqa: E731
    if predicted is None:
        chosen = [c.article for c in candidates if c.score >= 1]
        chosen = chosen or [c.article for c in candidates if c.lift >= 1][:2]
        reason = (
            "Graph-only result: no language model checked these facts, so treat this provision "
            "as needing review."
        )
        return [{"id": a, "status": "needs_review", "review_reason": reason} for a in chosen]

    likely = sorted((a for a in predicted if backed(by_article.get(a))), key=score, reverse=True)
    out = [{"id": a, "status": "likely", "review_reason": None} for a in likely]
    review = []
    for a in predicted:
        if a in likely:
            continue
        c = by_article.get(a)
        if c is None or not c.cases_alleging:
            why = "no similar past case alleges it"
        elif c.lift < 0.8:
            why = f"similar past cases allege {article_word(a)} less often than the average case"
        else:
            why = f"similar past cases allege {article_word(a)} no more often than the average case"
        review.append(
            (a, f"The model predicts {article_word(a)}, but the graph does not back it: {why}.")
        )
    for c in candidates:
        if c.score >= 1 and c.article not in predicted:
            review.append(
                (
                    c.article,
                    f"Similar past cases point to {article_word(c.article)} "
                    f"(lift {c.lift:.1f}×), but the model did not find that complaint in these "
                    "facts.",
                )
            )
    review.sort(key=lambda item: score(item[0]), reverse=True)
    return out + [
        {
            "id": a,
            "status": "needs_review",
            "review_reason": f"{why} When the two disagree, Stare asks counsel to decide.",
        }
        for a, why in review
    ]


# ---------- sources, precedents, paths ----------


class Sources:
    """Numbers each document once across the whole response."""

    def __init__(self):
        self.by_id: dict[str, dict] = {}

    def add(self, source_id: str, kind: str, label: str, text: str, url: str | None) -> dict:
        if source_id not in self.by_id:
            self.by_id[source_id] = {
                "n": len(self.by_id) + 1,
                "kind": kind,
                "id": source_id,
                "label": label,
                "text": text,
                "url": url,
            }
        return self.by_id[source_id]

    def drop(self, ids: set[str]) -> None:
        for source_id in ids:
            self.by_id.pop(source_id, None)


def convention_source(sources: Sources, r: Retrieved, article: str) -> dict:
    number, text = r.passage(article)
    where = article_word(article) + (f" § {number}" if number else "")
    return sources.add(
        f"echr:{article}",
        "convention",
        f"Convention text · {where}",
        f"“{shorten(text, 600)}”",
        CONVENTION_URL,
    )


def case_source(sources: Sources, r: Retrieved, case_id: int) -> dict:
    similarity = dict(r.paths.seeds)[case_id]
    return sources.add(
        case_eid(case_id),
        "case",
        f"Past case · LexGLUE #{case_id} · similarity {similarity:.2f} · alleged "
        f"{labels_word(r.paths.alleges.get(case_id, []))}",
        f"“{shorten(r.excerpt(case_id), 500)}”",
        f"/cases/{case_id}",
    )


def provision_sources(
    sources: Sources, r: Retrieved, article: str, candidate: Candidate | None
) -> list[dict]:
    out = [convention_source(sources, r, article)]
    if candidate:
        backing = [int(p["case"].split(":")[1]) for p in candidate.routes["precedent"]]
    else:
        backing = [c for c, _ in r.paths.seeds if article in r.paths.alleges.get(c, [])]
    out += [case_source(sources, r, c) for c in backing[:CASE_SOURCES]]
    out.append(
        sources.add(
            rules.FILING_SOURCE,
            "protocol",
            rules.FILING_LABEL,
            f"“{shorten(filing_source_text(), 400)}”",
            rules.P15_URL,
        )
    )
    return out


def precedents(r: Retrieved, article: str) -> dict:
    """Similar past cases that alleged the article, split by what the Court found."""
    sides: dict[bool, list[tuple[int, float]]] = {True: [], False: []}
    for case_id, similarity in r.paths.seeds:
        if article in r.paths.alleges.get(case_id, []):
            sides[article in r.paths.violates.get(case_id, [])].append((case_id, similarity))

    def rows(found: list[tuple[int, float]], violation: bool) -> list[dict]:
        return [
            {
                "id": case_eid(c),
                "number": c,
                "similarity": round(similarity, 4),
                "excerpt": shorten(r.excerpt(c), 220),
                "violation": violation,
                "url": f"/cases/{c}",
            }
            for c, similarity in found[:PRECEDENTS_PER_SIDE]
        ]

    return {
        "supports": rows(sides[True], True),
        "against": rows(sides[False], False),
        "supports_total": len(sides[True]),
        "against_total": len(sides[False]),
        "seeds": len(r.paths.seeds),
        "query": CASE_EDGES_QUERY,
    }


def graph_paths(article: str, candidate: Candidate | None, sources: list[dict]) -> list[dict]:
    """facts -> concept -> article and facts -> precedent -> article, as the diagram draws them."""
    if candidate is None:
        return []
    weak_article = candidate.support == "weak"
    mids = []
    concept = next((c for c in candidate.routes["concepts"] if c["lift"] > 1), None)
    if concept:
        cites = [s["n"] for s in sources if s["kind"] == "convention"]
        mids.append(
            (
                "concept",
                f"“{concept['concept']}”",
                f"Concept · lift {concept['lift']:.1f}×",
                cites,
                "engages",
                False,
            )
        )
    if candidate.cases_alleging:
        cites = [s["n"] for s in sources if s["kind"] == "case"]
        mids.append(
            (
                "precedent",
                f"{candidate.cases_alleging} of {candidate.seeds} similar cases",
                f"Precedent · lift {candidate.lift:.1f}×",
                cites,
                "alleged",
                candidate.lift < 1,
            )
        )
    facts = {
        "id": "facts",
        "kind": "facts",
        "label": "Facts",
        "caption": None,
        "cites": [],
        "weak": False,
    }
    end = f"article:{article}"
    out = []
    for kind, label, caption, cites, edge, weak in mids:
        mid = f"{kind}:{article}"
        out.append(
            {
                "nodes": [
                    facts,
                    {
                        "id": mid,
                        "kind": kind,
                        "label": label,
                        "caption": caption,
                        "cites": cites,
                        "weak": weak,
                    },
                    {
                        "id": end,
                        "kind": "article",
                        "label": f"Art. {article}",
                        "caption": f"{candidate.support} support",
                        "cites": [],
                        "weak": weak_article,
                    },
                ],
                "edges": [
                    {"from": "facts", "to": mid, "label": None, "weak": False},
                    {"from": mid, "to": end, "label": edge, "weak": weak},
                ],
            }
        )
    return out


# ---------- the engine ----------


class Engine:
    def __init__(self, settings: Settings, retrieval=None, chat: Chat | None = None):
        self.settings = settings
        self.retrieval = retrieval
        self.chat = chat or Chat(settings)
        self.info: dict | None = None  # set once warm: graph snapshot and counts
        self._loading: threading.Thread | None = None
        self._lock = threading.Lock()

    # ----- warm up -----

    def warm(self) -> None:
        started = time.monotonic()
        if self.retrieval is None:
            self.retrieval = GraphRetrieval()
        self.retrieval.warm()
        rules.timeline()
        filing_source_text()
        nodes, edges = graphdb.counts()
        self.info = {"graph_snapshot": graphdb.snapshot_date(), "nodes": nodes, "edges": edges}
        log.info("ready in %.1f s: %s", time.monotonic() - started, self.info)

    def start_warming(self) -> None:
        """Load in the background, once; a failed load is tried again on the next call."""

        def load() -> None:
            try:
                self.warm()
            except Exception:
                log.exception("could not load the engine")

        with self._lock:
            if self.info is None and not (self._loading and self._loading.is_alive()):
                self._loading = threading.Thread(target=load, daemon=True)
                self._loading.start()

    def health(self) -> dict:
        if self.info is None:
            self.start_warming()
            return {"status": "waking", "graph_snapshot": None, "nodes": None, "edges": None}
        return {"status": "ready", **self.info}

    # ----- model calls -----

    def _ask(self, messages: list[dict[str, str]]) -> str:
        try:
            return self.chat.chat(messages).text
        except (openai.OpenAIError, CacheMiss, RuntimeError) as error:
            log.warning("model call failed: %s", type(error).__name__)
            raise ApiFailure("llm_unavailable", "The language model did not answer.") from error

    def predict(self, r: Retrieved) -> list[str]:
        """The benchmarked call: which articles the applicant would allege."""
        messages = build_messages(r.facts, r.context)
        answer = parse_answer(self._ask(messages))
        if not answer["ok"]:
            self.chat.forget(messages)
            raise ApiFailure("llm_unavailable", "The language model's answer could not be read.")
        return answer["alleged"]

    def explain(self, r: Retrieved, findings: list[dict], records: list[dict]) -> dict:
        messages = explain.build_messages(r.facts, findings, records)
        parsed = explain.parse(self._ask(messages))
        if parsed is None:
            self.chat.forget(messages)
            raise ApiFailure("llm_unavailable", "The language model's answer could not be read.")
        return parsed

    # ----- the analysis -----

    def analyze(self, facts_text: str, day: str, mode: str = "full") -> dict:
        if self.info is None:
            self.start_warming()
            raise ApiFailure("engine_unavailable", "The engine is still loading. Try again.")
        started = time.monotonic()
        r = self.retrieval(paragraphs(facts_text))
        predicted = None if mode == "graph_only" else self.predict(r)
        chosen = plan(r.candidates, predicted)
        by_article = {c.article: c for c in r.candidates}

        sources = Sources()
        for item in chosen:
            a = item["id"]
            item["candidate"] = by_article.get(a)
            item["sources"] = provision_sources(sources, r, a, item["candidate"])
            item["precedents"] = precedents(r, a)

        # Resolve every document in the graph before anything can cite it.
        ids = list(sources.by_id)
        for item in chosen:
            for side in ("supports", "against"):
                ids += [row["id"] for row in item["precedents"][side]]
        found = citations.resolve(ids)
        missing = set(ids) - set(found)
        if missing:
            log.error("sources that do not resolve: %s", sorted(missing))
        sources.drop(missing)
        for source_id, source in sources.by_id.items():
            source.update(found[source_id])
        for item in chosen:
            item["hidden"] = [
                {"ref": s["id"], "reason": "not found in the graph"}
                for s in item["sources"]
                if s["id"] in missing
            ]
            item["sources"] = [s for s in item["sources"] if s["id"] not in missing]
            for side in ("supports", "against"):
                rows = item["precedents"][side]
                item["precedents"][side] = [row for row in rows if row["id"] not in missing]

        # The model may point only at the Convention texts and cases it is shown.
        offered = [s for s in sources.by_id.values() if s["kind"] != "protocol"]
        explained = {"provisions": {}, "summary": None, "outside": []}
        if mode == "full" and chosen:
            findings = [
                {
                    "id": item["id"],
                    "title": TITLES[item["id"]],
                    "status": item["status"],
                    "why": (item["candidate"].path + ".")
                    if item["candidate"]
                    else "No similar past case alleged it.",
                    "cites": [s["n"] for s in item["sources"] if s["kind"] != "protocol"],
                }
                for item in chosen
            ]
            explained = self.explain(r, findings, offered)

        allowed = Allowed(
            records=offered,
            cases={int(s["id"].split(":")[1]) for s in offered if s["kind"] == "case"},
            articles=ARTICLES,
            protocols=PROTOCOLS,
            facts=facts_text,
        )
        provisions, in_force = [], rules.in_force(day)
        for item in chosen:
            a, candidate = item["id"], item["candidate"]
            written = explained["provisions"].get(a, {})
            answer = citations.clean(written.get("answer"), allowed)
            question = citations.clean(written.get("review_question"), allowed)
            review = item["status"] == "needs_review"
            provisions.append(
                {
                    "id": a,
                    "title": TITLES[a],
                    "status": item["status"],
                    "confidence": candidate.support if candidate else "weak",
                    "answer": answer.text,
                    "review_reason": item["review_reason"],
                    "review_question": question.text if review else None,
                    "graph": candidate.as_dict() if candidate else None,
                    "paths": graph_paths(a, candidate, item["sources"]),
                    "sources": item["sources"],
                    "precedents": item["precedents"],
                    "citations": {
                        "verified": len(item["sources"]),
                        "hidden": item["hidden"] + answer.hidden + question.hidden,
                    },
                    "in_force": in_force,
                }
            )

        outside = []
        shown = {p["id"] for p in provisions}
        for item in explained["outside"]:
            article = item["article"]
            note = citations.clean(item["note"], allowed)
            if article not in shown and note.text and citations.resolve([f"echr:{article}"]):
                title = explain.OUTSIDE[article]
                outside.append({"id": article, "title": title, "note": note.text})

        summary = None
        written = citations.clean(explained["summary"], allowed)
        filing = sources.by_id.get(rules.FILING_SOURCE)
        if written.text or written.hidden:
            text = written.text
            if text and filing:
                text += " " + rules.filing_sentence(day, filing["n"])
            summary = {"text": text, "hidden": written.hidden}

        return {
            "created_at": now(),
            "facts": facts_text,
            "date": day,
            "pack": "echr",
            "mode": mode,
            "model": None if mode == "graph_only" else self.settings.model_name,
            "graph_snapshot": self.info["graph_snapshot"],
            "latency_ms": round((time.monotonic() - started) * 1000),
            "provisions": provisions,
            "out_of_scope": outside,
            "evidence_table": r.table,
            "summary": summary,
            **verification(provisions, summary),
            "sample": False,
        }


def verification(provisions: list[dict], summary: dict | None) -> dict:
    """Check the finished response: every document shown resolves, every [n] has a source."""
    sources = {s["n"]: s["id"] for p in provisions for s in p["sources"]}
    cases = [
        row["id"]
        for p in provisions
        for side in ("supports", "against")
        for row in p["precedents"][side]
    ]
    documents = set(sources.values()) | set(cases)
    texts = [p[k] for p in provisions for k in ("answer", "review_question")]
    texts.append(summary["text"] if summary else None)
    cited = set().union(*(citations.markers(t) for t in texts)) if texts else set()
    verified = cited <= set(sources) and set(citations.resolve(documents)) == documents
    return {"citations_verified": verified, "citation_count": len(documents)}
