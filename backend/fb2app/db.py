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
    last_seen   TEXT,
    last_confidence TEXT                  -- confidence of the last counted answer
);
CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT
);
CREATE TABLE IF NOT EXISTS attempts (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    ts         TEXT NOT NULL,
    source     TEXT NOT NULL,              -- practice | exam | lights
    qid        TEXT NOT NULL,
    family     TEXT NOT NULL,
    correct    INTEGER NOT NULL,
    confidence TEXT,
    exam_id    TEXT,
    selected   TEXT                        -- JSON list of ticked option keys (catalogue answers)
);
"""


class Store:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.conn() as c:
            c.executescript(SCHEMA)
            self._migrate(c)

    @staticmethod
    def _migrate(c: sqlite3.Connection) -> None:
        if "selected" not in {r["name"] for r in c.execute("PRAGMA table_info(attempts)")}:
            c.execute("ALTER TABLE attempts ADD COLUMN selected TEXT")
        cols = {r["name"] for r in c.execute("PRAGMA table_info(cards)")}
        if "last_confidence" not in cols:
            c.execute("ALTER TABLE cards ADD COLUMN last_confidence TEXT")
            c.execute("""UPDATE cards SET last_confidence = (SELECT a.confidence FROM attempts a
                         WHERE a.family = cards.family ORDER BY a.id DESC LIMIT 1)""")
            # Old code let a right retry on the day of a mistake overwrite it; restore the mistake.
            c.execute("""UPDATE cards SET last_result = 'wrong', last_confidence = (
                             SELECT w.confidence FROM attempts w WHERE w.family = cards.family AND w.correct = 0
                               AND substr(w.ts, 1, 10) = cards.last_seen ORDER BY w.id DESC LIMIT 1)
                         WHERE last_result = 'right' AND EXISTS (
                             SELECT 1 FROM attempts w WHERE w.family = cards.family AND w.correct = 0
                               AND substr(w.ts, 1, 10) = cards.last_seen)""")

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
            last_confidence=row["last_confidence"],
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
                """INSERT INTO cards (family, level, due, seen, correct, wrong, last_result, last_seen, last_confidence)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(family) DO UPDATE SET level=excluded.level, due=excluded.due,
                     seen=excluded.seen, correct=excluded.correct, wrong=excluded.wrong,
                     last_result=excluded.last_result, last_seen=excluded.last_seen,
                     last_confidence=excluded.last_confidence""",
                [(k.family, k.level, k.due.isoformat() if k.due else None, k.seen, k.correct, k.wrong,
                  k.last_result, k.last_seen.isoformat() if k.last_seen else None, k.last_confidence)
                 for k in cards],
            )

    def add_attempts(self, rows: list[tuple]) -> None:
        """Rows: (ts, source, qid, family, correct, confidence, exam_id[, selected keys])."""
        def enc(r: tuple) -> tuple:
            sel = r[7] if len(r) > 7 else None
            return (*r[:7], json.dumps(list(sel)) if sel is not None else None)
        with self.conn() as c:
            c.executemany(
                "INSERT INTO attempts (ts, source, qid, family, correct, confidence, exam_id, selected) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [enc(r) for r in rows],
            )

    def family_attempts(self, families: list[str]) -> list[dict]:
        """Answers given to these families, newest first."""
        if not families:
            return []
        marks = ", ".join("?" for _ in families)
        with self.conn() as c:
            rows = c.execute(f"SELECT id, ts, source, qid, family, correct, confidence, exam_id, selected FROM attempts "
                             f"WHERE family IN ({marks}) ORDER BY id DESC", families).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["selected"] = json.loads(d["selected"]) if d["selected"] else None
            out.append(d)
        return out

    def answer_counts(self) -> dict[str, tuple[int, int, str]]:
        """Per question id: (answers, correct, latest timestamp), catalogue answers only."""
        with self.conn() as c:
            rows = c.execute("SELECT qid, COUNT(*), SUM(correct), MAX(ts) FROM attempts "
                             "WHERE source IN ('practice', 'exam') GROUP BY qid").fetchall()
        return {r[0]: (r[1], r[2] or 0, r[3]) for r in rows}

    def last_answered(self) -> dict[str, str]:
        """Timestamp of the latest answer per family."""
        with self.conn() as c:
            return {r[0]: r[1] for r in c.execute("SELECT family, MAX(ts) FROM attempts GROUP BY family")}

    def first_answered(self) -> dict[str, str]:
        """Timestamp of the first answer per family."""
        with self.conn() as c:
            return {r[0]: r[1] for r in c.execute("SELECT family, MIN(ts) FROM attempts GROUP BY family")}

    # ------------------------------------------------------------------ settings
    def setting(self, key: str) -> str | None:
        with self.conn() as c:
            r = c.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return r[0] if r else None

    def set_setting(self, key: str, value: str | None) -> None:
        with self.conn() as c:
            c.execute("INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                      (key, value))

    def attempts(self) -> list[dict]:
        """All recorded answers, oldest first (timestamps are local wall-clock time)."""
        with self.conn() as c:
            rows = c.execute("SELECT ts, source, family, correct, confidence FROM attempts ORDER BY id").fetchall()
        return [dict(r) for r in rows]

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
