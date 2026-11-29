"""SQLite storage for exams, spaced-repetition cards and attempts."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Iterator

from .srs import Card

SCHEMA = """
CREATE TABLE IF NOT EXISTS exams (
    id           TEXT PRIMARY KEY,
    profile      TEXT NOT NULL,
    seed         INTEGER NOT NULL,
    status       TEXT NOT NULL,            -- ready | running | submitted | abandoned
    created_at   TEXT NOT NULL,
    started_at   TEXT,
    deadline     TEXT,
    submitted_at TEXT,
    payload      TEXT NOT NULL,            -- exam from scripts/exam.py (ids + option order)
    answers      TEXT NOT NULL DEFAULT '{}',
    flagged      TEXT NOT NULL DEFAULT '[]',
    result       TEXT
);
CREATE TABLE IF NOT EXISTS cards (
    family      TEXT PRIMARY KEY,
    level       INTEGER NOT NULL DEFAULT 0,
    due         TEXT,
    seen        INTEGER NOT NULL DEFAULT 0,
    correct     INTEGER NOT NULL DEFAULT 0,
    wrong       INTEGER NOT NULL DEFAULT 0,
    last_result TEXT,
    last_seen   TEXT
);
CREATE TABLE IF NOT EXISTS attempts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    ts         TEXT NOT NULL,
    source     TEXT NOT NULL,              -- practice | exam
    qid        TEXT NOT NULL,
    family     TEXT NOT NULL,
    correct    INTEGER NOT NULL,
    confidence TEXT,
    exam_id    TEXT
);
"""


class Store:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.conn() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def conn(self) -> Iterator[sqlite3.Connection]:
        c = sqlite3.connect(self.path)
        c.row_factory = sqlite3.Row
        try:
            yield c
            c.commit()
        finally:
            c.close()

    # ------------------------------------------------------------------ cards
    @staticmethod
    def _card(row: sqlite3.Row) -> Card:
        return Card(
            family=row["family"], level=row["level"],
            due=date.fromisoformat(row["due"]) if row["due"] else None,
            seen=row["seen"], correct=row["correct"], wrong=row["wrong"],
            last_result=row["last_result"],
            last_seen=date.fromisoformat(row["last_seen"]) if row["last_seen"] else None,
        )

    def cards(self) -> dict[str, Card]:
        with self.conn() as c:
            return {r["family"]: self._card(r) for r in c.execute("SELECT * FROM cards")}

    def card(self, family: str) -> Card:
        with self.conn() as c:
            r = c.execute("SELECT * FROM cards WHERE family = ?", (family,)).fetchone()
        return self._card(r) if r else Card(family=family)

    def save_cards(self, cards: list[Card]) -> None:
        with self.conn() as c:
            c.executemany(
                """INSERT INTO cards (family, level, due, seen, correct, wrong, last_result, last_seen)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(family) DO UPDATE SET level=excluded.level, due=excluded.due,
                     seen=excluded.seen, correct=excluded.correct, wrong=excluded.wrong,
                     last_result=excluded.last_result, last_seen=excluded.last_seen""",
                [(k.family, k.level, k.due.isoformat() if k.due else None, k.seen, k.correct, k.wrong,
                  k.last_result, k.last_seen.isoformat() if k.last_seen else None) for k in cards],
            )

    def add_attempts(self, rows: list[tuple]) -> None:
        with self.conn() as c:
            c.executemany(
                "INSERT INTO attempts (ts, source, qid, family, correct, confidence, exam_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
                rows,
            )

    # ------------------------------------------------------------------ exams
    def insert_exam(self, row: dict) -> None:
        with self.conn() as c:
            c.execute(
                """INSERT INTO exams (id, profile, seed, status, created_at, payload)
                   VALUES (:id, :profile, :seed, :status, :created_at, :payload)""",
                row,
            )

    def exam(self, exam_id: str) -> dict | None:
        with self.conn() as c:
            r = c.execute("SELECT * FROM exams WHERE id = ?", (exam_id,)).fetchone()
        return self._exam(r) if r else None

    @staticmethod
    def _exam(r: sqlite3.Row) -> dict:
        d = dict(r)
        d["payload"] = json.loads(d["payload"])
        d["answers"] = json.loads(d["answers"])
        d["flagged"] = json.loads(d["flagged"])
        d["result"] = json.loads(d["result"]) if d["result"] else None
        return d

    def update_exam(self, exam_id: str, **fields) -> None:
        enc = {k: (json.dumps(v, ensure_ascii=False) if k in ("answers", "flagged", "result") else v)
               for k, v in fields.items()}
        sets = ", ".join(f"{k} = :{k}" for k in enc)
        with self.conn() as c:
            c.execute(f"UPDATE exams SET {sets} WHERE id = :id", {**enc, "id": exam_id})

    def exams(self, status: str | None = None, limit: int = 50) -> list[dict]:
        q = "SELECT * FROM exams" + (" WHERE status = ?" if status else "") + \
            " ORDER BY COALESCE(submitted_at, created_at) DESC LIMIT ?"
        args = (status, limit) if status else (limit,)
        with self.conn() as c:
            return [self._exam(r) for r in c.execute(q, args)]

    def open_exams(self) -> list[dict]:
        with self.conn() as c:
            rows = c.execute("SELECT * FROM exams WHERE status IN ('ready', 'running') ORDER BY created_at DESC")
            return [self._exam(r) for r in rows]
