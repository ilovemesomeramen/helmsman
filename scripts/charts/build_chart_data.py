"""Collect the fixed reference data of the FB2 chart work into one file.

    uv run scripts/charts/build_chart_data.py      (after parse_official.py)

Writes data/charts/chart_data.json with
  * deviation table (Steuertabelle), parsed from sources/kartenarbeit/oesv_deviationstabelle_0.pdf
  * moon phases 2019 (UT) around the tide calendar month, transcribed from the
    Arbeitsblätter page 2 (the table there is an image, not text)
  * landmarks (lights / marks) with positions, as used in the 20 official sets
  * light characteristics + descriptions, as given in the official answers
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "sources" / "kartenarbeit"
OUT = ROOT / "data" / "charts" / "chart_data.json"

# Transcribed from "Mondphasen 2019, Uhrzeiten (UT)" (Arbeitsblätter KA FB2, p.2).
MOON_PHASES_2019 = [
    ("Neumond", "2019-04-05T08:50"), ("1. Viertel", "2019-04-12T19:05"),
    ("Vollmond", "2019-04-19T11:12"), ("letztes Viertel", "2019-04-26T22:18"),
    ("Neumond", "2019-05-04T22:45"), ("1. Viertel", "2019-05-12T01:12"),
    ("Vollmond", "2019-05-18T21:11"), ("letztes Viertel", "2019-05-26T16:33"),
    ("Neumond", "2019-06-03T10:02"), ("1. Viertel", "2019-06-10T05:59"),
    ("Vollmond", "2019-06-17T08:30"), ("letztes Viertel", "2019-06-25T09:46"),
]


def fail(msg: str):
    sys.exit(f"BUILD FAILED: {msg}")


def deviation_table() -> dict:
    text = pymupdf.open(SRC / "oesv_deviationstabelle_0.pdf")[0].get_text(sort=True)
    rows = re.findall(r"^\s*(\d{3})\s+([+\-–])\s*(\d+)\s+(\d{3})\s+([+\-–])\s*(\d+)", text, re.M)
    if len(rows) != 37:
        fail(f"deviation table: expected 37 rows, got {len(rows)}")
    by_mgk, by_mwk = {}, {}
    for a, sa, va, b, sb, vb in rows:
        by_mgk[int(a)] = int(va) * (1 if sa == "+" else -1)
        by_mwk[int(b)] = int(vb) * (1 if sb == "+" else -1)
    return {"by_MgK": by_mgk, "by_mwK": by_mwk}


def main() -> None:
    sets = json.loads((ROOT / "data" / "charts" / "official_sets.json").read_text(encoding="utf-8"))["sets"]

    positions: dict[str, set] = defaultdict(set)
    used_in: dict[str, set] = defaultdict(set)
    lights: dict[str, dict] = {}

    def canon(name: str) -> str:
        # The sheets spell one light both "Lf Südl Ciovo" and "Lf südl Ciovo".
        return name.replace("Lf südl ", "Lf Südl ")

    def add(mark: dict, sid: str, role: str):
        mark = {**mark, "name": canon(mark["name"])}
        positions[mark["name"]].add((round(mark["lat"], 5), round(mark["lon"], 5), mark["text"]))
        used_in[mark["name"]].add(role)

    for s in sets:
        for m in s["task2"]["fix_bearings"]:
            add(m, s["id"], "bearing")
        for m in s["task2"]["three_bearings"]:
            add(m, s["id"], "bearing")
        for m in s["task3"]["transit"]:
            add(m, s["id"], "transit")
        light = s["task2"]["answers"]["light"]
        add(light, s["id"], "described")
        lights.setdefault(light["name"], {"characteristic": light["characteristic"],
                                          "description": light["description"], "sets": []})
        lights[light["name"]]["sets"].append(s["id"])
        if lights[light["name"]]["characteristic"] != light["characteristic"]:
            fail(f"conflicting characteristic for {light['name']}")

    landmarks = []
    for name in sorted(positions):
        ps = positions[name]
        if len(ps) != 1:
            fail(f"landmark {name} has conflicting positions {ps}")
        lat, lon, text = next(iter(ps))
        landmarks.append({"name": name, "lat": lat, "lon": lon, "text": text,
                          "roles": sorted(used_in[name]),
                          "light": lights.get(name, {}).get("characteristic")})

    all_pos = [(m["lat"], m["lon"]) for m in landmarks]
    for s in sets:
        for k in ("task1", "task3", "task4", "task5_sail"):
            all_pos.append((s[k]["start"]["lat"], s[k]["start"]["lon"]))
    data = {
        "meta": {"generated_by": "scripts/charts/build_chart_data.py"},
        "chart": {
            "name": "Kroatische Seekarte MK 16 Rogoznica – Split (OeSV Prüfungskarte)",
            "note": "All chart work is drawn on this paper chart; it is not part of this repository.",
            "extent_used": {"lat_min": min(p[0] for p in all_pos), "lat_max": max(p[0] for p in all_pos),
                            "lon_min": min(p[1] for p in all_pos), "lon_max": max(p[1] for p in all_pos)},
        },
        "deviation_table": deviation_table(),
        "moon_phases_2019": [{"phase": p, "time": t} for p, t in MOON_PHASES_2019],
        "moon_phases_note": "Times in UT as printed on the OeSV sheet. Transcribed by hand from an image (Apr-Jun only).",
        "tide_calendar": {"name": "Punta Verde Mai 2019", "datum": "Kartennull = Bezugsniveau",
                          "note": "Fictional practice port; graphic tide curve digitized in tide_curve.json."},
        "landmarks": landmarks,
        "lights": [{"name": k, **v} for k, v in sorted(lights.items())],
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(landmarks)} landmarks, {len(lights)} described lights -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
