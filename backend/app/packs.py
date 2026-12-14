"""The India preview pack: which criminal code applies, by the date of the offence.

The sourced table is ``core.packs.india`` (550 mappings from the BPR&D comparison table and the
NCRB section table, built by scripts/build_india_pack.py). The page shows a handful of its
offences. On a checkout without that package, a few rows are served with ``sample: true`` and
the page says so. Nothing in this pack is analysed or benchmarked.
"""

import importlib

EFFECTIVE = "2024-07-01"
SOURCE_LABEL = "BPR&D comparison table of the BNS and the IPC"
SOURCE_URL = (
    "https://www.keralaprisons.gov.in/userfiles/act-and-rules/comparison_summary_BNS_to_IPC.pdf"
)
# The offences the page shows: IPC section -> the name a reader knows it by.
FEATURED = {
    "302": "Murder, punishment",
    "420": "Cheating",
    "379": "Theft, punishment",
    "498A": "Cruelty by husband or relatives",
    "304B": "Dowry death",
    "124A": "Sedition",
}

# (BNS sections, change, what changed) by IPC section, shown only without the sourced table.
SAMPLE = {
    "302": (["103(1)"], "renumbered",
            "Renumbered. A separate new sub-section, 103(2), covers murder by a group."),
    "420": (["318(4)"], "renumbered", "Same offence and punishment under a new number."),
    "379": (["303(2)"], "changed", "The punishment provision changed. Compare both texts."),
    "498A": (["85", "86"], "changed",
             "Split in two: the definition of cruelty moves to section 86."),
    "304B": (["80"], "renumbered", "Same offence and punishment under a new number."),
    "124A": ([], "deleted",
             "Sedition is deleted. Section 152 is a new offence, not its renumbering."),
}  # fmt: skip


def _sourced():
    try:
        return importlib.import_module("core.packs.india.pack")
    except ModuleNotFoundError:
        return None


def _row(section: str, mappings: list[dict]) -> dict:
    """One offence, from every mapping the table has for its IPC section."""
    bns = [m["bns"] for m in mappings if m.get("bns")]
    kinds = {m["change_type"] for m in mappings}
    if not bns:
        change = "deleted"
    else:
        change = "changed" if kinds - {"renumbered"} else "renumbered"
    sentences = dict.fromkeys(
        part.rstrip(".") + "." for m in mappings for part in m["change_summary"].split(". ") if part
    )
    return {
        "offence": FEATURED[section],
        "ipc": [section],
        "bns": list(dict.fromkeys(bns)),
        "change": change,
        "summary": " ".join(sentences),
    }


def india_pack() -> dict:
    sourced = _sourced()
    rows = []
    if sourced:
        for section in FEATURED:
            mappings = sourced.find("IPC", section)
            if mappings:
                rows.append(_row(section, mappings))
    sample = not rows
    if sample:
        rows = [
            {"offence": FEATURED[s], "ipc": [s], "bns": bns, "change": change, "summary": text}
            for s, (bns, change, text) in SAMPLE.items()
        ]
    return {
        "effective_from": EFFECTIVE,
        "sample": sample,
        "source_label": SOURCE_LABEL,
        "source_url": SOURCE_URL,
        "rows": rows,
    }
