"""The citation guarantee: nothing is shown that does not resolve in the graph.

Three layers, all without a model:

1. **The model never writes a source.** Labels, quotes and links are built by the server from
   the graph and the official texts. The model may only point at them with ``[n]``.
2. **Every source resolves.** ``resolve`` looks each id up in HydraDB: a past case as its
   ``Entity`` node, a Convention or Protocol article as its SelfGraph ``Source`` node plus an
   ``Evidence`` record. A source that does not resolve is never shown.
3. **Every sentence the model wrote is checked** (``clean``). An ``[n]`` with no source loses
   the marker (SelfGraph's ``check_citations`` finds them). A sentence that names a case, an
   application number, a law report, or an article or protocol that the graph does not hold is
   removed whole, because what it claims rests on that reference.

What was removed is reported, so the UI can say so instead of hiding it silently.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from selfgraph.citations import check_citations

from backend.app import graphdb
from core.graph.schema import NAMESPACE

_MARKER = re.compile(r"\[\s*\d+(?:\s*,\s*\d+)*\s*\]")
# A full stop ends a sentence, except after the abbreviations legal writing is full of.
_END = re.compile(
    r"(?<!\bv)(?<!\bvs)(?<!\bNo)(?<!\bArt)(?<!\bMr)(?<!\bMs)(?<!\bDr)(?<!\be\.g)(?<!\bi\.e)"
    r"[.!?]+[\"”’)]*(?:\s*\[\s*\d+(?:\s*,\s*\d+)*\s*\])*(?=\s+[\"“‘(]?[A-Z]|\s*$)"
)

_CASE_ID = re.compile(r"(?:LexGLUE\s*#?\s*|\bcase\s*[:#]\s*|\b[Cc]ase\s+[Nn]o\.\s*|#)(\d+)")
_APPLICATION_NO = re.compile(r"\b\d{3,6}/\d{2}\b")
_CASE_NAME = re.compile(
    r"\b[A-Z][\w'’\-]*(?:\s+[A-Z][\w'’\-]*)*\s+(?:v|vs)\.?\s+(?:the\s+)?[A-Z][\w'’\-]*"
)
_REPORT = re.compile(
    r"\bAIR\s+\d{4}\b|\b\d+\s+SCC\s+\d+\b|\[\d{4}\]\s*[A-Z]{2,}|\b\d+\s+U\.S\.\s+\d+\b"
    r"|\bECHR\s+\d{4}\b"
)
_SECTIONS = re.compile(
    r"§+\s*\d+(?:\s*\([a-z]+\))*(?:\s*(?:,|and|to|–|-)\s*\d+(?:\s*\([a-z]+\))*)*"
)
_ARTICLES = re.compile(
    r"\b(?:Articles?|Arts?\.)\s+((?:P1-)?\d+[A-Z]?(?:\s*(?:,|and|or|&)\s*(?:P1-)?\d+[A-Z]?"
    r"(?!\d|\s*(?:months?|days?|weeks?|years?|hours?)\b))*)"
)
_PROTOCOL = re.compile(r"\bProtocols?\s+(?:Nos?\.?\s*)?(\d+)")


@dataclass
class Allowed:
    """What an answer may refer to."""

    records: list[dict]  # the numbered evidence: {n, kind, id, text}
    cases: set[int]  # training cases shown as evidence
    articles: set[str]  # article numbers the graph holds a source for
    protocols: set[str]
    facts: str  # the user's own words may name anything


@dataclass
class Cleaned:
    text: str | None
    hidden: list[dict] = field(default_factory=list)


def sentences(text: str) -> list[str]:
    out, start = [], 0
    text = " ".join(text.split())
    for end in _END.finditer(text):
        out.append(text[start : end.end()].strip())
        start = end.end()
    out.append(text[start:].strip())
    return [s for s in out if s]


def _unresolved(sentence: str, allowed: Allowed) -> list[dict]:
    """References in one sentence that nothing in the graph or the facts backs."""
    plain = _MARKER.sub(" ", sentence)
    facts = allowed.facts
    bad: list[dict] = []

    def flag(ref: str, reason: str) -> None:
        bad.append({"ref": ref.strip(), "reason": reason})

    for match in _REPORT.finditer(sentence):
        if match.group(0) not in facts:
            flag(match.group(0), "a law report citation, which the graph does not hold")
    for match in _CASE_ID.finditer(plain):
        if int(match.group(1)) not in allowed.cases:
            flag(match.group(0), "a past case that is not among the sources")
    for pattern, reason in (
        (_APPLICATION_NO, "an application number the graph does not hold"),
        (_CASE_NAME, "a case name; the graph's past cases have none"),
    ):
        for match in pattern.finditer(plain):
            if match.group(0) not in facts:
                flag(match.group(0), reason)
    text = _SECTIONS.sub(" ", plain)
    for match in _ARTICLES.finditer(text):
        for number in re.findall(r"(?:P1-)?\d+[A-Z]?", match.group(1)):
            if number not in allowed.articles and not re.search(
                rf"\b(?:Article|Art\.)s?\s+{number}\b", facts
            ):
                flag(f"Article {number}", "an article the graph has no text for")
    for match in _PROTOCOL.finditer(text):
        if match.group(1) not in allowed.protocols and match.group(0) not in facts:
            flag(match.group(0), "a protocol the graph has no text for")
    return bad


def clean(text: str | None, allowed: Allowed) -> Cleaned:
    """The model's text with only resolved citations, and what had to be taken out."""
    if not text or not text.strip():
        return Cleaned(None)
    numbers = {r["n"] for r in allowed.records}
    kept: list[str] = []
    hidden: list[dict] = []
    for sentence in sentences(text):
        bad = _unresolved(sentence, allowed)
        if bad:
            hidden += bad
            continue
        unknown = set(check_citations(sentence, allowed.records).unknown)
        if unknown:
            hidden += [
                {"ref": f"[{n}]", "reason": "no source has this number"} for n in sorted(unknown)
            ]

            def keep(match: re.Match) -> str:
                left = [n for n in re.findall(r"\d+", match.group(0)) if int(n) in numbers]
                return "".join(f"[{n}]" for n in left)

            sentence = _MARKER.sub(keep, sentence)
            sentence = re.sub(r"\s+([.,;:])", r"\1", " ".join(sentence.split()))
        kept.append(sentence)
    return Cleaned(" ".join(kept) or None, hidden)


def markers(text: str | None) -> set[int]:
    return {int(n) for m in _MARKER.findall(text or "") for n in re.findall(r"\d+", m)}


_resolved: dict[str, dict] = {}


def resolve(ids: Iterable[str]) -> dict[str, dict]:
    """``{id: {node, evidence}}`` for the ids that exist in the graph; the others are absent.

    ``case:<n>`` is an Entity node and is its own evidence id. ``echr:<article>`` is a SelfGraph
    Source node with at least one Evidence record.
    """
    ids = list(dict.fromkeys(ids))
    wanted = [i for i in ids if i not in _resolved]
    cases = {graphdb.node_id(i): i for i in wanted if i.startswith("case:")}
    sources = {graphdb.node_id(f"source:{i}"): i for i in wanted if i.startswith("echr:")}
    if cases:
        rows = graphdb.run("MATCH (n:Entity) WHERE n.id IN $ids RETURN n.sid AS sid", ids=[*cases])
        for row in rows:
            _resolved[row["sid"]] = {"node": row["sid"], "evidence": row["sid"]}
    if sources:
        rows = graphdb.run(
            "MATCH (n:Source) WHERE n.id IN $ids RETURN n.sid AS sid", ids=[*sources]
        )
        for row in rows:
            source_id = row["sid"].removeprefix("source:")
            evidence = graphdb.run(
                "MATCH (e:Evidence) WHERE e.ns = $ns AND e.source_id = $s "
                "RETURN e.sid AS sid LIMIT 1",
                ns=NAMESPACE,
                s=source_id,
            )
            if evidence:
                _resolved[source_id] = {"node": row["sid"], "evidence": evidence[0]["sid"]}
    return {i: _resolved[i] for i in ids if i in _resolved}
