"""Read the correspondence table out of the source PDF.

The PDF is a Word export: every table border is a thin filled rectangle and every piece of text
carries its position. Cells are therefore read from the drawn borders, not guessed from spacing:
the four columns come from the vertical borders, the rows from the horizontal ones.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pypdf only reads the source pdf at build time; a server does not ship it
    from pypdf import PageObject

COLUMNS = 4  # bns section, subject, ipc section(s), summary of comparison
BORDER_WIDTH = 2.0  # a filled rectangle thinner than this is a border
SAME = 2.5  # positions closer than this are the same border or the same text line


@dataclass
class Row:
    page: int
    bns: str
    subject: str
    ipc: str
    summary: str
    continuation_pages: list[int] = field(default_factory=list)


def _cluster(values: list[float]) -> list[float]:
    out: list[float] = []
    for value in sorted(values):
        if not out or value - out[-1] > SAME:
            out.append(value)
    return out


def _page_content(page: PageObject) -> tuple[list, list, list]:
    """Return (vertical borders, horizontal borders, text chunks as (x, y, text))."""
    vertical: list[tuple[float, float, float]] = []  # x, y_low, y_high
    horizontal: list[tuple[float, float, float]] = []  # y, x_low, x_high
    chunks: list[tuple[float, float, str]] = []

    def on_operator(operator, args, cm, tm):
        if operator != b"re":
            return
        x, y, width, height = (float(value) for value in args)
        x, y = x * cm[0] + cm[4], y * cm[3] + cm[5]
        width, height = width * cm[0], height * cm[3]
        if abs(width) < BORDER_WIDTH <= abs(height):
            vertical.append((x, min(y, y + height), max(y, y + height)))
        elif abs(height) < BORDER_WIDTH <= abs(width):
            horizontal.append((y, min(x, x + width), max(x, x + width)))

    def on_text(text, cm, tm, font, size):
        # keep whitespace-only chunks: word spaces are sometimes drawn on their own
        if text:
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            chunks.append((x, y, text.replace("\n", " ")))

    page.extract_text(visitor_operand_before=on_operator, visitor_text=on_text)
    return vertical, horizontal, chunks


def _join(chunks: list[tuple[float, float, str]]) -> str:
    """Join text chunks in reading order: lines top to bottom, then left to right."""
    lines: list[list[tuple[float, float, str]]] = []
    for chunk in sorted(chunks, key=lambda c: -c[1]):
        if lines and lines[-1][0][1] - chunk[1] <= 4.0:
            lines[-1].append(chunk)
        else:
            lines.append([chunk])
    text = " ".join("".join(c[2] for c in sorted(line, key=lambda c: c[0])) for line in lines)
    return " ".join(text.split())


def page_cells(page: PageObject) -> list[list[str]]:
    """Return the table rows of one page, each as four cell strings."""
    vertical, horizontal, chunks = _page_content(page)
    edges = _cluster([x for x, _, _ in vertical])
    if len(edges) != COLUMNS + 1:
        return []
    # one row per band between horizontal borders that cross the first column: a BNS cell
    # spanning several IPC lines stays one row
    lines = _cluster([y for y, x0, x1 in horizontal if x0 < edges[1] - SAME and x1 > edges[0]])
    top, bottom = max(y for _, _, y in vertical), min(y for _, y, _ in vertical)
    bounds = _cluster([*lines, top, bottom])
    rows = []
    for low, high in reversed(list(zip(bounds, bounds[1:], strict=False))):
        cells = []
        for column in range(COLUMNS):
            left, right = edges[column] - SAME, edges[column + 1] - SAME
            cells.append(_join([c for c in chunks if left <= c[0] < right and low < c[1] < high]))
        if any(cells):
            rows.append(cells)
    return rows


def read_table(path: Path) -> list[Row]:
    """Return the table's rows in order. A row split over a page break is merged back."""
    rows: list[Row] = []
    started = False  # the title above the table falls inside its columns
    from pypdf import PdfReader

    for number, page in enumerate(PdfReader(path).pages, start=1):
        for bns, subject, ipc, summary in page_cells(page):
            if not started:
                started = bns.startswith("BNS")  # the header row on page 1
                continue
            if rows and not bns:
                last = rows[-1]
                last.subject = f"{last.subject} {subject}".strip()
                last.ipc = f"{last.ipc} {ipc}".strip()
                last.summary = f"{last.summary} {summary}".strip()
                last.continuation_pages.append(number)
                continue
            rows.append(Row(number, bns, subject, ipc, summary))
    return rows
