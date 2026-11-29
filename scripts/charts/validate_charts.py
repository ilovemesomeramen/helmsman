"""Checks for the chart-work / tide data and generator.

    uv run scripts/charts/validate_charts.py [--runs 200]

1. Official sets: the solver's answers, graded against the official answer
   keys with the blueprint tolerances, must all be accepted (otherwise the
   tolerances would reject correct work).
2. Official exams: a perfect answer sheet passes, an empty one fails.
3. Generated exams (many seeds, every profile): build without error, all
   positions on water, every leg clear of land, answer key self-consistent,
   grading of the perfect sheet = 100 %, deliberately wrong answers rejected.
"""

from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chart_exam as ce  # noqa: E402
import coastline  # noqa: E402
import nav  # noqa: E402

errors: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


def solver_vs_official() -> None:
    """Grade the solver's own answers against each official exam."""
    sets = ce._load("official_sets.json")["sets"]
    for s in sets:
        exam = ce.official_chart_exam(s["id"])
        sc = exam["scenario"]
        mine = ce.generate_answers_for(sc)
        sheet = ce._assemble(ce._profile(exam["profile"]), sc, mine, {"source": "solver"})
        given = ce.answer_key(sheet)
        res = ce.grade_chart_exam(exam, given)
        for part in res["parts"].values():
            for q in part["questions"]:
                known = {(i["set"], i["question"]) for i in ce.BLUEPRINT.get("official_known_issues", [])}
                if not q["correct"] and (s["id"], q["id"]) not in known:
                    err(f"{s['id']} {q['id']}: solver {q['given']} not accepted vs official {q['expected']}")
    print(f"official sets: solver answers checked against {len(sets)} official keys")


def official_perfect_and_empty() -> None:
    for sid in ("KA201", "KA210", "KA220"):
        exam = ce.official_chart_exam(sid)
        if not ce.grade_chart_exam(exam, ce.answer_key(exam))["passed"]:
            err(f"{sid}: perfect sheet does not pass")
        if ce.grade_chart_exam(exam, {})["passed"]:
            err(f"{sid}: empty sheet passes")


def tide_curve_shape() -> None:
    """Invariants of the digitized curve (artifacts at strip joins etc.)."""
    import tides
    c = tides.curve()
    s, ex = c["samples"], c["extrema"]
    for i in range(len(ex) - 1):
        if ex[i]["type"] == ex[i + 1]["type"]:
            err(f"tide curve: two {ex[i]['type']} in a row at {tides.from_min(ex[i]['t'])} / {tides.from_min(ex[i + 1]['t'])}")
        gap_h = (ex[i + 1]["t"] - ex[i]["t"]) / 60
        if not 4.0 <= gap_h <= 9.0:
            err(f"tide curve: HW/LW spacing {gap_h:.1f} h at {tides.from_min(ex[i]['t'])}")
    for (t0, h0), (t1, h1) in zip(s, s[1:]):
        if t1 - t0 > 30:
            err(f"tide curve: gap of {t1 - t0:.0f} min at {tides.from_min(t0)}")
        if abs(h1 - h0) / (t1 - t0) > 0.012:               # 0.72 m/h, far above any real slope here
            err(f"tide curve: jump {h0:.2f} -> {h1:.2f} m at {tides.from_min(t0)}")
    if abs(sum(e["type"] == "HW" for e in ex) - sum(e["type"] == "LW" for e in ex)) > 1:
        err("tide curve: HW and LW counts differ by more than one")
    print(f"tide curve: {len(s)} samples, {len(ex)} extrema, shape checks done")


def printed_roundtrip(exam: dict, where: str) -> None:
    """Every printed value must be exactly the value the solver used."""
    for part in exam["parts"]:
        for task in part["tasks"]:
            for it in task["given"]:
                v, disp = it.get("value"), it["display"]
                if v is None or not disp:
                    continue
                if isinstance(v, dict) and "lat" in v:
                    back = ce._parse_pos(disp)
                    if nav.course_distance(back, v)[1] > 0.001:          # stored to 6 decimals; a print error would be >= 0.1 nm
                        err(f"{where}: printed {disp!r} != used position")
                elif isinstance(v, (int, float)) and it["label"] in ("Fahrt", "Logstand", "Abdrift", "Kurs",
                                                                     "Kompasskurs", "Tiefgang der Jacht",
                                                                     "Sicherheitsabstand unter Kiel", "Kartentiefe"):
                    num = float(disp.split()[0].replace(",", ".").replace("°", ""))
                    if abs(num - v) > 1e-9:
                        err(f"{where}: printed {disp!r} != used {v}")
                elif it["label"] == "Uhrzeit" and nav.fmt_hm(v) != disp:
                    err(f"{where}: printed time {disp!r} != used {v}")
                if "bearing_hp" in it and f"{int(it['bearing_hp']) % 360:03d}°" not in disp:
                    err(f"{where}: printed bearing differs from used {it['bearing_hp']}")


def perturb(spec: dict):
    """A clearly wrong answer for a spec (outside tolerance)."""
    t = spec["type"]
    if t == "angle": return spec["value"] + spec["tol"] + 5
    if t == "position": return {"lat": spec["lat"] + 0.02, "lon": spec["lon"]}
    if t == "number": return spec["value"] + spec["tol"] + 0.5
    if t == "duration": return spec["minutes"] + spec["tol"] + 10
    if t == "clock": return spec["minutes"] + spec["tol"] + 10
    if t == "vector": return {"dir": spec["dir"] + spec["tol_dir"] + 10, "speed": spec["speed"]}
    if t == "datetime":
        from datetime import datetime, timedelta
        return (datetime.fromisoformat(spec["value"]) + timedelta(minutes=spec["tol"] + 30)).isoformat()
    if t == "choice": return next(o for o in spec["options"] if o != spec["value"])
    if t == "compound":
        k0 = next(iter(spec["parts"]))
        return {k: (perturb(v) if k == k0 else ce.answer_key({"parts": [{"tasks": [{"questions": [{"id": "x", "answer": v}]}]}]})["x"])
                for k, v in spec["parts"].items()}
    if t == "self": return False


def generated(runs: int) -> None:
    stats = Counter()
    t0 = time.time()
    for profile in ce.BLUEPRINT["profiles"]:
        for seed in range(runs):
            try:
                exam = ce.generate_chart_exam(profile["id"], seed)
            except Exception as e:  # noqa: BLE001
                err(f"{profile['id']} seed {seed}: {type(e).__name__}: {e}")
                continue
            stats[profile["id"]] += 1
            sc = exam["scenario"]
            pts = []
            if "task1" in sc: pts += [sc["task1"]["start"], sc["task1"]["waypoint"]]
            if "task3" in sc: pts += [sc["task3"]["start"]]
            if "task4" in sc: pts += [sc["task4"]["start"], sc["task4"]["obs_pos"]]
            if "task5_sail" in sc: pts += [sc["task5_sail"]["start"], sc["task5_sail"]["waypoint"]]
            for p in pts:
                if not coastline.on_water(p):
                    err(f"{profile['id']} seed {seed}: position on land {nav.fmt_pos(p)}")
            if "task1" in sc and not coastline.leg_clear(sc["task1"]["start"], sc["task1"]["waypoint"]):
                err(f"{profile['id']} seed {seed}: task1 leg crosses land")
            # The answer key is solved from `scenario`; make sure that is exactly what is printed.
            printed_roundtrip(exam, f"{profile['id']} seed {seed}")
            key = ce.answer_key(exam)
            res = ce.grade_chart_exam(exam, key)
            if not res["passed"] or any(q["correct"] is False for p in res["parts"].values() for q in p["questions"]):
                err(f"{profile['id']} seed {seed}: perfect sheet not 100 %")
            specs = {q["id"]: q["answer"] for p in exam["parts"] for t in p["tasks"] for q in t["questions"]}
            for qid, spec in specs.items():
                if ce.check_answer(spec, perturb(spec)):
                    err(f"{profile['id']} seed {seed} {qid}: wrong answer accepted")
            if exam["scenario"].get("task3"):
                base = nav.course_distance(*sc["task3"]["transit"])[1]
                if base < ce.GEN["task3"]["transit_baseline_nm"][0] - 0.05:
                    err(f"{profile['id']} seed {seed}: transit baseline {base:.2f} nm too short")
    dt = time.time() - t0
    print(f"generated: {dict(stats)} in {dt:.1f} s ({dt / max(1, sum(stats.values())) * 1000:.0f} ms/exam)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=200)
    args = ap.parse_args()
    tide_curve_shape()
    solver_vs_official()
    official_perfect_and_empty()
    generated(args.runs)
    for e in errors[:60]:
        print("ERROR", e)
    print(f"{len(errors)} errors")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
