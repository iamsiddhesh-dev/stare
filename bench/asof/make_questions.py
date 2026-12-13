"""Generate the as-of question set mechanically from the official Protocol texts.

OUR OWN SUPPLEMENTARY CHECK, NOT AN OFFICIAL BENCHMARK. Every rule below is a short quote from
an official Council of Europe text (URLs in SOURCES); every question is a template filled with a
date, and its gold answer comes from the rule's dates by code, never by hand. The file is
generated once and committed before either system runs on it (bench/asof/questions.json).

    uv run python bench/asof/make_questions.py
"""

import hashlib
import json
from datetime import date
from pathlib import Path

OUT = Path(__file__).with_name("questions.json")

SOURCES = {
    "convention": "https://www.echr.coe.int/documents/d/echr/convention_ENG",
    "p14": "https://www.echr.coe.int/documents/d/echr/Library_Collection_P14_ETS194E_ENG",
    "p15": "https://www.echr.coe.int/documents/d/echr/Protocol_15_ENG",
}

P14_IN_FORCE = date(2010, 6, 1)  # convention PDF note: "Protocol No. 14 ... 1 June 2010"
P15_IN_FORCE = date(2021, 8, 1)  # convention PDF note: "Protocol No. 15 ... 1 August 2021"
P15_ART4_IN_FORCE = date(2022, 2, 1)  # P15 Art. 8 § 3: six months after entry into force

RULES = [
    {
        "id": "filing-limit",
        "question": "The final domestic decision in the applicant's case was taken on {d}. Under "
        "Article 35 § 1 of the Convention, within what period from that decision must the "
        "application be lodged with the Court?",
        "options": ["four months", "six months"],
        "gold": lambda d: "four months" if d >= P15_ART4_IN_FORCE else "six months",
        "dates": [
            "2019-06-15",
            "2021-01-10",
            "2021-07-31",
            "2021-08-01",
            "2021-11-30",
            "2022-01-31",
            "2022-02-01",
            "2022-09-01",
            "2024-03-15",
        ],
        "evidence": [
            (
                "p15",
                "Article 4",
                'the words "within a period of six months" shall be replaced by '
                'the words "within a period of four months"',
            ),
            (
                "p15",
                "Article 8 § 3",
                "Article 4 of this Protocol shall enter into force following the "
                "expiration of a period of six months after the date of entry into force of "
                "this Protocol. Article 4 of this Protocol shall not apply to applications in "
                "respect of "
                "which the final decision ... was taken prior to the date of entry into force of "
                "Article 4",
            ),
            (
                "convention",
                "introductory note",
                "Protocol No. 15 (CETS No. 213) as from its entry into force on 1 August 2021",
            ),
        ],
    },
    {
        "id": "significant-disadvantage",
        "question": "An application is examined for admissibility on {d}. Does Article 35 § 3 "
        "of the Convention, as in force on that date, allow the Court to declare it inadmissible "
        "because the applicant has not suffered a significant disadvantage?",
        "options": ["yes", "no"],
        "gold": lambda d: "yes" if d >= P14_IN_FORCE else "no",
        "dates": [
            "2005-03-01",
            "2009-12-31",
            "2010-05-31",
            "2010-06-01",
            "2012-04-10",
            "2019-01-01",
        ],
        "evidence": [
            ("p14", "Article 12", "the applicant has not suffered a significant disadvantage"),
            (
                "p14",
                "Article 20 § 2",
                "The new admissibility criterion inserted by Article 12 of "
                "this Protocol in Article 35, paragraph 3.b",
            ),
            (
                "convention",
                "introductory note",
                "Protocol No. 14 (CETS No. 194) as from its entry into force on 1 June 2010",
            ),
        ],
    },
    {
        "id": "domestic-tribunal-safeguard",
        "question": "On {d}, the Court considers declaring an application inadmissible because the "
        "applicant has not suffered a significant disadvantage, although the case was never duly "
        "considered by a domestic tribunal. Under the Convention as in force on that date, which "
        "is true?",
        "options": [
            "the Convention bars rejecting it on that ground",
            "the Convention does not bar rejecting it on that ground",
            "the significant-disadvantage criterion did not exist yet",
        ],
        "gold": lambda d: (
            "the significant-disadvantage criterion did not exist yet"
            if d < P14_IN_FORCE
            else "the Convention bars rejecting it on that ground"
            if d < P15_IN_FORCE
            else "the Convention does not bar rejecting it on that ground"
        ),
        "dates": [
            "2008-06-01",
            "2010-06-01",
            "2015-05-05",
            "2021-07-31",
            "2021-08-01",
            "2023-02-02",
        ],
        "evidence": [
            (
                "p14",
                "Article 12",
                "provided that no case may be rejected on this ground which has "
                "not been duly considered by a domestic tribunal",
            ),
            (
                "p15",
                "Article 5",
                'the words "and provided that no case may be rejected on this ground '
                'which has not been duly considered by a domestic tribunal" shall be '
                "deleted",
            ),
            (
                "p15",
                "Article 8 § 4",
                "All other provisions of this Protocol shall apply from its "
                "date of entry into force",
            ),
        ],
    },
    {
        "id": "relinquishment-objection",
        "question": "On {d}, a Chamber of the Court proposes to relinquish jurisdiction in a "
        "pending case in favour of the Grand Chamber, and no party has objected before that day. "
        "Can one of the parties to the case prevent the relinquishment by objecting?",
        "options": ["yes", "no"],
        "gold": lambda d: "yes" if d < P15_IN_FORCE else "no",
        "dates": [
            "2003-10-10",
            "2015-01-20",
            "2021-07-31",
            "2021-08-01",
            "2022-06-06",
            "2025-01-15",
        ],
        "evidence": [
            (
                "p15",
                "Article 3",
                'In Article 30 of the Convention, the words "unless one of the '
                'parties to the case objects" shall be deleted',
            ),
            (
                "p15",
                "Article 8 § 2",
                "shall not apply to any pending case in which one of the "
                "parties has objected, prior to the date of entry into force of this Protocol",
            ),
        ],
    },
    {
        "id": "judge-age-rule",
        "question": "A High Contracting Party submits its list of three candidates for judge of "
        "the Court to the Parliamentary Assembly on {d}. Which age rule applies to the judge "
        "elected from that list?",
        "options": [
            "the term of office expires when the judge reaches the age of 70",
            "candidates must be less than 65 years of age when the list is requested",
        ],
        "gold": lambda d: (
            "candidates must be less than 65 years of age when the list is requested"
            if d > P15_IN_FORCE
            else "the term of office expires when the judge reaches the age of 70"
        ),
        "dates": [
            "2012-03-01",
            "2018-09-01",
            "2021-07-30",
            "2021-08-02",
            "2023-05-01",
            "2025-10-01",
        ],
        "evidence": [
            (
                "p14",
                "Article 2",
                "The terms of office of judges shall expire when they reach the age of 70",
            ),
            (
                "p15",
                "Article 2",
                "Candidates shall be less than 65 years of age at the date by "
                "which the list of three candidates has been requested by the Parliamentary "
                "Assembly ... Paragraph 2 of Article 23 of the Convention shall be deleted",
            ),
            (
                "p15",
                "Article 8 § 1",
                "shall apply only to candidates on lists submitted to the "
                "Parliamentary Assembly ... after the entry into force of this Protocol",
            ),
        ],
    },
]


def build() -> dict:
    questions = []
    for rule in RULES:
        for d in rule["dates"]:
            day = date.fromisoformat(d)
            questions.append(
                {
                    "id": f"{rule['id']}@{d}",
                    "rule": rule["id"],
                    "date": d,
                    "question": rule["question"].format(d=f"{day.day} {day:%B %Y}"),
                    "options": rule["options"],
                    "gold": rule["gold"](day),
                }
            )
    data = {
        "name": "Stare as-of check (our own supplementary check, not an official benchmark)",
        "method": "Questions are templates filled with dates; gold answers are computed by code "
        "from the entry-into-force dates and transitional provisions quoted below. Generated by "
        "bench/asof/make_questions.py and committed before any system ran on it.",
        "sources": SOURCES,
        "rules": [
            {
                "id": r["id"],
                "options": r["options"],
                "evidence": [
                    {"source": SOURCES[s], "where": w, "quote": q} for s, w, q in r["evidence"]
                ],
            }
            for r in RULES
        ],
        "questions": questions,
    }
    body = json.dumps(data["questions"], sort_keys=True).encode()
    data["sha256_questions"] = hashlib.sha256(body).hexdigest()
    return data


if __name__ == "__main__":
    data = build()
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    golds = {}
    for q in data["questions"]:
        golds[q["gold"]] = golds.get(q["gold"], 0) + 1
    print(f"{len(data['questions'])} questions -> {OUT}; gold distribution: {golds}")
