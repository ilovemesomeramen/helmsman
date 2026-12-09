import sqlite3
from datetime import date

from fb2app import srs
from fb2app.db import Store

OLD_CARDS = """CREATE TABLE cards (family TEXT PRIMARY KEY, level INTEGER NOT NULL DEFAULT 0, due TEXT,
    seen INTEGER NOT NULL DEFAULT 0, correct INTEGER NOT NULL DEFAULT 0, wrong INTEGER NOT NULL DEFAULT 0,
    last_result TEXT, last_seen TEXT)"""
OLD_ATTEMPTS = """CREATE TABLE attempts (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, source TEXT NOT NULL,
    qid TEXT NOT NULL, family TEXT NOT NULL, correct INTEGER NOT NULL, confidence TEXT, exam_id TEXT)"""


def test_migration_adds_and_backfills_last_confidence(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as c:
        c.execute(OLD_CARDS)
        c.execute(OLD_ATTEMPTS)
        c.execute("INSERT INTO cards (family, level, due, last_result) VALUES ('F', 1, '2026-12-02', 'right')")
        c.execute("INSERT INTO cards (family, level, due, last_result) VALUES ('G', 1, '2026-12-02', 'wrong')")
        c.executemany("INSERT INTO attempts (ts, source, qid, family, correct, confidence) VALUES (?, 'practice', ?, ?, ?, ?)",
                      [("2026-12-01T09:00:00", "F1", "F", 0, "sure"), ("2026-12-01T10:00:00", "F1", "F", 1, "guess")])
    Store(path)
    store = Store(path)                                         # second start: idempotent
    assert store.card("F").last_confidence == "guess"
    assert store.card("G").last_confidence is None             # no attempts
    assert srs.bucket(store.card("F")) == "dont_know"


def test_last_answered_is_latest_timestamp(store):
    store.add_attempts([("2026-12-01T11:00:00", "practice", "F1", "F", 1, "sure", None),
                        ("2026-12-01T09:00:00", "practice", "F1", "F", 0, "sure", None)])
    assert store.last_answered() == {"F": "2026-12-01T11:00:00"}


def test_cards_roundtrip_last_confidence(store):
    store.save_cards([srs.Card("F", level=1, due=date(2026, 12, 2), last_result="right", last_confidence="unsure")])
    assert store.card("F").last_confidence == "unsure"
    assert store.cards()["F"].last_confidence == "unsure"


def test_migration_restores_a_mistake_fixed_the_same_day(tmp_path):
    """Old code let a right retry right after a mistake overwrite it; the backfill undoes that."""
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as c:
        c.execute(OLD_CARDS)
        c.execute(OLD_ATTEMPTS)
        c.execute("INSERT INTO cards (family, level, due, last_result, last_seen) VALUES ('F', 1, '2026-12-06', 'right', '2026-12-05')")
        c.execute("INSERT INTO cards (family, level, due, last_result, last_seen) VALUES ('G', 2, '2026-12-08', 'right', '2026-12-05')")
        c.executemany("INSERT INTO attempts (ts, source, qid, family, correct, confidence) VALUES (?, 'practice', ?, ?, ?, ?)",
                      [("2026-12-05T09:00:00", "F1", "F", 0, "sure"), ("2026-12-05T09:05:00", "F1", "F", 1, "sure"),
                       ("2026-12-04T09:00:00", "G1", "G", 0, "unsure"), ("2026-12-05T09:00:00", "G1", "G", 1, "sure")])
    store = Store(path)
    f, g = store.card("F"), store.card("G")
    assert (f.last_result, f.last_confidence) == ("wrong", "sure")       # same-day fix: mistake stands
    assert (g.last_result, g.last_confidence) == ("right", "sure")       # fixed next day (due): counts


def test_family_attempts_and_answer_counts(store):
    store.add_attempts([("2026-12-01T11:00:00", "practice", "F1", "F", 1, "sure", None, ["b", "a"]),
                        ("2026-12-01T12:00:00", "exam", "F2", "F", 0, None, "x1")])
    hist = store.family_attempts(["F"])
    assert [h["selected"] for h in hist] == [None, ["b", "a"]]
    assert store.answer_counts() == {"F1": (1, 1, "2026-12-01T11:00:00"), "F2": (1, 0, "2026-12-01T12:00:00")}
