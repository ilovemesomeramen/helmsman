"""Digitize the official tide calendar "Punta Verde Mai 2019" (OeSV
Arbeitsblätter KA FB2, page 3) into a time series.

    uv run scripts/charts/digitize_tides.py

The page consists of a raster image holding only the blue tide curves, and
vector grid lines + text labels drawn on top. The grid gives the calibration:
4 strips of 8 days each (1.5.-8.5., 9.5.-16.5., 17.5.-24.5., 25.5.-1.6.),
vertical lines every 3 h, horizontal lines every 0.2 m from +1.0 m (top) to
-0.8 m (bottom). For every pixel column the centre of the blue curve is taken
and mapped through image -> page -> (time, height).

Writes data/charts/tide_curve.json:
  samples: [[minutes since 2019-05-01T00:00 (local), height in m], ...]
  extrema: high and low waters found in the samples
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
PDF = ROOT / "sources" / "kartenarbeit" / "oesv_ka_fb2_arbeitsblaetter_.pdf"
OUT = ROOT / "data" / "charts" / "tide_curve.json"

DAYS_PER_STRIP = 8
STRIP_FIRST_DAY = [0, 8, 16, 24]          # day offsets from 1 May (1.5., 9.5., 17.5., 25.5.)
GRID_TOP_M, GRID_STEP_M = 1.0, 0.2
AXIS_SKIP_PT = 1.2           # ~3.5 px


def fail(msg: str):
    sys.exit(f"DIGITIZE FAILED: {msg}")


def grid_lines(page) -> tuple[list[float], list[float]]:
    hs, vs = set(), set()
    for dr in page.get_drawings():
        if dr.get("color") != (0.0, 0.0, 0.0):
            continue
        for it in dr["items"]:
            if it[0] != "l":
                continue
            a, b = it[1], it[2]
            if abs(a.y - b.y) < 0.01 and abs(a.x - b.x) > 100:
                hs.add(round(a.y, 2))
            elif abs(a.x - b.x) < 0.01 and abs(a.y - b.y) > 50:
                vs.add(round(a.x, 2))
    return sorted(hs), sorted(vs)


def main() -> None:
    doc = pymupdf.open(PDF)
    page = doc[2]
    hs, vs = grid_lines(page)
    if len(hs) != 40:
        fail(f"expected 40 horizontal grid lines (4 strips x 10), got {len(hs)}")
    vs = [v for v in vs if v < 784.1]
    vs = sorted({round(v, 1) for v in vs})
    x0, x1 = vs[0], vs[-1]
    intervals = DAYS_PER_STRIP * 8                     # 3-hour intervals per strip
    pt_per_3h = (x1 - x0) / intervals
    strips = [hs[i * 10:(i + 1) * 10] for i in range(4)]

    infos = [i for i in page.get_image_info(xrefs=True) if i["width"] > 2000]
    if len(infos) != 1:
        fail("tide image not found")
    info = infos[0]
    bx0, by0, bx1, by1 = info["bbox"]
    pix = pymupdf.Pixmap(doc, info["xref"])
    if pix.n < 3:
        fail("unexpected pixmap format")
    W, H, n, samples = pix.width, pix.height, pix.n, pix.samples

    def is_blue(px: int, py: int) -> bool:
        o = (py * W + px) * n
        r, g, b = samples[o], samples[o + 1], samples[o + 2]
        return b > 150 and b - r > 45 and b - g > 20

    def page_x(px: float) -> float:
        return bx0 + (px + 0.5) / W * (bx1 - bx0)

    def page_y(py: float) -> float:
        return by0 + (py + 0.5) / H * (by1 - by0)

    def img_y(y: float) -> int:
        return int((y - by0) / (by1 - by0) * H)

    series: list[tuple[float, float]] = []
    for k, lines in enumerate(strips):
        step_pt = (lines[-1] - lines[0]) / 9
        top_y = lines[0]
        lo = (strips[k - 1][-1] + lines[0]) / 2 if k else lines[0] - 1.5 * step_pt
        hi = (lines[-1] + strips[k + 1][0]) / 2 if k < 3 else lines[-1] + 1.5 * step_pt
        r0, r1 = max(0, img_y(lo)), min(H - 1, img_y(hi))
        prev = None
        for px in range(W):
            x = page_x(px)
            # Skip the y-axis at the left edge of each strip: its top end is
            # picked up as curve pixels (fake 1.1 m readings at 00:00).
            if x < x0 + AXIS_SKIP_PT or x > x1:
                continue
            rows = [py for py in range(r0, r1 + 1) if is_blue(px, py)]
            if not rows:
                continue
            runs, cur = [], [rows[0]]
            for r in rows[1:]:
                if r == cur[-1] + 1:
                    cur.append(r)
                else:
                    runs.append(cur); cur = [r]
            runs.append(cur)
            if prev is None:
                run = max(runs, key=len)
            else:
                run = min(runs, key=lambda rr: abs((rr[0] + rr[-1]) / 2 - prev))
            centre = (run[0] + run[-1]) / 2
            prev = centre
            y = page_y(centre)
            height = GRID_TOP_M - (y - top_y) / step_pt * GRID_STEP_M
            minutes = (STRIP_FIRST_DAY[k] * 24 * 60) + (x - x0) / pt_per_3h * 180.0
            series.append((round(minutes, 1), round(height, 3)))

    series.sort()
    # Merge duplicates at strip joins and drop columns at the very edge of a strip.
    clean: list[tuple[float, float]] = []
    for t, h in series:
        if clean and t - clean[-1][0] < 1.0:
            continue
        clean.append((t, h))

    # --- calibration -------------------------------------------------------
    # 1) Heights: every high/low water of the original calendar is a multiple of
    #    0.1 m; the raw digitization reads them up to 0.012 m off (line width,
    #    anti-aliasing). Fit h_true = a*h_raw + b on the extrema snapped to 0.1 m.
    raw_ext = find_extrema(clean)
    xs = [e["h"] for e in raw_ext]
    ys = [round(x, 1) for x in xs]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    a = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)
    b = my - a * mx
    # 2) Times: the raw curve runs late by about one pixel. The offset is the
    #    median residual against the 40 HW/LW times of the official answer keys.
    sets_path = ROOT / "data" / "charts" / "official_sets.json"
    offsets = []
    if sets_path.exists():
        from datetime import datetime
        epoch = datetime(2019, 5, 1)
        for st in json.loads(sets_path.read_text(encoding="utf-8"))["sets"]:
            g = st["tide"]
            t0 = (datetime.fromisoformat(g["datetime"]) - epoch).total_seconds() / 60
            for kind, key in (("HW", "next_hw"), ("LW", "next_lw")):
                e = next(e for e in raw_ext if e["type"] == kind and e["t"] > t0)
                offsets.append((datetime.fromisoformat(g["answers"][key]) - epoch).total_seconds() / 60 - e["t"])
    offsets.sort()
    dt_off = offsets[len(offsets) // 2] if offsets else 0.0
    clean = [(round(t + dt_off, 1), round(a * h + b, 3)) for t, h in clean]
    extrema = find_extrema(clean)
    for e in extrema:
        e["h"] = round(e["h"], 2)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "meta": {
            "source": str(PDF.relative_to(ROOT)) + " (page 3: Punta Verde Mai 2019)",
            "epoch": "2019-05-01T00:00",
            "units": {"t": "minutes since epoch", "h": "metres above chart datum"},
            "resolution": {"minutes_per_px": round(180.0 / pt_per_3h * (bx1 - bx0) / W, 2),
                           "metres_per_px": round(GRID_STEP_M / ((strips[0][-1] - strips[0][0]) / 9) * (by1 - by0) / H, 4)},
            "calibration": {"height": {"a": round(a, 5), "b": round(b, 5),
                                       "method": "extrema snapped to 0.1 m"},
                            "time_offset_min": round(dt_off, 1),
                            "time_method": "median residual vs. 40 official HW/LW times"},
            "generated_by": "scripts/charts/digitize_tides.py",
        },
        "extrema": extrema,
        "samples": clean,
    }, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(clean)} samples, {sum(e['type'] == 'HW' for e in extrema)} HW / "
          f"{sum(e['type'] == 'LW' for e in extrema)} LW -> {OUT.relative_to(ROOT)}")


def find_extrema(s: list[tuple[float, float]], window_min: float = 120.0) -> list[dict]:
    """Local maxima/minima of the curve. The time of an extremum is the middle of
    the plateau of samples within 0.01 m of the extreme value (the curve is a few
    pixels thick and flat at its turning points)."""
    out = []
    n = len(s)
    j0 = 0
    for i in range(n):
        t, h = s[i]
        while s[j0][0] < t - window_min:
            j0 += 1
        j1 = i
        while j1 + 1 < n and s[j1 + 1][0] <= t + window_min:
            j1 += 1
        win = [v for _, v in s[j0:j1 + 1]]
        if j0 == 0 or j1 == n - 1:
            continue
        for kind, ext in (("HW", max(win)), ("LW", min(win))):
            if h == ext:
                plateau = [tt for tt, hh in s[j0:j1 + 1] if abs(hh - ext) <= 0.01]
                tm = (plateau[0] + plateau[-1]) / 2
                if out and out[-1]["type"] == kind and abs(out[-1]["t"] - tm) < window_min:
                    continue
                out.append({"type": kind, "t": round(tm, 1), "h": round(ext, 3)})
    return out


if __name__ == "__main__":
    main()
