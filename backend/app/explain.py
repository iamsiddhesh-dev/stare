"""The second model call: a short cited answer per provision, and the matter summary.

The first call is the benchmarked prediction, unchanged. This one only explains it, and may
point at the numbered evidence and nothing else; ``citations.clean`` then checks every sentence.
"""

import json
import re

SYSTEM = """You explain a legal analysis under the European Convention on Human Rights to an \
advocate. The articles were already chosen; you explain them from the facts and the numbered \
sources. Write plainly, in the third person, about these facts only.

Rules:
- Put [n] right after a claim only when that source's own text supports it, using only the numbers
  listed under SOURCES. The matter's own facts need no number.
- Never name a case, an application number, a case id or a law report. Refer to a past case only
  by its [n].
- Mention only the Convention articles listed under FINDINGS.
- Do not state time limits or dates of the law: they are added separately.
- For a finding marked "needs review", say what leaves it open, and give "review_question": the
  one fact that would settle it. For any other finding "review_question" is null.
- "outside": at most 2 rights outside the FINDINGS that the facts clearly point to and counsel
  should check by hand, only from Articles 4, 7, 12, 13, 15, 16, 17, 18, or "P1-2", "P1-3".
  Usually an empty list.

Answer with one JSON object and nothing else:
{"provisions": {"<article id>": {"answer": "2 or 3 sentences with [n]", "review_question": null}},
 "summary": "one paragraph of 3 to 5 sentences with [n]",
 "outside": [{"article": "18", "note": "one sentence"}]}"""

# The rights the pack does not rank, with their official headings.
OUTSIDE = {
    "4": "Prohibition of slavery and forced labour",
    "7": "No punishment without law",
    "12": "Right to marry",
    "13": "Right to an effective remedy",
    "15": "Derogation in time of emergency",
    "16": "Restrictions on political activity of aliens",
    "17": "Prohibition of abuse of rights",
    "18": "Limitation on use of restrictions on rights",
    "P1-2": "Right to education",
    "P1-3": "Right to free elections",
}


def build_messages(facts: list[str], findings: list[dict], sources: list[dict]) -> list[dict]:
    lines = ["FACTS:", *facts, "", "FINDINGS:"]
    for f in findings:
        state = "likely applies" if f["status"] == "likely" else "needs review"
        cited = "".join(f"[{n}]" for n in f["cites"])
        lines.append(f"- Article {f['id']} ({f['title']}): {state}. {f['why']} Sources: {cited}")
    lines += ["", "SOURCES:"]
    lines += [f"[{s['n']}] {s['label']}: {s['text']}" for s in sources]
    lines += ["", "Return the JSON object now."]
    return [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": "\n".join(lines)},
    ]


def _text(value: object) -> str | None:
    return value.strip() if isinstance(value, str) and value.strip() else None


def parse(reply: str) -> dict | None:
    """``{"provisions": {id: {answer, review_question}}, "summary", "outside"}``, or None."""
    try:
        match = re.search(r"\{.*\}", reply, re.DOTALL)
        data = json.loads(match.group(0) if match else reply)
        provisions = data["provisions"]
        items = provisions.items()
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    out = {}
    for key, value in items:
        if isinstance(value, dict):
            out[str(key).replace("Article", "").strip()] = {
                "answer": _text(value.get("answer")),
                "review_question": _text(value.get("review_question")),
            }
    outside = []
    for item in data.get("outside") or []:
        if isinstance(item, dict):
            article = str(item.get("article", "")).replace("Article", "").strip()
            if article in OUTSIDE and _text(item.get("note")):
                outside.append({"article": article, "note": _text(item["note"])})
    return {"provisions": out, "summary": _text(data.get("summary")), "outside": outside[:2]}
