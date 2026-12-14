"""The European Convention on Human Rights, split into articles.

Downloads the official English PDF from echr.coe.int and writes data/convention/articles.json:
all Convention articles ("1".."59") and Articles 1-3 of Protocol No. 1 ("P1-1".."P1-3"),
with the dates of the two protocols that change how the text applies over time.
"""

import hashlib
import json
import re
import urllib.request
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import TypedDict

from core.paths import DATA_DIR as DATA_ROOT

SOURCE_URL = "https://www.echr.coe.int/documents/d/echr/convention_ENG"
DATA_DIR = DATA_ROOT / "convention"
PDF_PATH = DATA_DIR / "convention_eng.pdf"
ARTICLES_PATH = DATA_DIR / "articles.json"

# Protocols 14 and 15 amend the Convention, so their effect is already inside the article text.
# Their dates are what a date-aware answer needs.
PROTOCOLS = [
    {
        "id": "P14",
        "title": "Protocol No. 14",
        "in_force": "2010-06-01",
        "note": "Added the 'significant disadvantage' admissibility criterion (Article 35) "
        "and the single-judge formation.",
    },
    {
        "id": "P15",
        "title": "Protocol No. 15",
        "in_force": "2021-08-01",
        "note": "Shortened the time limit for applying (Article 35) from six months to four; "
        "the four-month limit applies from 2022-02-01.",
    },
]


class Article(TypedDict):
    id: str
    title: str
    text: str


def page_lines(pages: Sequence[str]) -> list[str]:
    """Flatten PDF pages into lines, dropping the page numbers that open each page."""
    lines: list[str] = []
    for page in pages:
        head, *rest = page.split("\n")
        if not re.fullmatch(r"\d+( \d+)?\s*", head):
            rest.insert(0, head)
        lines.extend(line.strip() for line in rest if line.strip())
    return lines


def join_paragraphs(lines: Sequence[str]) -> str:
    """Undo line wrapping, keeping a line break before numbered and lettered clauses."""
    text = ""
    for line in lines:
        if not text:
            text = line
        elif re.match(r"(\d+\.|\([a-z]+\))\s", line):
            text += "\n" + line
        elif text.endswith("-"):  # a hyphenated word broken across lines, e.g. "non-compliance"
            text += line
        else:
            text += " " + line
    return re.sub(r"[^\S\n]+", " ", text)


def _articles_in(lines: Sequence[str], prefix: str) -> list[Article]:
    """Parse "ARTICLE n / heading / body" blocks until the signature clause."""
    articles: list[Article] = []
    number, title, body = None, "", []

    def flush() -> None:
        if number:
            article_id = f"{prefix}{number}"
            articles.append(Article(id=article_id, title=title, text=join_paragraphs(body)))

    in_section_heading = False
    for line in lines:
        if line.lower().startswith("done at "):
            break
        if match := re.fullmatch(r"ARTICLE (\d+)", line):
            flush()
            number, title, body = match.group(1), "", []
            in_section_heading = False
        elif line.startswith("SECTION "):
            in_section_heading = True  # its all-caps name follows, before the next article
        elif number is None or in_section_heading:
            continue
        elif not title:
            title = line
        elif not body and line[0].islower():  # a heading that wraps onto a second line
            title += " " + line
        else:
            body.append(line)
    flush()
    return articles


def parse_articles(pages: Sequence[str]) -> list[Article]:
    lines = page_lines(pages)
    convention = lines[lines.index("ARTICLE 1") :]
    # The first protocol starts after the Convention's signature clause and is headed "Protocol".
    protocol_1 = convention[convention.index("Protocol") :]
    return _articles_in(convention, "") + [
        article for article in _articles_in(protocol_1, "P1-") if article["id"] <= "P1-3"
    ]


def check_complete(articles: Sequence[Article]) -> None:
    expected = [str(n) for n in range(1, 60)] + ["P1-1", "P1-2", "P1-3"]
    found = [article["id"] for article in articles]
    if found != expected:
        raise ValueError(f"parsed the wrong articles: {found}")
    empty = [a["id"] for a in articles if not a["title"] or not a["text"]]
    if empty:
        raise ValueError(f"articles with no heading or text: {empty}")


def download_pdf() -> Path:
    if not PDF_PATH.exists():
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "stare-data-fetch"})
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = response.read()
        if not payload.startswith(b"%PDF"):
            raise ValueError(f"{SOURCE_URL} did not return a PDF")
        PDF_PATH.write_bytes(payload)
    return PDF_PATH


def build() -> list[Article]:
    from pypdf import PdfReader

    pdf = download_pdf()
    articles = parse_articles([page.extract_text() for page in PdfReader(pdf).pages])
    check_complete(articles)
    document = {
        "source_url": SOURCE_URL,
        "retrieved": date.fromtimestamp(pdf.stat().st_mtime).isoformat(),
        "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        "protocols": PROTOCOLS,
        "articles": articles,
    }
    ARTICLES_PATH.write_bytes(json.dumps(document, ensure_ascii=False, indent=2).encode())
    return articles


def load_articles() -> list[Article]:
    if not ARTICLES_PATH.exists():
        raise FileNotFoundError(f"{ARTICLES_PATH} is missing; run `make data`")
    return json.loads(ARTICLES_PATH.read_text(encoding="utf-8"))["articles"]
