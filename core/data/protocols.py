"""Official texts of Protocols No. 14 and No. 15 (the amending protocols), split into articles.

These are the documents the as-of check is built from, and both systems see them: the vector
index embeds them next to the consolidated Convention, and the graph's dated rules quote them.
Downloaded once from echr.coe.int into data/convention/ (gitignored, like the Convention PDF).
"""

import re
import urllib.request
from functools import cache
from pathlib import Path

from core.data.convention import DATA_DIR

PROTOCOL_URLS = {
    "P14": "https://www.echr.coe.int/documents/d/echr/Library_Collection_P14_ETS194E_ENG",
    "P15": "https://www.echr.coe.int/documents/d/echr/Protocol_15_ENG",
}


def pdf_path(pid: str) -> Path:
    return DATA_DIR / f"protocol{pid[1:]}_eng.pdf"


def download(pid: str) -> Path:
    path = pdf_path(pid)
    if not path.exists():
        request = urllib.request.Request(PROTOCOL_URLS[pid], headers={"User-Agent": "stare"})
        with urllib.request.urlopen(request, timeout=60) as response:
            data = response.read()
        if not data.startswith(b"%PDF-"):
            raise ValueError(f"{PROTOCOL_URLS[pid]} did not return a PDF")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return path


@cache
def protocol_articles(pid: str) -> list[dict[str, str]]:
    """[{id: "P15-4", protocol: "P15", article: "4", text}] for one amending protocol."""
    from pypdf import PdfReader

    text = "\n".join(page.extract_text() for page in PdfReader(download(pid)).pages)
    text = re.sub(r"\n\s*\d+ CETS \d+ [^\n]*\n", "\n", text)  # running page headers
    text = re.sub(r"_{10,}", "", text)
    parts = re.split(r"\n\s*Article (\d+)\s*\n", text)
    out = []
    for number, body in zip(parts[1::2], parts[2::2], strict=True):
        body = re.sub(r"\s+", " ", body).strip()
        body = body.split(" In witness whereof")[0]
        out.append({"id": f"{pid}-{number}", "protocol": pid, "article": number, "text": body})
    return out
