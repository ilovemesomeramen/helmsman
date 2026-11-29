"""Paths, database location and the clock (injectable for tests)."""

from __future__ import annotations

import os
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
SCRIPTS = ROOT / "scripts"
FRONTEND_DIST = ROOT / "frontend" / "dist"


def db_path() -> Path:
    """SQLite file holding the personal learning progress.

    Override with the FB2_DB environment variable (tests and smoke runs use a
    temporary file so the real history stays untouched)."""
    env = os.environ.get("FB2_DB")
    return Path(env) if env else ROOT / "var" / "progress.db"


class Clock:
    """Local wall-clock time. Tests replace it with a fixed clock."""

    def now(self) -> datetime:
        return datetime.now().replace(microsecond=0)

    def today(self) -> date:
        return self.now().date()
