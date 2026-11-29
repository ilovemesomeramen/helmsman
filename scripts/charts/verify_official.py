"""Solve the 20 official chart-work sets and compare with the official answers.

    uv run scripts/charts/verify_official.py [--no-interpolate] [--detail]

Prints, per answer type, the residuals (computed − official). These residuals
are what the grading tolerances in data/charts/chart_blueprint.json are based on.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nav  # noqa: E402
import tides  # noqa: E402
from datetime import datetime  # noqa: E402


def residuals(interpolate: bool) -> dict[str, list[tuple[str, float]]]:
    sets = nav.load_json("data/charts/official_sets.json")["sets"]
    res: dict[str, list[tuple[str, float]]] = defaultdict(list)

    def ang(key, sid, calc, off):
        res[key].append((sid, nav.angle_diff(calc, off)))

    def lin(key, sid, calc, off):
        res[key].append((sid, calc - off))

    def pos(key, sid, calc, off):
        res[key].append((sid, nav.course_distance(calc, off)[1]))

    for s in sets:
        sid = s["id"]
        t, a = s["task1"], s["task1"]["answers"]
        r = nav.solve_task1(t, interpolate)
        ang("1.01 rwK", sid, r["rwK"], a["rwK"])
        ang("1.02 MgK", sid, r["MgK"], a["MgK"])
        pos("1.03 Loggeort [nm]", sid, r["logge_pos"], a["logge_pos"])
        lin("1.04 Logstand [nm]", sid, r["logge_log"], a["logge_log"])
        lin("1.05 Distanz [nm]", sid, r["dist_to_wpt"], a["dist_to_wpt"])
        lin("1.06 ETE [min]", sid, r["ete_min"], a["ete_min"])
        lin("1.07 ETA [min]", sid, r["eta"], a["eta"])

        t, a = s["task2"], s["task2"]["answers"]
        r = nav.solve_task2(t, interpolate)
        pos("2.08 Ob2 [nm]", sid, r["fix_pos"], a["fix_pos"])
        ang("2.09 rwK", sid, r["rwK"], a["rwK"])
        res["2.11 cocked hat size [nm]"].append((sid, r["cocked_hat"]["max_side_nm"]))

        t, a = s["task3"], s["task3"]["answers"]
        r = nav.solve_task3(t, interpolate)
        ang("3.13 KdW", sid, r["KdW"], a["KdW"])
        lin("3.14 Abl", sid, r["deviation"], a["deviation"])
        res["3.14 transit baseline [nm]"].append((sid, r["transit_baseline_nm"]))

        t, a = s["task4"], s["task4"]["answers"]
        r = nav.solve_task4(t, interpolate)
        ang("4.15 Strom dir", sid, r["current"]["dir"], a["current"]["dir"])
        lin("4.15 Strom kn", sid, r["current"]["kn"], a["current"]["kn"])
        ang("4.16 KüG", sid, r["KueG"], a["KueG"])

        t, a = s["task5_sail"], s["task5_sail"]["answers"]
        r = nav.solve_task5(t, interpolate)
        ang("5.17 sch. Wind dir", sid, r["apparent_wind"]["dir"], a["apparent_wind"]["dir"])
        lin("5.17 sch. Wind kn", sid, r["apparent_wind"]["kn"], a["apparent_wind"]["kn"])
        ang("5.18 KdW nach Wende", sid, r["KdW_after_tack"], a["KdW_after_tack"])
        lin("5.19 ETE [min]", sid, r["ete_min"], a["ete_min"])
        lin("5.19 ETA [min]", sid, r["eta"], a["eta"])
        lin("5.20 Logstand [nm]", sid, r["log_at_target"], a["log_at_target"])
        g, a = s["tide"], s["tide"]["answers"]
        r = tides.solve_tide(g)
        res["G1 Alter (1=match)"].append((sid, float(r["tide_age"]["label"] == a["tide_age"])))
        for key, ours, off in (("G2 HW Zeit [min]", r["next_hw"], a["next_hw"]),
                               ("G2 NW Zeit [min]", r["next_lw"], a["next_lw"]),
                               ("G4 Einfahrt [min]", r["entry_from"], a["entry_from"])):
            res[key].append((sid, (ours - datetime.fromisoformat(off)).total_seconds() / 60 if ours else 9999))
        lin("G3 HW Höhe [m]", sid, round(r["hw_height"], 1), a["hw_height"])
        lin("G3 NW Höhe [m]", sid, round(r["lw_height"], 1), a["lw_height"])
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-interpolate", action="store_true")
    ap.add_argument("--detail", action="store_true")
    args = ap.parse_args()
    res = residuals(not args.no_interpolate)
    print(f"{'answer':28} {'max|d|':>8} {'median|d|':>10}   worst")
    for key, vals in res.items():
        absv = [abs(v) for _, v in vals]
        worst = max(vals, key=lambda x: abs(x[1]))
        print(f"{key:28} {max(absv):8.2f} {statistics.median(absv):10.2f}   {worst[0]} ({worst[1]:+.2f})")
        if args.detail:
            print("    " + "  ".join(f"{sid[2:]}:{v:+.1f}" for sid, v in vals))


if __name__ == "__main__":
    main()
