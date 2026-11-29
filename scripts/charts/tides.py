"""Tide solver for the FB2 Gezeitenarbeit (standard library only).

Uses the digitized official tide calendar (data/charts/tide_curve.json) and the
OeSV moon-phase table 2019 (data/charts/chart_data.json).

Rules, verified against the 20 official GA answer keys
(scripts/charts/verify_official.py):

* Alter der Gezeit: shift the given time back by the Springverspätung, then
  find the nearest moon phase. Within SPRING_NEAP_WINDOW_DAYS of new/full moon
  -> "Springzeit", within that window of a quarter -> "Nippzeit", otherwise
  "Mittzeit". (Official sets: spring/neap at <= 1.61 d, Mittzeit at >= 2.24 d.)
* Next HW / LW: the first high / low water after the given time, read from the
  tide curve, with its height.
* Entry over a bar: required tide height = draft + safety margin - charted
  depth; the answer is the first time at or after the given time at which the
  curve reaches that height.
"""

from __future__ import annotations

import bisect
import json
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EPOCH = datetime(2019, 5, 1)
SPRING_NEAP_WINDOW_DAYS = 2.0
# Heights are compared at 1 cm resolution: the official answers treat a tide that
# reaches the required height only at its (flat) peak as sufficient.
HEIGHT_EPS_M = 0.005

_curve = None


def curve() -> dict:
    global _curve
    if _curve is None:
        data = json.loads((ROOT / "data" / "charts" / "tide_curve.json").read_text(encoding="utf-8"))
        data["t"] = [s[0] for s in data["samples"]]
        data["h"] = [s[1] for s in data["samples"]]
        _curve = data
    return _curve


def moon_phases() -> list[tuple[str, datetime]]:
    data = json.loads((ROOT / "data" / "charts" / "chart_data.json").read_text(encoding="utf-8"))
    return [(p["phase"], datetime.fromisoformat(p["time"])) for p in data["moon_phases_2019"]]


def to_min(dt: datetime) -> float:
    return (dt - EPOCH).total_seconds() / 60.0


def from_min(m: float) -> datetime:
    return EPOCH + timedelta(minutes=round(m))


def height_at(m: float) -> float:
    c = curve()
    i = bisect.bisect_left(c["t"], m)
    if i <= 0 or i >= len(c["t"]):
        raise ValueError("time outside the tide calendar")
    t0, t1 = c["t"][i - 1], c["t"][i]
    h0, h1 = c["h"][i - 1], c["h"][i]
    return h0 + (h1 - h0) * (m - t0) / (t1 - t0)


def coverage() -> tuple[datetime, datetime]:
    c = curve()
    return from_min(c["t"][0]), from_min(c["t"][-1])


def next_extremum(m: float, kind: str) -> dict:
    for e in curve()["extrema"]:
        if e["type"] == kind and e["t"] > m:
            return e
    raise ValueError(f"no {kind} after {from_min(m)}")


def tide_age(dt: datetime, spring_delay_h: float) -> dict:
    shifted = dt - timedelta(hours=spring_delay_h)
    phases = moon_phases()
    d_spring = min(abs((shifted - t).total_seconds()) / 86400 for p, t in phases if p in ("Neumond", "Vollmond"))
    d_neap = min(abs((shifted - t).total_seconds()) / 86400 for p, t in phases if p in ("1. Viertel", "letztes Viertel"))
    if d_spring <= SPRING_NEAP_WINDOW_DAYS:
        label = "Springzeit"
    elif d_neap <= SPRING_NEAP_WINDOW_DAYS:
        label = "Nippzeit"
    else:
        label = "Mittzeit"
    return {"label": label, "days_from_spring": d_spring, "days_from_neap": d_neap}


def entry_time(m: float, required: float, horizon_min: float = 3 * 24 * 60) -> float | None:
    c = curve()
    i = bisect.bisect_left(c["t"], m)
    if height_at(m) >= required:
        return m
    for j in range(i, len(c["t"]) - 1):
        if c["t"][j] > m + horizon_min:
            return None
        h0, h1 = c["h"][j], c["h"][j + 1]
        if h0 < required <= h1:
            t0, t1 = c["t"][j], c["t"][j + 1]
            return t0 + (t1 - t0) * (required - h0) / (h1 - h0)
    return None


def solve_tide(task: dict) -> dict:
    dt = datetime.fromisoformat(task["datetime"])
    m = to_min(dt)
    hw = next_extremum(m, "HW")
    lw = next_extremum(m, "LW")
    required = task["draft"] + task["safety"] - task["chart_depth"]
    entry = entry_time(m, required - HEIGHT_EPS_M)
    return {
        "tide_age": tide_age(dt, task["spring_delay_h"]),
        "next_hw": from_min(hw["t"]),
        "next_lw": from_min(lw["t"]),
        "hw_height": hw["h"],
        "lw_height": lw["h"],
        "required_height": required,
        "entry_from": from_min(entry) if entry is not None else None,
    }
