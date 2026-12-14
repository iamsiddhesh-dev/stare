"""Read the National Crime Records Bureau's section table (two columns: BNS and IPC).

It is the official side of the pack: it cross-checks the pairs read from the PDF, it is the
source for deleted IPC sections, and it tags the BNS sections whose substance changed.
"""

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

# a section number (with its letter suffix) followed by the start of a title
IPC_NUMBER = re.compile(
    r"(?<![\w(])(\d{1,3}(?:-?[A-Z]{1,2})?)(?![A-Za-z\d])\s*(?:\(\d+\))?\s*[.\-–]?\s*(?=[A-Z\"“‘'])"
)


@dataclass
class NcrbTable:
    pairs: set[tuple[int, str]] = field(default_factory=set)  # (bns section, ipc section)
    deleted: dict[str, str] = field(default_factory=dict)  # ipc section -> title
    changed: set[int] = field(default_factory=set)  # bns sections marked "(Change)"
    # the finest bns label the table gives for a pair: (70, "376DA") -> "70(2)"
    labels: dict[tuple[int, str], str] = field(default_factory=dict)


class _Rows(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.tables: list[list[list[str]]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tables.append([])
        elif tag == "tr":
            self._row = []
        elif tag in ("td", "th"):
            self._cell = []

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None and self.tables:
            self.tables[-1].append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def ipc_sections(cell: str) -> list[str]:
    """Every IPC section number that heads an entry in one cell."""
    if match := re.match(r"Explanation to (\d+[A-Z]{0,2})", cell):
        return [match[1]]
    found = [m.replace("-", "") for m in IPC_NUMBER.findall(cell)]
    # "376(3)" alone has no title after it
    if leading := re.match(r"(\d{1,3}(?:-?[A-Z]{1,2})?)(?![A-Za-z\d])", cell):
        if (number := leading[1].replace("-", "")) not in found:
            found.insert(0, number)
    return found


def parse(html: str) -> NcrbTable:
    reader = _Rows()
    reader.feed(html)
    # the page holds the table twice, once per column order: keep the BNS-first one
    rows = next(t for t in reader.tables if t and t[0][0].startswith("Bharatiya Nyaya"))
    table = NcrbTable()
    section: int | None = None
    label = ""
    for row in rows[1:]:
        if len(row) != 2:
            continue
        bns, ipc = row
        if bns == "Deleted":
            for number in ipc_sections(ipc):
                table.deleted[number] = re.sub(r"^\W*\d+[A-Z]*\s*[.\-–]\s*", "", ipc).strip(' “”".')
            continue
        # "115. Voluntarily causing hurt. 115(1)", "3(2)", "Cheating by personation 319(1)"
        if match := re.match(r"(\d{1,3})\s*[.(]", bns) or re.search(r"(\d{1,3})\s*\(\d", bns):
            section = int(match[1])
            # "70. Gang rape. 70(1)" and "189 (2)" end in their own label
            labels = re.findall(r"\d{1,3}(?:\s*\(\w+\))+", bns)
            label = re.sub(r"\s+", "", labels[-1]) if labels else str(section)
        elif bns.startswith(("CHAPTER", "Of ", "Chapter")):
            continue
        if section is None or ipc.startswith(("CHAPTER", "Of ")):
            continue
        if "(Change)" in bns:
            table.changed.add(section)
        if not ipc.startswith("New"):
            for number in ipc_sections(ipc):
                table.pairs.add((section, number))
                table.labels[section, number] = label
    return table


def read(path: Path) -> NcrbTable:
    return parse(path.read_text(encoding="utf-8-sig"))
