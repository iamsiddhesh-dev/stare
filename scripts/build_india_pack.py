"""Download the two source tables and write core/packs/india/mapping.json.

Usage: uv run python scripts/build_india_pack.py [--offline]

The downloads stay under data/ (not committed). No LLM and no API key is involved.
"""

import argparse
import hashlib
import json
import shutil
import urllib.request
from collections import Counter
from pathlib import Path

from core.packs.india import ncrb
from core.packs.india.classify import build_mappings, deleted_entries
from core.packs.india.parse import read_table

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "india"
OUTPUT = ROOT / "core" / "packs" / "india" / "mapping.json"

SOURCES = {
    "correspondence_table": {
        "file": "comparison_summary_BNS_to_IPC.pdf",
        "title": "Correspondence Table and Comparison Summary of BNS to IPC",
        "publisher": "Central Academy for Police Training, Bhopal (BPR&D)",
        "url": "https://www.keralaprisons.gov.in/userfiles/act-and-rules/"
        "comparison_summary_BNS_to_IPC.pdf",
        "sha256": "3ad875b6162deb9d6a722244c537b1ffa72ee20e025f08a32d272f2612cf9a25",
    },
    "official_table": {
        "file": "SectionTableBNS.html",
        "title": "Corresponding Section Table of BNS and IPC",
        "publisher": "National Crime Records Bureau (Sankalan portal)",
        "url": "https://ncrb.gov.in/uploads/SankalanPortal/SectionTableBNS.html",
        "sha256": "",
    },
}


def fetch(source: dict, offline: bool) -> tuple[Path, str]:
    """Return the cached file and its sha256, downloading it if needed."""
    path = CACHE / source["file"]
    if not path.exists():
        if offline:
            raise SystemExit(f"--offline: {path} is missing")
        CACHE.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(source["url"], headers={"User-Agent": "stare-build"})
        with urllib.request.urlopen(request, timeout=120) as response, path.open("wb") as out:
            shutil.copyfileobj(response, out)
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--offline", action="store_true", help="use only the cached downloads")
    args = parser.parse_args()

    pdf, pdf_hash = fetch(SOURCES["correspondence_table"], args.offline)
    if pdf_hash != SOURCES["correspondence_table"]["sha256"]:
        raise SystemExit(f"{pdf} is not the edition this parser was checked against: {pdf_hash}")
    html, html_hash = fetch(SOURCES["official_table"], args.offline)

    official = ncrb.read(html)
    mappings = build_mappings(read_table(pdf), official)
    mappings += deleted_entries(mappings, official)

    hashes = {"correspondence_table": pdf_hash, "official_table": html_hash}
    pack = {
        "pack": "india-ipc-bns",
        "title": "Indian Penal Code, 1860 to Bharatiya Nyaya Sanhita, 2023 (preview)",
        "in_force": "2024-07-01",
        "saving_clause": "BNS section 358",
        "sources": [
            {key: value for key, value in source.items() if key not in ("file", "sha256")}
            | {"role": role, "sha256": hashes[role]}
            for role, source in SOURCES.items()
        ],
        "mappings": mappings,
    }
    # one mapping per line keeps rebuild diffs readable
    head = json.dumps({k: v for k, v in pack.items() if k != "mappings"}, indent=2)
    body = ",\n".join("    " + json.dumps(m, ensure_ascii=False) for m in mappings)
    OUTPUT.write_text(
        f'{head[:-2]},\n  "mappings": [\n{body}\n  ]\n}}\n', encoding="utf-8", newline="\n"
    )

    counts = Counter(m["change_type"] for m in mappings)
    print(f"{len(mappings)} mappings written to {OUTPUT.relative_to(ROOT)}: {dict(counts)}")


if __name__ == "__main__":
    main()
