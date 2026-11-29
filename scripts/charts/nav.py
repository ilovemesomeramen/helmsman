"""Navigation math for the FB2 chart-work tasks (standard library only).

Conventions (verified against the 20 official OeSV answer keys by
scripts/charts/verify_official.py):

* Positions are decimal degrees; the chart is a Mercator chart, so courses and
  distances are rhumb lines, computed with the local flat-earth approximation
  (east = Δlon·cos(mid-lat)), which is exact to far better than chart
  precision over the ~30 nm of the exam chart.
* Mw (Missweisung, variation) is + for E, − for W. Abl (Ablenkung,
  deviation) is + for E, − for W.
      rwK = mwK + Mw        mwK = MgK + Abl
* Deviation comes from the OeSV Steuertabelle, which has a column by MgK
  (used for MgK -> rwK) and a column by mwK (used for rwK -> MgK).
* Hand-bearing compass (HP) bearings are magnetic: true bearing = HP + Mw.
* Leeway (Abdrift / Beschickung für Wind) pushes the boat away from the wind:
  wind from starboard -> KdW = rwK − leeway; wind from port -> KdW = rwK + leeway.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def _load_deviation() -> tuple[dict[int, int], dict[int, int]]:
    """Steuertabelle (OeSV Deviationstabelle FB2): heading -> deviation in degrees."""
    d = json.loads((ROOT / "data" / "charts" / "chart_data.json").read_text(encoding="utf-8"))["deviation_table"]
    return ({int(k): v for k, v in d["by_MgK"].items()}, {int(k): v for k, v in d["by_mwK"].items()})


DEV_BY_MGK, DEV_BY_MWK = _load_deviation()

COMPASS_POINTS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
                  "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]


# --------------------------------------------------------------------------- angles

def norm360(a: float) -> float:
    a = a % 360.0
    return 0.0 if abs(a - 360.0) < 1e-9 else a


def angle_diff(a: float, b: float) -> float:
    """Signed smallest difference a − b in (−180, 180]."""
    d = (a - b + 180.0) % 360.0 - 180.0
    return 180.0 if d == -180.0 else d


def deviation(table: dict[int, int], heading: float, interpolate: bool = True) -> float:
    h = norm360(heading)
    lo = int(h // 10) * 10
    hi = lo + 10
    if not interpolate:
        return float(table[int(round(h / 10.0)) * 10])
    f = (h - lo) / 10.0
    return table[lo] + f * (table[hi] - table[lo])


def mgk_to_rwk(mgk: float, mw: float, interpolate: bool = True) -> float:
    return norm360(mgk + deviation(DEV_BY_MGK, mgk, interpolate) + mw)


def rwk_to_mgk(rwk: float, mw: float, interpolate: bool = True) -> float:
    mwk = norm360(rwk - mw)
    return norm360(mwk - deviation(DEV_BY_MWK, mwk, interpolate))


# --------------------------------------------------------------------------- positions

def _xy(lat0: float, lat: float, lon: float, lon0: float) -> tuple[float, float]:
    return ((lon - lon0) * 60.0 * math.cos(math.radians(lat0)), (lat - lat0) * 60.0)


def course_distance(a: dict, b: dict) -> tuple[float, float]:
    """Rhumb-line course (°true) and distance (nm) from a to b."""
    mid = (a["lat"] + b["lat"]) / 2
    dx = (b["lon"] - a["lon"]) * 60.0 * math.cos(math.radians(mid))
    dy = (b["lat"] - a["lat"]) * 60.0
    return norm360(math.degrees(math.atan2(dx, dy))), math.hypot(dx, dy)


def move(p: dict, course: float, dist: float) -> dict:
    dy = dist * math.cos(math.radians(course))
    dx = dist * math.sin(math.radians(course))
    lat = p["lat"] + dy / 60.0
    mid = (p["lat"] + lat) / 2
    return {"lat": lat, "lon": p["lon"] + dx / (60.0 * math.cos(math.radians(mid)))}


def vec(course: float, length: float) -> tuple[float, float]:
    return (length * math.sin(math.radians(course)), length * math.cos(math.radians(course)))


def vec_polar(v: tuple[float, float]) -> tuple[float, float]:
    return norm360(math.degrees(math.atan2(v[0], v[1]))), math.hypot(*v)


def intersect(p1: dict, brg1: float, p2: dict, brg2: float) -> dict | None:
    """Intersection of two lines through p1/p2 with true directions brg1/brg2."""
    lat0, lon0 = p1["lat"], p1["lon"]
    x1, y1 = 0.0, 0.0
    x2, y2 = _xy(lat0, p2["lat"], p2["lon"], lon0)
    d1, d2 = vec(brg1, 1.0), vec(brg2, 1.0)
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-9:
        return None
    t = ((x2 - x1) * d2[1] - (y2 - y1) * d2[0]) / den
    x, y = x1 + t * d1[0], y1 + t * d1[1]
    lat = lat0 + y / 60.0
    return {"lat": lat, "lon": lon0 + x / (60.0 * math.cos(math.radians(lat0)))}


def fix_from_bearings(marks: list[dict], mw: float) -> dict:
    """Position from two hand-bearing-compass bearings to known marks.
    The ship lies on the line through each mark in direction (bearing + 180)."""
    (a, b) = marks[:2]
    return intersect(a, norm360(a["bearing"] + mw + 180), b, norm360(b["bearing"] + mw + 180))


def cocked_hat(marks: list[dict], mw: float) -> dict:
    """Three-bearing fix: corners of the error triangle and its size."""
    lines = [(m, norm360(m["bearing"] + mw + 180)) for m in marks]
    pts = []
    for i in range(3):
        for j in range(i + 1, 3):
            pts.append(intersect(lines[i][0], lines[i][1], lines[j][0], lines[j][1]))
    sides = [course_distance(pts[i], pts[j])[1] for i, j in ((0, 1), (1, 2), (0, 2))]
    centroid = {"lat": sum(p["lat"] for p in pts) / 3, "lon": sum(p["lon"] for p in pts) / 3}
    return {"corners": pts, "max_side_nm": max(sides), "centroid": centroid}


def kdw_from_rwk(rwk: float, wind_from: float, leeway: float) -> float:
    rel = angle_diff(wind_from, rwk)          # >0: wind from starboard
    return norm360(rwk - leeway if rel > 0 else rwk + leeway)


# --------------------------------------------------------------------------- formatting

def fmt_pos(p: dict) -> str:
    lat_d = int(p["lat"]); lat_m = round((p["lat"] - lat_d) * 60, 1)
    lon_d = int(p["lon"]); lon_m = round((p["lon"] - lon_d) * 60, 1)
    if lat_m >= 60: lat_d, lat_m = lat_d + 1, 0.0
    if lon_m >= 60: lon_d, lon_m = lon_d + 1, 0.0
    return f"{lat_d:02d}°{lat_m:04.1f}' N / {lon_d:03d}°{lon_m:04.1f}' E".replace(".", ",")


def round_pos(p: dict) -> dict:
    """Round to 0.1' as printed on the sheets."""
    def r(v):
        d = int(v)
        return d + round((v - d) * 60, 1) / 60
    return {"lat": r(p["lat"]), "lon": r(p["lon"])}


def fmt_hm(minutes: float) -> str:
    m = int(round(minutes)) % (24 * 60)
    return f"{m // 60:02d}:{m % 60:02d}"


def fmt_duration(minutes: float) -> str:
    m = int(round(minutes))
    return f"{m // 60} h {m % 60} min"


def fmt_deg(a: float, step: float = 0.5) -> str:
    v = norm360(round(a / step) * step)
    s = f"{v:05.1f}" if v % 1 else f"{int(v):03d}"
    return s.replace(".", ",") + "°"


# --------------------------------------------------------------------------- task solvers

def solve_task1(t: dict, interpolate: bool = True) -> dict:
    rwk, dist = course_distance(t["start"], t["waypoint"])
    dt_h = (t["logge_time"] - t["start_time"]) / 60.0
    run = t["speed"] * dt_h
    ete = dist / t["speed"] * 60.0
    return {
        "rwK": rwk,
        "MgK": rwk_to_mgk(rwk, t["mw"], interpolate),
        "logge_pos": move(t["start"], rwk, run),
        "logge_log": t["start_log"] + run,
        "dist_to_wpt": dist - run,
        "ete_min": ete,
        "eta": t["start_time"] + ete,
    }


def solve_task2(t: dict, interpolate: bool = True) -> dict:
    fix = fix_from_bearings(t["fix_bearings"], t["mw"])
    return {
        "fix_pos": fix,
        "rwK": mgk_to_rwk(t["MgK"], t["mw"], interpolate),
        "cocked_hat": cocked_hat(t["three_bearings"], t["mw"]),
    }


def transit_direction(marks: list[dict], approx_heading: float) -> float:
    """Direction of travel along the transit line, towards both marks."""
    b, _ = course_distance(marks[0], marks[1])
    cands = [b, norm360(b + 180)]
    return min(cands, key=lambda c: abs(angle_diff(c, approx_heading)))


def solve_task3(t: dict, interpolate: bool = True) -> dict:
    rwk = mgk_to_rwk(t["MgK"], t["mw"], interpolate)
    line = transit_direction(t["transit"], t["transit_MgK"] + t["mw"])
    return {
        "KdW": kdw_from_rwk(rwk, t["wind_from"], t["leeway"]),
        "deviation": angle_diff(line - t["mw"], t["transit_MgK"]),
        "transit_line": line,
        "transit_baseline_nm": course_distance(t["transit"][0], t["transit"][1])[1],
    }


def solve_task4(t: dict, interpolate: bool = True) -> dict:
    rwk = mgk_to_rwk(t["MgK"], t["mw"], interpolate)
    dt_h = (t["obs_time"] - t["start_time"]) / 60.0
    dr = move(t["start"], rwk, t["speed"] * dt_h)          # Koppelort without current
    set_dir, drift = course_distance(dr, t["obs_pos"])
    rwk2 = mgk_to_rwk(t["new_MgK"], t["mw"], interpolate)
    w = vec(rwk2, t["speed"])
    c = vec(t["current"]["dir"], t["current"]["kn"])
    kueg, fueg = vec_polar((w[0] + c[0], w[1] + c[1]))
    return {
        "current": {"dir": set_dir, "kn": drift / dt_h},
        "KueG": kueg,
        "FueG": fueg,
        "dead_reckoning": dr,
    }


def solve_task5(t: dict, interpolate: bool = True) -> dict:
    rwk1 = mgk_to_rwk(t["MgK"], t["mw"], interpolate)
    kdw1 = kdw_from_rwk(rwk1, t["wind_from"], t["leeway"])
    # Apparent wind: true wind vector minus the boat's motion through the water (along KdW).
    tw = vec(norm360(t["wind_from"] + 180), t["wind_kn"])      # direction the true wind blows to
    bv = vec(kdw1, t["speed"])
    aw_to, aw_kn = vec_polar((tw[0] - bv[0], tw[1] - bv[1]))
    # Tack: the heading is mirrored about the true wind direction.
    rwk2 = norm360(2 * t["wind_from"] - rwk1)
    kdw2 = kdw_from_rwk(rwk2, t["wind_from"], t["leeway"])
    # Beat to the target: decompose the target vector into the two tack directions.
    course, dist_direct = course_distance(t["start"], t["waypoint"])
    tx, ty = vec(course, dist_direct)
    u1, u2 = vec(kdw1, 1.0), vec(kdw2, 1.0)
    den = u1[0] * u2[1] - u1[1] * u2[0]
    a = (tx * u2[1] - ty * u2[0]) / den
    b = (u1[0] * ty - u1[1] * tx) / den
    dist = abs(a) + abs(b)
    ete = dist / t["speed"] * 60.0
    return {
        "apparent_wind": {"dir": norm360(aw_to + 180), "kn": aw_kn},
        "KdW_after_tack": kdw2,
        "rwK_after_tack": rwk2,
        "legs_nm": [a, b],
        "ete_min": ete,
        "eta": t["start_time"] + ete,
        "log_at_target": t["start_log"] + dist,
    }


SOLVERS = {"task1": solve_task1, "task2": solve_task2, "task3": solve_task3,
           "task4": solve_task4, "task5_sail": solve_task5}


def load_json(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))
