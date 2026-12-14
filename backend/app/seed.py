"""The demo matters. Every name is invented; the facts are short and illustrative.

The first matter carries a real saved analysis of the sample facts (backend/app/data/
sample_run.json, written by scripts/seed_demo.py), so its path, sources and audit trail are
what the engine produced, not hand-written text.
"""

import json

from backend.app import ROOT, rules
from backend.app.store import Store

SAMPLE_RUN = ROOT / "backend" / "app" / "data" / "sample_run.json"
SAMPLE_DATE = "2021-03-03"
SAMPLE_FACTS = (
    "The applicant, a journalist, was arrested on 3 March 2021 after publishing articles "
    "criticising the regional government. He was held in pre-trial detention for 14 months "
    "without a review of the lawfulness of his detention. His requests for release were "
    "rejected without reasons. During detention he was denied access to a lawyer for the first "
    "48 hours."
)
NOTE = (
    "Client confirms charges were brought on 5 March 2021. Final domestic decision: Supreme "
    "Court, 28 January 2022. That is before 1 February 2022, so the six-month filing limit "
    "applies."
)

# id, title, relevant date, opened, assignee, status, next hearing, pack, facts
OTHERS = [
    (
        "okafor",
        "Okafor v. [Respondent State]",
        "2020-09-17",
        "2021-11-04",
        "R. Mehta",
        "Filed",
        "2027-01-22",
        "echr",
        "The applicant was detained pending deportation for eleven months and says the "
        "conditions of detention were inhuman.",
    ),
    (
        "kaya",
        "Kaya v. [Respondent State]",
        "2019-11-25",
        "2021-03-02",
        "R. Mehta",
        "Filed",
        "2027-02-09",
        "echr",
        "The applicant’s home and office were searched and his files seized without a judge’s "
        "order.",
    ),
    (
        "marchetti",
        "Marchetti v. [Respondent State]",
        "2022-06-09",
        "2022-08-30",
        "L. Dubois",
        "Awaiting judgment",
        None,
        "echr",
        "Civil proceedings over the applicant’s property have been pending for twelve years.",
    ),
    (
        "press-union",
        "Press union data retention",
        "2023-02-01",
        "2023-03-14",
        "A. Novak",
        "Drafting application",
        None,
        "echr",
        "A journalists’ union challenges a law requiring providers to keep communications data "
        "for two years.",
    ),
    (
        "rao",
        "Rao custody matter",
        "2024-08-05",
        "2024-08-19",
        "L. Dubois",
        "Intake",
        "2026-12-16",
        "in-bns",
        "A dispute over interim custody, opened under the preview pack.",
    ),
    (
        "petrova",
        "Petrova v. [Respondent State]",
        "2023-04-12",
        "2023-07-07",
        "A. Novak",
        "Intake",
        None,
        "echr",
        "The applicant was refused registration of a religious association.",
    ),
    (
        "hosseini",
        "Hosseini v. [Respondent State]",
        "2022-01-30",
        "2022-10-11",
        "R. Mehta",
        "Awaiting judgment",
        None,
        "echr",
        "The applicant was held incommunicado for five days after a demonstration.",
    ),
]


def seed(store: Store) -> None:
    """Fill an empty database. Newest matters are listed first, so the sample is added last."""
    rules.timeline()  # fail before writing anything if the graph cannot be read
    for (
        matter_id,
        title,
        relevant,
        opened,
        assignee,
        status,
        hearing,
        pack,
        facts,
    ) in reversed(OTHERS):
        store.create_matter(
            matter_id=matter_id,
            title=title,
            facts=facts,
            relevant_date=relevant,
            pack=pack,
            opened=opened,
            assignee=assignee,
            status=status,
            next_hearing=hearing,
        )
    run_id = None
    if SAMPLE_RUN.exists():
        response = json.loads(SAMPLE_RUN.read_text(encoding="utf-8"))
        store.save_run(response)
        run_id = response["run_id"]
    store.create_matter(
        matter_id="ilyin",
        title="Ilyin v. [Respondent State]",
        facts=SAMPLE_FACTS,
        relevant_date=SAMPLE_DATE,
        pack="echr",
        run_id=run_id,
        opened="2022-01-12",
        status="Drafting application",
    )
    store.add_note("ilyin", "A. Novak", NOTE)
