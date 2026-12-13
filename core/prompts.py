"""The one prompt skeleton every system uses. Only the optional context block differs.

One call predicts both LexGLUE tasks for a case: the articles the applicant alleged were
violated (task B) and the articles the Court found violated (task A). That halves the calls on
the free tier and is applied to every system the same way (see docs/adr/0005).
"""

import json
import re
from collections.abc import Sequence
from typing import Any

from bench.metrics import LABELS

# Official short titles from the Convention (data/convention/articles.json; checked in tests).
TITLES = {
    "2": "Right to life",
    "3": "Prohibition of torture",
    "5": "Right to liberty and security",
    "6": "Right to a fair trial",
    "8": "Right to respect for private and family life",
    "9": "Freedom of thought, conscience and religion",
    "10": "Freedom of expression",
    "11": "Freedom of assembly and association",
    "14": "Prohibition of discrimination",
    "P1-1": "Protection of property (Article 1 of Protocol No. 1)",
}

# One line of scope per article, paraphrasing the Convention text. Shared by every system.
SCOPE = {
    "2": "deaths, killings or life-threatening force by or under the control of the state, "
    "disappearances, and failure to investigate a death",
    "3": "torture, inhuman or degrading treatment: ill-treatment by police or guards, "
    "conditions of detention, lack of medical care in detention, deportation to risk of "
    "ill-treatment, failure to investigate ill-treatment",
    "5": "arrest and detention: lawfulness, grounds, length of pre-trial detention, being "
    "brought promptly before a judge, review of detention, compensation",
    "6": "court proceedings: fairness, access to court, length of proceedings, independence "
    "and impartiality, defence rights, non-enforcement of final judgments",
    "8": "private and family life, home and correspondence: custody and contact with "
    "children, surveillance, searches, data, expulsion separating a family, environment",
    "9": "religion or belief: worship, religious dress, conscientious objection, "
    "recognition of religious communities",
    "10": "expression: journalists, publications, defamation convictions, speech or "
    "broadcasting restrictions, access to information",
    "11": "peaceful assembly and association: demonstrations, dispersal of protests, "
    "trade unions, dissolution or refusal to register associations or parties",
    "14": "discrimination in the enjoyment of another Convention right (never alleged "
    "alone; always together with another article)",
    "P1-1": "possessions: expropriation, deprivation or control of property, "
    "non-enforcement of money judgments, pensions and social benefits, taxation",
}

PROMPT_VERSION = "v1"

SYSTEM = """You are an expert on the European Convention on Human Rights.
You read the facts of a case decided by the European Court of Human Rights and predict:
- "alleged": the articles the applicant complained were violated, and
- "violated": the articles the Court found violated (always a subset of "alleged";
  it can be empty when the Court found no violation).

Only these articles count. Use their ids exactly as written:
{articles}

Most cases involve one or two articles. Include an article only when the facts point to a
complaint under it. Answer with one JSON object and nothing else:
{{"alleged": ["..."], "violated": ["..."], "rationale": {{"<article id>": "<one short sentence>"}}}}
Give a rationale only for the articles in "alleged"."""


def article_list() -> str:
    return "\n".join(f'- "{a}": {TITLES[a]}. Covers {SCOPE[a]}.' for a in LABELS)


def truncate_facts(facts: Sequence[str], max_chars: int) -> list[str]:
    """Keep whole paragraphs from the start until the budget is spent.

    A paragraph that would cross the budget is cut at the budget, so every system sees exactly
    the same text for a case. Budget in characters (no tokenizer needed; ~4 chars per token).
    """
    kept: list[str] = []
    used = 0
    for paragraph in facts:
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        room = max_chars - used
        if room <= 0:
            break
        if len(paragraph) > room:
            kept.append(paragraph[:room].rstrip() + " [...]")
            break
        kept.append(paragraph)
        used += len(paragraph) + 1
    return kept


def build_messages(facts: Sequence[str], context: str | None = None) -> list[dict[str, str]]:
    user = "FACTS OF THE CASE:\n" + "\n".join(facts)
    if context:
        user = context.strip() + "\n\n" + user
    user += "\n\nReturn the JSON object now."
    return [
        {"role": "system", "content": SYSTEM.format(articles=article_list())},
        {"role": "user", "content": user},
    ]


def _normalise(value: Any) -> str | None:
    """Map answers like "Article 6", "art. 3", "P1-1", "Article 1 of Protocol No. 1" to ids."""
    text = str(value).strip()
    if re.search(r"protocol", text, re.IGNORECASE) or re.fullmatch(r"P\s*1\s*-\s*1", text, re.I):
        return "P1-1" if re.search(r"\b1\b", text) else None
    match = re.search(r"\d+", text)
    if match and match.group(0) in LABELS:
        return match.group(0)
    return None


def _clean(values: Any) -> list[str]:
    if not isinstance(values, list):
        return []
    out = {_normalise(v) for v in values}
    return [label for label in LABELS if label in out]  # stable order, no duplicates


def parse_answer(text: str) -> dict[str, Any]:
    """Parse the model's JSON. A broken answer becomes empty predictions, flagged `ok=False`."""
    try:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        data = json.loads(match.group(0) if match else text)
        if not isinstance(data, dict):
            raise ValueError("not an object")
    except (ValueError, AttributeError):
        # The free-text rationale sometimes breaks the JSON (a bad escape, a key with no value)
        # while the two label arrays are fine: recover them, flag the answer as repaired.
        arrays = {}
        for name in ("alleged", "violated"):
            found = re.search(rf'"{name}"\s*:\s*(\[[^\]]*\])', text)
            try:
                arrays[name] = json.loads(found.group(1)) if found else None
            except ValueError:
                arrays[name] = None
        if arrays["alleged"] is None:
            return {"alleged": [], "violated": [], "rationale": {}, "ok": False}
        alleged = _clean(arrays["alleged"])
        violated = _clean(arrays["violated"] or [])
        return {"alleged": alleged, "violated": violated, "rationale": {}, "ok": "repaired"}
    alleged = _clean(data.get("alleged"))
    violated = _clean(data.get("violated"))
    rationale = data.get("rationale") if isinstance(data.get("rationale"), dict) else {}
    return {"alleged": alleged, "violated": violated, "rationale": rationale, "ok": True}
