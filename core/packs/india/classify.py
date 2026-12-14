"""Turn table rows into mappings, and decide which are renumberings and which are changes.

The rule is deliberately one-sided, because the costly mistake is telling a lawyer that a
changed provision is the same. A mapping is ``renumbered`` only when the source's comment is
made up entirely of phrases known to leave the law alone (``NEUTRAL``), one IPC section goes to
one BNS provision, and the official table does not say otherwise. Anything unrecognised counts
as ``changed``.

``change_summary`` is written here from those facts. The source's own prose is not copied.
"""

import re
from collections import defaultdict

from core.packs.india.ncrb import NcrbTable
from core.packs.india.parse import Row

SUBSECTION = r"(?:a |as )?(?:sub[ -]?section|clause)"

# whole phrases of the source's comments that record no change to the law itself
NEUTRAL = [
    # "no change" and the source's own verdict that the substance is the same
    r"no changes? (?:were|was) made except for the corresponding chapter numbers mentioned "
    r"in heading are dropped in bns",
    r"no change except \"code\" is replaced with \"sanhita\".*",
    r"no other changes?",
    r"no changes?(?: except(?: that)?)?",
    r"(?:formal changes?|phraseology changed),? but (?:the )?essence is (?:the )?same",
    r"formal changes?",
    r"without (?:changing (?:a word|the essence)|any change)",
    # renumbering into a sub-section or clause
    rf"(?:the |this )?(?:ipc )?section (?:is )?(?:included|reproduced) (?:as|in) {SUBSECTION}"
    r"(?: (?:of|in)(?: the)? bns)?",
    r"(?:the |this )?ipc section defin(?:ing|es) (?:cheating|the offence).*?(?:as|in) "
    rf"{SUBSECTION}(?: in the bns)?",
    r"(?:this is a definition section which is|definition) presented (?:in bns )?as "
    rf"{SUBSECTION}(?: in bns)?",
    r"ipc section (?:is )?reorgani[sz]ed in (?:the )?form of clauses?[^.]*?in bns",
    rf"ipc section \d+ both paragraphs, are reproduced in two different {SUBSECTION}s?"
    r"[^.]*?bns",
    # layout: headings, numbering, clause letters
    r"(?:and )?sans (?:separate )?(?:sub-?)?headings?(?: thereof)?",
    r"(?:the )?(?:sub-?)?headings? (?:is|are) (?:dropped|changed|reframed)",
    r"(?:and )?sub-headings? (?:is|are) dropped",
    r"\"lurking\" ?is dropped ?from heading",
    r"heading changed and first, secondly, thirdly replaced with \(a\), \(b\), \(c\)",
    r"(?:the )?(?:section is )?(?:formal changes )?reorgani[sz]ed in (?:the )?form of "
    r"(?:clauses?|sub-section) ?(?:\(\w+\),? ?(?:and )?)+",
    r"paragraphs are rephrased as clauses ?(?:\(\w+\),? ?(?:and )?)+",
    r"(?:there is a change in phraseology; also, )?first, second(?:ly)?,.*?(?:replaced|have ?been "
    r"replaced) (?:with|by) ?(?:\( ?\w ?\),? ?(?:and ?)?)+",
    r"clauses named (?:as )?(?:\(\w\),? ?)+",
    r"two paragraphs were merged together with the help of the coordinating conjunction \"but\"",
    r"(?:with addition of )?(?:the )?(?:words? )?\"[^\"]*\"(?: and \"[^\"]*\")?"
    r"(?: (?:is|are) added)? in (?:the )?heading",
    # drafting conventions used throughout the new code
    r"(?:the )?word [\"'](?:denotes|is)[\"'] (?:is )?replaced ?(?:with|by) ?[\"']means[\"']",
    r"(?:the )?words? \"court of justice\" (?:is|are) replaced (?:with|by) \"court\"",
    r"\"court of justice\" is (?:replaced|changed) (?:by|to|with) \"court\"",
    r"words \"the last preceding section\" is replaced by \"section \d+\"",
    r"in place of words \"defined in last preceding section\" previous section number is "
    r"mentioned in bns",
    r"words \"defined in last preceding section\" are excluded",
    r"\"this section\" is used instead of \"200\" \(section\) in the explanation of ipc "
    r"u/s 200 ipc",
    r"in this section, a cross reference to bnss has been made, whereas ipc does not refer to "
    r"crpc in this context",
    r"sub-section of ipc is treated as individual section in bns with heading",
]  # fmt: skip
NEUTRAL_RE = [re.compile(pattern) for pattern in NEUTRAL]
FILLER = {"in", "the", "bns", "and", "ipc", "section", "is", "a", "as", "of", "except", "that"}

# headings the source table gets wrong, taken from the official table instead
SUBJECT_CORRECTIONS = {
    # the source repeats a ransom-kidnapping heading; BNS 87 and IPC 366 are about marriage
    "87": "Kidnapping, abducting or inducing woman to compel her marriage, etc",
}

PUNISHMENT_TERMS = {
    "imprisonment": r"imprisonment",
    "fine": r"\bfine\b",
    "community service": r"community service",
    "death penalty": r"death (?:penalty|sentence)|punishment is (?:only )?(?:a )?death",
    "repeat or minimum term": r"punishment for subsequent convictions|minimum (?:mandatory )?"
    r"punishment",
}
PUNISHMENT_CHANGE = (
    r"increas|reduc|added|introduc|enhanc|defined|extend|stipulat|mandatory|minimum|alternate|"
    r"limit|fixed|from .+ to |punished with .+ removed"
)


def normalize_text(text: str) -> str:
    """Lower case with plain quotes, for matching."""
    text = text.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    text = re.sub(r"(?<![a-z])'|'(?![a-z])", '"', text.lower())  # keep apostrophes in words
    return " ".join(text.split())


def residual(summary: str) -> str:
    """What is left of a comment once every neutral phrase is removed ('' means no change)."""
    text = normalize_text(summary)
    if re.search(r"essence is (?:the )?same", text):  # the source's own verdict
        return ""
    for pattern in NEUTRAL_RE:
        text = pattern.sub(" ", text)
    words = [w for w in re.findall(r"[a-z0-9]+", text) if w not in FILLER]
    return " ".join(words)


def bns_label(cell: str) -> str:
    """'103 (2)' -> '103(2)', '189(8)/ (9)' -> '189(8)/(9)', '197(1)d' -> '197(1)(d)'."""
    if match := re.fullmatch(r"Explanati ?on to section (\d+)", cell):
        return f"{match[1]}(Explanation)"
    label = re.sub(r"\s+", "", cell)
    label = re.sub(r"\)([a-z])$", r")(\1)", label)
    return label.replace("),(", ")/(")


def ipc_refs(cell: str) -> list[str]:
    """The IPC sections a cell names: '230 to 232, 489A' -> ['230', '231', '232', '489A']."""
    text = re.sub(r"Explanat ?ion|Clause-\d+", "", cell)
    refs: list[str] = []
    pattern = r"(\d+) to (\d+)|(\d+)(-?[A-Z]{1,2})?(?![a-z\d])((?: ?\(\d+\)/?)*)"
    for low, high, number, suffix, parts in re.findall(pattern, text):
        if low:
            refs += [str(n) for n in range(int(low), int(high) + 1)]
            continue
        section = number + suffix.replace("-", "")
        subsections = re.findall(r"\((\d+)\)", parts)
        refs += [f"{section}({part})" for part in subsections] or [section]
    return refs


def section_of(ref: str) -> str:
    """'376(3)' -> '376'; '103(2)' -> '103'."""
    return ref.split("(")[0]


def tidy_subject(subject: str) -> str:
    subject = re.sub(r"([a-z])- ([a-z])", r"\1-\2", subject)  # a hyphen at a line break
    return subject.strip(" .—-")


def resolve_ditto(rows: list[Row]) -> list[str]:
    """Each row's comment, with 'Ditto' replaced by the comment it repeats."""
    comments: list[str] = []
    for row in rows:
        ditto = normalize_text(row.summary).startswith("ditto")
        comments.append(comments[-1] if ditto else row.summary)
    return comments


def punishment_terms(rest: str, comment: str) -> list[str]:
    """Which penalties a changed comment says were altered."""
    text = normalize_text(comment)
    if not rest or not re.search(PUNISHMENT_CHANGE, text):
        return []
    return [term for term, pattern in PUNISHMENT_TERMS.items() if re.search(pattern, text)]


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def _summary(entry: dict, split: dict[str, list[str]]) -> str:
    bns, ipc, kinds = entry["bns"], entry["ipc"], entry["change_kinds"]
    if entry["change_type"] == "new":
        return "New provision: no IPC section corresponds to it."
    if not kinds:
        return f"IPC {_join(ipc)} is renumbered as BNS {bns}. No change of substance is recorded."
    parts = []
    if "merged" in kinds:
        parts.append(f"Combines IPC {_join(ipc)} in BNS {bns}.")
    for ref in ipc:
        if "split" in kinds and ref in split:
            parts.append(f"IPC {ref} is divided between BNS {_join(split[ref])}.")
    if "punishment" in kinds:
        parts.append(f"Punishment changed ({', '.join(entry['punishment_changed'])}).")
    if "wording" in kinds:
        parts.append("The wording or scope of the provision changed.")
    if "official_flag" in kinds:
        parts.append("The official table marks this section as changed.")
    return " ".join(parts) + " Compare both texts before relying on it."


def build_mappings(rows: list[Row], ncrb: NcrbTable) -> list[dict]:
    """One entry per table row that maps or creates a provision, in table order."""
    comments = resolve_ditto(rows)
    entries: list[dict] = []
    for row, comment in zip(rows, comments, strict=True):
        is_new = row.ipc == "-" or row.ipc.lower().startswith("new")
        refs = [] if is_new else ipc_refs(row.ipc)
        if not refs and not is_new:
            if row.ipc:
                raise ValueError(f"unreadable IPC cell for BNS {row.bns}: {row.ipc!r}")
            continue  # a heading row: it maps nothing
        label = bns_label(row.bns)
        if not re.fullmatch(r"\d+(\([\w]+\)|/)*", label):
            raise ValueError(f"unreadable BNS cell: {row.bns!r}")
        entries.append(
            {
                "bns": label,
                "ipc": refs,
                "subject": tidy_subject(row.subject),
                "source_page": row.page,
                "comment": comment,
            }
        )

    _add_official_sections(entries, ncrb)

    used_in: dict[str, list[str]] = defaultdict(list)
    for entry in entries:
        for ref in entry["ipc"]:
            used_in[ref].append(entry["bns"])
    split = {ref: labels for ref, labels in used_in.items() if len(labels) > 1}

    for entry in entries:
        comment = entry.pop("comment")
        kinds: list[str] = []
        punishment: list[str] = []
        if not entry["ipc"]:
            entry["change_type"] = "new"
        else:
            rest = residual(comment)
            punishment = punishment_terms(rest, comment)
            if len({section_of(ref) for ref in entry["ipc"]}) > 1:
                kinds.append("merged")
            if any(ref in split for ref in entry["ipc"]):
                kinds.append("split")
            if punishment:
                kinds.append("punishment")
            elif rest:
                kinds.append("wording")
            entry["change_type"] = "changed" if kinds else "renumbered"
        entry["change_kinds"] = kinds
        entry["punishment_changed"] = punishment
        if "will not come into force" in normalize_text(comment):
            entry["not_in_force"] = True

    _apply_official_flags(entries, ncrb)

    for entry in entries:
        entry["change_summary"] = _summary(entry, split)
        if subject := SUBJECT_CORRECTIONS.get(entry["bns"]):
            entry["subject"], entry["subject_corrected"] = subject, True
        if entry.get("not_in_force"):
            entry["change_summary"] += " Not brought into force with the rest of the BNS."
    return entries


def _bns_section(entry: dict) -> int:
    return int(section_of(entry["bns"]))


def _add_official_sections(entries: list[dict], ncrb: NcrbTable) -> None:
    """Add the IPC sections the official table lists and the PDF leaves out."""
    mapped = {section_of(ref) for e in entries for ref in e["ipc"]}
    for entry in entries:
        entry["ipc_added_from_official"] = []
    for bns, section in sorted(ncrb.pairs):
        if section in mapped:
            continue
        candidates = [e for e in entries if _bns_section(e) == bns and e["ipc"]]
        if not candidates:
            raise ValueError(f"official pair BNS {bns} <- IPC {section} has no row to join")
        target = next((e for e in candidates if e["bns"] == ncrb.labels[bns, section]), None)
        if target is None:
            raise ValueError(f"no row for {ncrb.labels[bns, section]} to take IPC {section}")
        target["ipc"].append(section)
        target["ipc_added_from_official"].append(section)
        mapped.add(section)


def _apply_official_flags(entries: list[dict], ncrb: NcrbTable) -> None:
    """Record official agreement, and never call a section unchanged if it is flagged changed."""
    by_section: dict[int, list[dict]] = defaultdict(list)
    for entry in entries:
        section = _bns_section(entry)
        by_section[section].append(entry)
        added = set(entry["ipc_added_from_official"])
        listed = [(section, section_of(ref)) in ncrb.pairs for ref in entry["ipc"]]
        if not entry["ipc"]:
            entry["official_table"] = "not_compared"
        elif all(listed):
            entry["official_table"] = "adds_a_section" if added else "agrees"
        else:
            entry["official_table"] = "differs"
    for section in ncrb.changed:
        group = by_section.get(section, [])
        if group and all(e["change_type"] == "renumbered" for e in group):
            for entry in group:
                entry["change_type"] = "changed"
                entry["change_kinds"] = ["official_flag"]


def deleted_entries(entries: list[dict], ncrb: NcrbTable) -> list[dict]:
    """IPC sections the official table marks deleted and no BNS provision takes over."""
    mapped = {section_of(ref) for e in entries for ref in e["ipc"]}
    return [
        {
            "bns": None,
            "ipc": [number],
            "subject": title,
            "change_type": "deleted",
            "change_kinds": [],
            "punishment_changed": [],
            "change_summary": f"IPC {number} has no corresponding BNS provision.",
            "source_page": None,
        }
        for number, title in sorted(ncrb.deleted.items(), key=lambda item: ref_order(item[0]))
        if number not in mapped
    ]


def ref_order(ref: str) -> tuple[int, str]:
    number = re.match(r"\d+", ref)
    return int(number[0]), ref[number.end() :]
