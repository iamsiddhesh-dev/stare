"""Matters, saved runs, notes and the audit trail, in one SQLite file.

The free host has no persistent disk, so the file starts again after a restart and is seeded with
the demo matters (backend/app/seed.py). Nothing here is needed to answer a question.
"""

import json
import secrets
import sqlite3
import threading
from datetime import date, timedelta
from pathlib import Path

from backend.app import rules
from backend.app.errors import ApiFailure, now
from core.prompts import PROMPT_VERSION

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (run_id TEXT PRIMARY KEY, response TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS matters (
  id TEXT PRIMARY KEY, title TEXT, forum TEXT, relevant_date TEXT, opened TEXT, assignee TEXT,
  status TEXT, next_hearing TEXT, pack TEXT, facts TEXT
);
CREATE TABLE IF NOT EXISTS analyses (
  run_id TEXT PRIMARY KEY, matter_id TEXT, number INTEGER, created_at TEXT
);
CREATE TABLE IF NOT EXISTS notes (id TEXT PRIMARY KEY, matter_id TEXT, by TEXT, at TEXT, text TEXT);
CREATE TABLE IF NOT EXISTS events (
  id TEXT PRIMARY KEY, matter_id TEXT, run_id TEXT, provision_id TEXT, decision TEXT, at TEXT,
  event TEXT, detail TEXT, built_with TEXT, built_with_detail TEXT, sources TEXT, by TEXT
);
"""
MATTER_FIELDS = (
    "id",
    "title",
    "forum",
    "relevant_date",
    "opened",
    "assignee",
    "status",
    "next_hearing",
    "pack",
)
EVENT_FIELDS = ("id", "at", "event", "detail", "built_with", "built_with_detail", "by")


def today() -> str:
    return now()[:10]


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(4)}"


def _built_from(response: dict) -> str:
    """ "graph 13 Dec 2026 · prompt v1" """
    snapshot = date.fromisoformat(response["graph_snapshot"])
    detail = f"graph {snapshot.day} {snapshot:%b %Y}"
    return f"{detail} · prompt {PROMPT_VERSION}" if response["model"] else detail


def _detail(response: dict) -> str:
    """ "Art. 5 and 10 likely, Art. 6 review" """
    parts = []
    for status, word in (("likely", "likely"), ("needs_review", "review")):
        ids = [p["id"] for p in response["provisions"] if p["status"] == status]
        if ids:
            listed = ", ".join(ids[:-1]) + " and " + ids[-1] if len(ids) > 1 else ids[0]
            parts.append(f"Art. {listed} {word}")
    return ", ".join(parts) or "No provision supported"


class Store:
    def __init__(self, path: Path | str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        with self.lock, self.db:
            self.db.executescript(SCHEMA)

    def rows(self, query: str, *args) -> list[sqlite3.Row]:
        with self.lock:
            return self.db.execute(query, args).fetchall()

    def write(self, query: str, *args) -> None:
        with self.lock, self.db:
            self.db.execute(query, args)

    def insert(self, table: str, **values) -> None:
        names = ", ".join(values)
        marks = ", ".join("?" * len(values))
        self.write(f"INSERT INTO {table} ({names}) VALUES ({marks})", *values.values())

    def is_empty(self) -> bool:
        return not self.rows("SELECT 1 FROM matters LIMIT 1")

    # ----- runs -----

    def save_run(self, response: dict) -> None:
        self.write(
            "INSERT OR REPLACE INTO runs VALUES (?, ?)",
            response["run_id"],
            json.dumps(response, ensure_ascii=False),
        )

    def run(self, run_id: str) -> dict:
        rows = self.rows("SELECT response FROM runs WHERE run_id = ?", run_id)
        if not rows:
            raise ApiFailure("not_found", "No saved analysis with this id.")
        response = json.loads(rows[0]["response"])
        linked = self.rows("SELECT matter_id FROM analyses WHERE run_id = ?", run_id)
        response["matter_id"] = linked[0]["matter_id"] if linked else None
        return response

    # ----- matters -----

    def _decisions(self, run_id: str) -> dict[str, str]:
        rows = self.rows(
            "SELECT provision_id, decision FROM events WHERE run_id = ? AND decision IS NOT NULL "
            "ORDER BY rowid",
            run_id,
        )
        return {r["provision_id"]: r["decision"] for r in rows}

    def _chips(self, run_id: str) -> list[dict]:
        decisions = self._decisions(run_id)
        chips = []
        for p in self.run(run_id)["provisions"]:
            a, decision = p["id"], decisions.get(p["id"])
            if decision == "verified":
                chips.append({"label": f"Art. {a} verified", "tone": "ok"})
            elif decision == "kept":
                chips.append({"label": f"Art. {a} kept by counsel", "tone": "muted"})
            elif decision == "removed":
                chips.append({"label": f"Art. {a} removed", "tone": "muted"})
            elif p["status"] == "likely":
                chips.append({"label": f"Art. {a} likely", "tone": "ok"})
            else:
                chips.append({"label": f"Art. {a} review", "tone": "warn"})
        return chips

    def _open_reviews(self, matter_id: str) -> int:
        latest = self.rows(
            "SELECT run_id FROM analyses WHERE matter_id = ? ORDER BY number DESC LIMIT 1",
            matter_id,
        )
        if not latest:
            return 0
        run_id = latest[0]["run_id"]
        decided = self._decisions(run_id)
        return sum(
            p["status"] == "needs_review" and p["id"] not in decided
            for p in self.run(run_id)["provisions"]
        )

    def _summary(self, row: sqlite3.Row) -> dict:
        return {
            **{k: row[k] for k in MATTER_FIELDS},
            "law_changes": rules.changes_since(row["pack"], row["opened"]),
            "open_reviews": self._open_reviews(row["id"]),
            "facts_excerpt": row["facts"][:240],
        }

    def _row(self, matter_id: str) -> sqlite3.Row:
        rows = self.rows("SELECT * FROM matters WHERE id = ?", matter_id)
        if not rows:
            raise ApiFailure("not_found", "No such matter.")
        return rows[0]

    def matters(self) -> dict:
        matters = [self._summary(r) for r in self.rows("SELECT * FROM matters ORDER BY rowid DESC")]
        start = today()
        limit = (date.fromisoformat(start) + timedelta(days=60)).isoformat()
        return {
            "matters": matters,
            "stats": {
                "open": len(matters),
                "with_law_changes": sum(m["law_changes"] > 0 for m in matters),
                "awaiting_review": sum(m["open_reviews"] > 0 for m in matters),
                "hearings_60d": sum(
                    bool(m["next_hearing"]) and start <= m["next_hearing"] <= limit for m in matters
                ),
            },
        }

    def matter(self, matter_id: str) -> dict:
        row = self._row(matter_id)
        analyses = self.rows(
            "SELECT * FROM analyses WHERE matter_id = ? ORDER BY number DESC", matter_id
        )
        notes = self.rows(
            "SELECT id, by, at, text FROM notes WHERE matter_id = ? ORDER BY rowid", matter_id
        )
        events = self.rows(
            "SELECT * FROM events WHERE matter_id = ? ORDER BY at DESC, rowid DESC", matter_id
        )
        return {
            **self._summary(row),
            "facts": row["facts"],
            "analyses": [
                {
                    "run_id": a["run_id"],
                    "number": a["number"],
                    "created_at": a["created_at"],
                    "superseded": i > 0,
                    "chips": self._chips(a["run_id"]),
                }
                for i, a in enumerate(analyses)
            ],
            "notes": [dict(n) for n in notes],
            "audit": [
                {**{k: e[k] for k in EVENT_FIELDS}, "sources": json.loads(e["sources"])}
                for e in events
            ],
        }

    def create_matter(
        self,
        *,
        title: str,
        facts: str,
        relevant_date: str,
        pack: str,
        run_id: str | None = None,
        matter_id: str | None = None,
        **fields,
    ) -> dict:
        matter_id = matter_id or new_id("matter")
        response = None
        if run_id:
            response = self.run(run_id)
            if response["matter_id"]:
                raise ApiFailure("bad_request", "This analysis is already saved in a matter.")
        self.insert(
            "matters",
            **{
                "id": matter_id,
                "title": title,
                "facts": facts,
                "relevant_date": relevant_date,
                "pack": pack,
                "forum": "ECtHR" if pack == "echr" else "Domestic",
                "opened": today(),
                "assignee": "A. Novak",
                "status": "Intake",
                "next_hearing": None,
                **fields,
            },
        )
        if response:
            self.link(matter_id, response)
        return self.matter(matter_id)

    def link(self, matter_id: str, response: dict) -> None:
        """Save a run in a matter and log it."""
        number = 1 + len(self.rows("SELECT 1 FROM analyses WHERE matter_id = ?", matter_id))
        run_id = response["run_id"]
        self.insert(
            "analyses",
            run_id=run_id,
            matter_id=matter_id,
            number=number,
            created_at=response["created_at"],
        )
        sources = dict.fromkeys(s["id"] for p in response["provisions"] for s in p["sources"])
        model = response["model"]
        self.insert(
            "events",
            id=new_id("ev"),
            matter_id=matter_id,
            run_id=run_id,
            at=response["created_at"],
            event=f"Analysis {number:02d}",
            detail=_detail(response),
            built_with=model or "Graph only, no language model",
            built_with_detail=_built_from(response),
            sources=json.dumps(list(sources)),
            by="Stare",
        )
        # decisions taken on the run before it was saved belong to the matter too
        self.write("UPDATE events SET matter_id = ? WHERE run_id = ?", matter_id, run_id)

    def update_matter(self, matter_id: str, patch: dict) -> dict:
        self._row(matter_id)
        for key, value in patch.items():
            if key in ("title", "status", "assignee", "next_hearing"):
                if value is None and key != "next_hearing":
                    continue
                self.write(f"UPDATE matters SET {key} = ? WHERE id = ?", value, matter_id)
        return self.matter(matter_id)

    def add_note(self, matter_id: str, by: str, text: str, at: str | None = None) -> dict[str, str]:
        self._row(matter_id)
        note = {"id": new_id("note"), "by": by, "at": at or now(), "text": text}
        self.insert("notes", matter_id=matter_id, **note)
        return note

    def law_watch(self, matter_id: str) -> dict:
        row = self._row(matter_id)
        return rules.law_watch(row["pack"], row["opened"], row["relevant_date"])

    # ----- counsel's decisions -----

    def verify(
        self, run_id: str, provision_id: str, decision: str, reason: str | None, by: str
    ) -> dict:
        response = self.run(run_id)
        provision = next((p for p in response["provisions"] if p["id"] == provision_id), None)
        if provision is None:
            raise ApiFailure("not_found", "No such provision in this analysis.")
        verb = {
            "verified": f"Article {provision_id} verified",
            "kept": f"Counsel kept Article {provision_id}",
            "removed": f"Counsel removed Article {provision_id}",
        }
        event = {
            "id": new_id("ev"),
            "at": now(),
            "event": verb[decision],
            "detail": f"“{reason}”" if reason else None,
            "built_with": "Human decision",
            "built_with_detail": None,
            "by": by,
        }
        sources = [s["id"] for s in provision["sources"]]
        self.insert(
            "events",
            matter_id=response["matter_id"],
            run_id=run_id,
            provision_id=provision_id,
            decision=decision,
            sources=json.dumps(sources),
            **event,
        )
        return {**event, "sources": sources}
