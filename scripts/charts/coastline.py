"""Land/water tests for scenario generation (standard library only at runtime).

    uv run scripts/charts/coastline.py build     # OSM download -> data/charts/coastline.json
    uv run scripts/charts/coastline.py check     # all official positions/legs must be on water

Source: OpenStreetMap natural=coastline ways (© OpenStreetMap contributors,
ODbL), downloaded via Overpass into sources/osm/.

A point is on water if a straight line from it to a reference point known to
be on water crosses the coastline an even number of times. Open coastline
chains end outside the area of interest, so the parity test stays valid.
"""

from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "sources" / "osm" / "coastline_overpass_2026-11-29.json"
OUT = ROOT / "data" / "charts" / "coastline.json"

# Middle of the channel between Čiovo/Drvenik and Šolta (an official fix position).
WATER_REF = {"lat": 43.41, "lon": 16.096667}
SIMPLIFY_M = 15.0
# Official waypoints at harbour entrances sit on the OSM shoreline within the
# 0.1' coordinate precision of the sheets.
SHORE_TOLERANCE_NM = 0.1
CELL_DEG = 0.02

_db = None


# ------------------------------------------------------------------ geometry helpers

def _xy(lat: float, lon: float) -> tuple[float, float]:
    """Local plane in nautical miles (good enough over the exam chart)."""
    return lon * 60.0 * math.cos(math.radians(43.45)), lat * 60.0


def _cross(o, a, b) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _segments_intersect(p1, p2, q1, q2) -> bool:
    d1, d2 = _cross(q1, q2, p1), _cross(q1, q2, p2)
    d3, d4 = _cross(p1, p2, q1), _cross(p1, p2, q2)
    return (d1 > 0) != (d2 > 0) and (d3 > 0) != (d4 > 0)


def _point_seg_dist(p, a, b) -> float:
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _simplify(pts: list[tuple[float, float]], tol_nm: float) -> list[tuple[float, float]]:
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        best, idx = 0.0, None
        for k in range(i + 1, j):
            d = _point_seg_dist(pts[k], pts[i], pts[j])
            if d > best:
                best, idx = d, k
        if idx is not None and best > tol_nm:
            keep[idx] = True
            stack += [(i, idx), (idx, j)]
    return [p for p, k in zip(pts, keep) if k]


# ------------------------------------------------------------------ build

def build() -> None:
    raw = json.loads(RAW.read_text(encoding="utf-8"))
    tol = SIMPLIFY_M / 1852.0
    lines = []
    n_in = n_out = 0
    for way in raw["elements"]:
        pts = [_xy(g["lat"], g["lon"]) for g in way["geometry"]]
        n_in += len(pts)
        simp = _simplify(pts, tol)
        n_out += len(simp)
        cosl = math.cos(math.radians(43.45))
        lines.append([[round(y / 60.0, 6), round(x / (60.0 * cosl), 6)] for x, y in simp])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "meta": {"source": str(RAW.relative_to(ROOT)), "license": "© OpenStreetMap contributors, ODbL 1.0",
                 "simplified_m": SIMPLIFY_M, "points": n_out, "points_raw": n_in,
                 "water_reference": WATER_REF, "format": "lines of [lat, lon]"},
        "lines": lines,
    }, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(lines)} coastline ways, {n_in} -> {n_out} points -> {OUT.relative_to(ROOT)}")


# ------------------------------------------------------------------ runtime

def _load() -> dict:
    global _db
    if _db is None:
        data = json.loads(OUT.read_text(encoding="utf-8"))
        segs = []
        grid: dict[tuple[int, int], list[int]] = defaultdict(list)
        for line in data["lines"]:
            pts = [_xy(lat, lon) for lat, lon in line]
            for a, b in zip(pts, pts[1:]):
                idx = len(segs)
                segs.append((a, b))
                for cell in _cells(a, b):
                    grid[cell].append(idx)
        _db = {"segs": segs, "grid": grid}
    return _db


def _cell_of(p) -> tuple[int, int]:
    size = CELL_DEG * 60.0
    return int(math.floor(p[0] / size)), int(math.floor(p[1] / size))


def _cells(a, b):
    (x0, y0), (x1, y1) = _cell_of(a), _cell_of(b)
    for cx in range(min(x0, x1), max(x0, x1) + 1):
        for cy in range(min(y0, y1), max(y0, y1) + 1):
            yield (cx, cy)


def _candidates(a, b) -> set[int]:
    db = _load()
    out: set[int] = set()
    for c in _cells(a, b):
        out.update(db["grid"].get(c, ()))
    return out


def crossings(p: dict, q: dict) -> int:
    a, b = _xy(p["lat"], p["lon"]), _xy(q["lat"], q["lon"])
    segs = _load()["segs"]
    return sum(1 for i in _candidates(a, b) if _segments_intersect(a, b, *segs[i]))


def on_water(p: dict) -> bool:
    return crossings(p, WATER_REF) % 2 == 0


def leg_clear(p: dict, q: dict) -> bool:
    """True if the straight leg p->q does not touch the coastline."""
    return crossings(p, q) == 0


def distance_to_land(p: dict, radius_nm: float = 2.0) -> float:
    a = _xy(p["lat"], p["lon"])
    size = CELL_DEG * 60.0
    r = int(math.ceil(radius_nm / size))
    cx, cy = _cell_of(a)
    db = _load()
    best = radius_nm
    for dx in range(-r, r + 1):
        for dy in range(-r, r + 1):
            for i in db["grid"].get((cx + dx, cy + dy), ()):
                best = min(best, _point_seg_dist(a, *db["segs"][i]))
    return best


def leg_clearance(p: dict, q: dict, step_nm: float = 0.05) -> float:
    """Smallest distance to land along the leg (sampled)."""
    a, b = _xy(p["lat"], p["lon"]), _xy(q["lat"], q["lon"])
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    n = max(1, int(L / step_nm))
    cosl = math.cos(math.radians(43.45))
    best = 99.0
    for k in range(n + 1):
        x = a[0] + (b[0] - a[0]) * k / n
        y = a[1] + (b[1] - a[1]) * k / n
        best = min(best, distance_to_land({"lat": y / 60.0, "lon": x / (60.0 * cosl)}))
    return best


# ------------------------------------------------------------------ check against official sets

def check() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import nav  # noqa: E402
    sets = nav.load_json("data/charts/official_sets.json")["sets"]
    problems = 0
    clear_pts, clear_legs = [], []
    for s in sets:
        sid = s["id"]
        pts = {
            "1 start": s["task1"]["start"], "1 WPT": s["task1"]["waypoint"],
            "1 Loggeort": s["task1"]["answers"]["logge_pos"], "2 Ob2": s["task2"]["answers"]["fix_pos"],
            "3 WPT3": s["task3"]["start"], "4 WPT4": s["task4"]["start"], "4 Ob4": s["task4"]["obs_pos"],
            "5 Ob5": s["task5_sail"]["start"], "5 WPT5": s["task5_sail"]["waypoint"],
        }
        for name, p in pts.items():
            if on_water(p):
                clear_pts.append(distance_to_land(p))
            elif distance_to_land(p) <= SHORE_TOLERANCE_NM:
                print(f"shore {sid} {name} {nav.fmt_pos(p)} (within {SHORE_TOLERANCE_NM} nm of the coastline: OK)")
            else:
                problems += 1
                print(f"LAND  {sid} {name} {nav.fmt_pos(p)}")
        legs = {"1 start->WPT": (pts["1 start"], pts["1 WPT"]), "4 WPT4->Ob4": (pts["4 WPT4"], pts["4 Ob4"])}
        for name, (p, q) in legs.items():
            brg, d = nav.course_distance(p, q)
            inner_a = nav.move(p, brg, min(SHORE_TOLERANCE_NM, d / 4))
            inner_b = nav.move(p, brg, max(d - SHORE_TOLERANCE_NM, 3 * d / 4))
            if not leg_clear(inner_a, inner_b):
                problems += 1
                print(f"CROSS {sid} {name}")
            else:
                if not leg_clear(p, q):
                    print(f"shore {sid} {name}: touches the coastline only at an end point (OK)")
                clear_legs.append(leg_clearance(inner_a, inner_b))
    clear_pts.sort(); clear_legs.sort()
    print(f"positions clearly on water: {len(clear_pts)}; "
          f"min distance to land {clear_pts[0]:.2f} nm, 10th pct {clear_pts[len(clear_pts)//10]:.2f} nm")
    print(f"legs clear: {len(clear_legs)}; min clearance {clear_legs[0]:.2f} nm, "
          f"10th pct {clear_legs[len(clear_legs)//10]:.2f} nm")
    print(f"{problems} problems")
    return problems


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "build":
        build()
    else:
        sys.exit(1 if check() else 0)
