"""The training cases' facts in one small SQLite file, so a server needs no dataset library.

``datasets`` and its Arrow cache are slow to import and heavy for a 512 MB host. The API reads
only the facts of a few cases per question, so they are exported once (zlib per case) to
``data/api/cases.sqlite`` by ``scripts/build_api_bundle.py``.
"""

import json
import sqlite3
import threading
import zlib
from collections.abc import Iterable, Sequence
from pathlib import Path

from core.paths import DATA_DIR

CASES_DB = DATA_DIR / "api" / "cases.sqlite"


def write(path: Path, facts_by_case: Iterable[Sequence[str]]) -> int:
    """Write one row per training case, in order; case id = position."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    with db:
        db.execute("CREATE TABLE cases (id INTEGER PRIMARY KEY, facts BLOB NOT NULL)")
        n = 0
        for facts in facts_by_case:
            blob = zlib.compress(json.dumps(list(facts), ensure_ascii=False).encode(), 9)
            db.execute("INSERT INTO cases VALUES (?, ?)", (n, blob))
            n += 1
    db.close()
    tmp.replace(path)
    return n


class CaseDB:
    """Looks like the dataset rows: ``rows[case_id]["text"]``, or ``rows["text"]`` for all."""

    def __init__(self, path: Path = CASES_DB):
        self._db = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, check_same_thread=False)
        self._lock = threading.Lock()

    def __getitem__(self, case_id: int | str):
        if case_id == "text":  # the whole column, as the graph build and the tf-idf fit read it
            with self._lock:
                ids = [r[0] for r in self._db.execute("SELECT id FROM cases ORDER BY id")]
            return (self[i]["text"] for i in ids)
        with self._lock:
            row = self._db.execute(
                "SELECT facts FROM cases WHERE id = ?", (int(case_id),)
            ).fetchone()
        if row is None:
            raise IndexError(case_id)
        return {"text": json.loads(zlib.decompress(row[0]))}
