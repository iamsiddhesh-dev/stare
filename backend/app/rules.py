"""Dated law from the graph: what was in force on a date, and what changed since.

The values and their dates are the ``HAS_VALUE`` relations that ``core/graph/timeline.py``
wrote through SelfGraph: a new value supersedes the old one, so each relation carries the day it
started (``event_time``) and, once retired, the day it ended (``invalidated_at``). This module
reads them with one Cypher query. SelfGraph's ``diff`` is not used here: it lists what changed
in the *database* between two recording times, not when the law changed.
"""

from datetime import date, timedelta
from functools import cache

from backend.app import graphdb
from core.graph.timeline import TIMELINE

P14_URL = "https://www.echr.coe.int/documents/d/echr/Library_Collection_P14_ETS194E_ENG"
P15_URL = "https://www.echr.coe.int/documents/d/echr/Protocol_15_ENG"
PROTOCOL_URLS = {"P14": P14_URL, "P15": P15_URL}

# The limit goes by the date of the final domestic decision, so every text here names that date.
# How each value reads in the UI: (value, note when in force, summary when it is the other one)
FILING = {
    "value:six-months": (
        "6",
        "For a final domestic decision taken before 1 February 2022.",
        "For final domestic decisions taken before 1 February 2022.",
    ),
    "value:four-months": (
        "4",
        "For a final domestic decision taken on or after 1 February 2022 (Protocol No. 15).",
        "For final domestic decisions taken on or after 1 February 2022 (Protocol No. 15).",
    ),
}
# The source every answer cites for the filing limit: the article that changed the words.
FILING_SOURCE = "echr:P15-4"
FILING_LABEL = "Protocol No. 15, Article 4 · the filing limit"

# The changes a matter relies on. Dates come from the graph: (rule, the value that started).
CHANGES = [
    (
        "rule:filing-limit",
        "value:four-months",
        "Article 35 § 1",
        "Filing limit cut from 6 to 4 months",
        "For final domestic decisions taken on or after this date. Earlier ones keep six months.",
        "echr:P15-8",
        "Protocol No. 15, Articles 4 and 8",
    ),
    (
        "rule:domestic-tribunal-safeguard",
        "value:dts-deleted",
        "Article 35 § 3(b)",
        "Domestic-tribunal safeguard removed",
        "A case may be rejected for no significant disadvantage even if no domestic court "
        "considered it.",
        "echr:P15-5",
        "Protocol No. 15, Article 5",
    ),
    (
        "rule:relinquishment-objection",
        "value:ro-removed",
        "Article 30",
        "Parties can no longer block a transfer to the Grand Chamber",
        None,
        "echr:P15-3",
        "Protocol No. 15, Article 3",
    ),
    (
        "rule:significant-disadvantage",
        "value:sd-present",
        "Article 35 § 3(b)",
        "“Significant disadvantage” test added",
        "A new ground for declaring an application inadmissible.",
        "echr:P14-12",
        "Protocol No. 14, Article 12",
    ),
]

_INDIA_CHANGES = [
    {
        "date": "2024-07-01",
        "provision": "Bharatiya Nyaya Sanhita",
        "title": "The Indian Penal Code was replaced",
        "text": "Offences committed before this date stay under the Penal Code.",
        "source_label": "Bharatiya Nyaya Sanhita, 2023, section 358",
        "source_url": "https://www.indiacode.nic.in/handle/123456789/20062",
    }
]


def _day_before(iso: str) -> str:
    return (date.fromisoformat(iso) - timedelta(days=1)).isoformat()


@cache
def timeline() -> dict[str, list[dict]]:
    """``{rule id: [{value, valid_from, valid_to}]}``, oldest first, from the graph."""
    rows = graphdb.run(
        "MATCH (a:Entity)-[r:RELATES]->(b:Entity) WHERE a.id IN $ids AND r.etype = 'HAS_VALUE' "
        "RETURN a.sid AS rule, b.sid AS value, r.doc AS doc",
        ids=[graphdb.node_id(rule) for rule in TIMELINE],
    )
    found: dict[str, dict[str, dict]] = {rule: {} for rule in TIMELINE}
    for row in rows:
        props = graphdb.doc(row["doc"])
        until = props.get("invalidated_at")
        found[row["rule"]][row["value"]] = {
            "value": row["value"],
            "valid_from": props["event_time"][:10],
            "valid_to": _day_before(until[:10]) if until else None,
        }
    missing = [rule for rule, values in found.items() if not values]
    if missing:
        raise RuntimeError(f"graph has no timeline for {missing}; run `make graph`")
    return {r: sorted(v.values(), key=lambda x: x["valid_from"]) for r, v in found.items()}


def version_on(rule: str, day: str) -> dict:
    """The value of a rule in force on an ISO date (the first one for earlier dates)."""
    versions = timeline()[rule]
    current = versions[0]
    for version in versions:
        if version["valid_from"] <= day:
            current = version
    return current


def _start(rule: str, value: str) -> str:
    return next(v["valid_from"] for v in timeline()[rule] if v["value"] == value)


def filing_rule() -> dict:
    versions = []
    for v in timeline()["rule:filing-limit"]:
        value, note, summary = FILING[v["value"]]
        first = not versions
        versions.append(
            {
                "value": value,
                "valid_from": None if first else v["valid_from"],
                "valid_to": v["valid_to"],
                "note": note,
                "summary": summary,
            }
        )
    return {
        "id": "filing-limit",
        "label": "Filing limit",
        "provision": "Article 35 § 1",
        "unit": "months",
        "versions": versions,
    }


def in_force(day: str) -> dict:
    """The version of the Convention on a date, with the dated rules that bear on the matter."""
    p14 = _start("rule:significant-disadvantage", "value:sd-present")
    p15 = _start("rule:domestic-tribunal-safeguard", "value:dts-deleted")
    four = _start("rule:filing-limit", "value:four-months")
    if day >= p15:
        version, valid_from, valid_to = "Protocol No. 15", p15, None
    elif day >= p14:
        version, valid_from, valid_to = "Protocol No. 14", p14, _day_before(p15)
    else:
        version, valid_from, valid_to = "Protocol No. 11", "1998-11-01", _day_before(p14)
    changed = date.fromisoformat(four)
    if day < four:
        compare = changed + timedelta(days=28)
    else:
        compare = changed - timedelta(days=4)
    return {
        "version": f"Convention as amended by {version}",
        "valid_from": valid_from,
        "valid_to": valid_to,
        "notes": "The filing limit goes by the date of the final domestic decision, not the "
        "hearing date: six months if that decision was taken before 1 February 2022, four months "
        "if on or after it.",
        "compare_date": compare.isoformat(),
        "rules": [filing_rule()],
    }


def long_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def filing_sentence(n: int) -> str:
    """The summary's closing sentence about the time limit, from the graph, not from a model.

    It names no matter date: the limit depends on when the final domestic decision was taken,
    which the key date of a matter need not be.
    """
    four = long_date(_start("rule:filing-limit", "value:four-months"))
    return (
        "The time limit to apply to the Court runs from the final domestic decision: six months "
        f"if it was taken before {four}, four months if on or after that day [{n}]."
    )


def changes(pack: str) -> list[dict]:
    """Every change in a pack's log, newest first, with the source that made it."""
    if pack == "in-bns":
        return [dict(c) for c in _INDIA_CHANGES]
    out = []
    for rule, value, provision, title, text, source, label in CHANGES:
        out.append(
            {
                "date": _start(rule, value),
                "provision": provision,
                "title": title,
                "text": text,
                "source_label": label,
                "source_url": PROTOCOL_URLS[source.removeprefix("echr:").split("-")[0]],
                "source_id": source,
                "rule": rule,
            }
        )
    return sorted(out, key=lambda c: c["date"], reverse=True)


def law_watch(pack: str, opened: str, key_date: str) -> dict:
    """``since_opened`` and ``earlier`` for one matter.

    A change ``affects`` the matter when it is the filing limit, which every application must
    meet, and it took effect while the matter was open. Which side of the change the matter is
    on depends on its final domestic decision, so the text says what the key date implies.
    """
    since, earlier = [], []
    for change in changes(pack):
        item = {k: v for k, v in change.items() if k not in ("source_id", "rule")}
        newer = change["date"] > opened
        item["affects"] = bool(newer and change.get("rule") == "rule:filing-limit")
        if item["affects"]:
            start, key = long_date(change["date"]), long_date(key_date)
            if key_date < change["date"]:
                implied = (
                    f"six months still applies if its final domestic decision was taken before "
                    f"{start}, four months if on or after."
                )
            else:
                implied = "if that is the date of the final domestic decision, four months applies."
            item["text"] = f"{item['text']} This matter's key date is {key}: {implied}"
        (since if newer else earlier).append(item)
    return {"since_opened": since, "earlier": earlier}


def changes_since(pack: str, opened: str) -> int:
    return sum(c["date"] > opened for c in changes(pack))
