"""Look up a section by the date of the offence. Plain Python over mapping.json.

    from core.packs.india import pack
    pack.lookup("IPC", "420", "2024-06-30")   # -> the IPC applies; BNS 318(4) is its successor

Offences committed before 1 July 2024 stay under the IPC (BNS section 358); from that day the
BNS applies. A section number means nothing without its code (IPC 302 is murder, BNS 302 is
not), so callers must say which code they are quoting.
"""

import json
import re
from datetime import date
from functools import cache
from pathlib import Path

from core.packs.india.classify import ref_order, section_of

PATH = Path(__file__).with_name("mapping.json")
BNS_IN_FORCE = date(2024, 7, 1)
CODES = ("IPC", "BNS")
NOTICE = "A preview of statutes only: no case law, and not legal advice."


@cache
def load() -> dict:
    """The whole pack, as committed in mapping.json. Treat it as read-only."""
    return json.loads(PATH.read_text(encoding="utf-8"))


def applicable_code(offence_date: date | str) -> str:
    """'IPC' or 'BNS', by the date the offence was committed."""
    if isinstance(offence_date, str):
        offence_date = date.fromisoformat(offence_date)
    return "BNS" if offence_date >= BNS_IN_FORCE else "IPC"


def normalize_section(text: str) -> str:
    """'s. 376da ' -> '376DA'; '125 (a)' -> '125(a)'; '171-I' -> '171I'."""
    text = re.sub(r"^\s*(?:ipc|bns)?\s*(?:sections?|sec\.?|ss?\.)?\s*", "", text, flags=re.I)
    text = re.sub(r"(?<=\d)\s*-\s*(?=[A-Za-z])", "", re.sub(r"\s+", "", text))
    match = re.fullmatch(r"(\d{1,3})([A-Za-z]{0,2})((?:\([0-9A-Za-z]{1,3}\))*)", text)
    if not match:
        raise ValueError(f"not a section number: {text!r}")
    number, suffix, parts = match.groups()
    return number + suffix.upper() + parts.lower()


def bns_refs(label: str) -> list[str]:
    """The provisions one BNS label covers: '351(2)/(3)' -> ['351(2)', '351(3)']."""
    head = section_of(label)
    return [part if part.startswith(head) else head + part for part in label.split("/")]


def _covers(ref: str, asked: str) -> bool:
    """Does a provision in the pack answer a question about ``asked``?

    A whole section answers for its sub-sections, and a sub-section for its whole section,
    so '376' finds 376(3), and '2(5)' does not find 2(8).
    """
    return ref == asked or ref.startswith(f"{asked}(") or asked.startswith(f"{ref}(")


def find(code: str, section: str) -> list[dict]:
    """Every mapping that involves this section of this code, in the pack's order."""
    code = code.upper()
    if code not in CODES:
        raise ValueError(f"code must be one of {CODES}, not {code!r}")
    asked = normalize_section(section)
    mappings = load()["mappings"]
    if code == "BNS":
        return [
            m for m in mappings if m["bns"] and any(_covers(r, asked) for r in bns_refs(m["bns"]))
        ]
    exact = [m for m in mappings if asked in m["ipc"]]
    # a sub-section the pack names on its own (376(3)) answers alone
    return (
        exact
        if "(" in asked and exact
        else [m for m in mappings if any(_covers(ref, asked) for ref in m["ipc"])]
    )


def lookup(code: str, section: str, offence_date: date | str) -> dict:
    """Which code applies on that date, and what the asked section maps to.

    ``sections`` are the section numbers to cite in the code that applies; it is empty when the
    pack has no counterpart there, and ``notes`` says why.
    """
    code = code.upper()
    mappings = find(code, section)
    asked = normalize_section(section)
    applies = applicable_code(offence_date)
    if applies == code:
        sections = [asked] if mappings else []
    elif applies == "BNS":
        sections = [ref for m in mappings if m["bns"] for ref in bns_refs(m["bns"])]
    else:
        sections = [ref for m in mappings for ref in m["ipc"]]
    sections = sorted(set(sections), key=ref_order)

    notes = []
    if not mappings:
        notes.append(f"{code} {asked} is not in this pack. Check the official text.")
    elif applies != code and not sections:
        if applies == "BNS":
            notes.append(f"IPC {asked} has no corresponding provision in the BNS.")
        else:
            notes.append(f"BNS {asked} is new: the IPC has no corresponding section.")
    if applies != code and mappings:
        notes.append(f"For an offence on this date the {applies} applies, not the {code}.")
    if any(m.get("not_in_force") for m in mappings):
        out = [m["bns"] for m in mappings if m.get("not_in_force")]
        notes.append(f"BNS {', '.join(out)} has not been brought into force.")
        if applies == "BNS":
            sections = [s for s in sections if s not in out]
    return {
        "pack": load()["pack"],
        "offence_date": str(offence_date),
        "applies": applies,
        "asked": {"code": code, "section": asked},
        "sections": sections,
        "mappings": mappings,
        "notes": notes,
        "notice": NOTICE,
    }
