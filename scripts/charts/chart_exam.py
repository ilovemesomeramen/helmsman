"""Generate, export, print and grade FB2 Kartenarbeit + Gezeitenarbeit exams.

Standard library only (runtime), so a GUI/backend can import or port it.

    uv run scripts/charts/chart_exam.py generate [--profile ka_fb2_motor_segel] [--seed N] [--out x.json]
    uv run scripts/charts/chart_exam.py official KA201 [--profile ...] [--out x.json]
    uv run scripts/charts/chart_exam.py print x.json [--no-key]
    uv run scripts/charts/chart_exam.py grade x.json answers.json

Every chart exam uses the same five task templates as the 20 official OeSV
sets (same chart, same kinds of questions); a generated exam draws new
positions, landmarks, courses, times, wind, current and tide data. The answer
key is always computed by the solver from the values *as printed* (rounded),
never from the hidden values used to construct the scenario.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import coastline  # noqa: E402
import nav  # noqa: E402
import tides  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CHARTS = ROOT / "data" / "charts"


def _load(name: str) -> dict:
    return json.loads((CHARTS / name).read_text(encoding="utf-8"))


BLUEPRINT = _load("chart_blueprint.json")
CHART = _load("chart_data.json")
TOL = BLUEPRINT["tolerances"]
GEN = BLUEPRINT["generation"]
LIGHTS = {l["name"]: l for l in CHART["lights"]}
LANDMARKS = CHART["landmarks"]
EXTENT = CHART["chart"]["extent_used"]


class Retry(Exception):
    """Raised inside a generator step when a random draw violates a constraint."""


# =========================================================================== formatting

def f_num(v: float, nd: int = 1) -> str:
    return f"{v:.{nd}f}".replace(".", ",")


def f_mw(mw: float) -> str:
    return f"{abs(int(mw))}° {'E' if mw >= 0 else 'W'}"


def f_brg(v: float) -> str:
    return f"{int(round(v)) % 360:03d}°"


def f_dir_speed(d: float, kn: float) -> str:
    return f"{nav.fmt_deg(d)}/ {f_num(kn)} kn"


def f_dt(iso: str) -> str:
    d = datetime.fromisoformat(iso)
    return d.strftime("%d.%m.%y %H:%M")


def wind_text(deg: float) -> str:
    if abs(deg / 22.5 - round(deg / 22.5)) < 1e-9:
        return nav.COMPASS_POINTS[int(round(deg / 22.5)) % 16]
    return f_brg(deg)


def g(label: str, display: str, symbol: str | None = None, value=None) -> dict:
    item = {"label": label, "display": display}
    if symbol:
        item["symbol"] = symbol
    if value is not None:
        item["value"] = value
    return item


def gpos(label: str, symbol: str | None, p: dict) -> dict:
    return g(label, p.get("text") or nav.fmt_pos(p), symbol, {"lat": p["lat"], "lon": p["lon"]})


def with_text(p: dict) -> dict:
    p = nav.round_pos(p)
    return {"lat": round(p["lat"], 6), "lon": round(p["lon"], 6), "text": nav.fmt_pos(p)}


# =========================================================================== answer specs

def a_angle(v: float, tol: float) -> dict:
    return {"type": "angle", "value": round(v * 2) / 2 % 360, "tol": tol, "display": nav.fmt_deg(v)}


def a_pos(p: dict, tol: float) -> dict:
    p = nav.round_pos(p)
    return {"type": "position", "lat": round(p["lat"], 6), "lon": round(p["lon"], 6), "tol_nm": tol,
            "display": nav.fmt_pos(p)}


def a_num(v: float, unit: str, tol: float, nd: int = 1) -> dict:
    return {"type": "number", "value": round(v, nd), "unit": unit, "tol": tol, "display": f"{f_num(v, nd)} {unit}"}


def a_duration(m: float, tol: float) -> dict:
    return {"type": "duration", "minutes": int(round(m)), "tol": tol, "display": nav.fmt_duration(m)}


def a_clock(m: float, tol: float) -> dict:
    return {"type": "clock", "minutes": int(round(m)) % 1440, "tol": tol, "display": nav.fmt_hm(m)}


def a_vector(d: float, kn: float, tol_d: float, tol_kn: float) -> dict:
    return {"type": "vector", "dir": round(d * 2) / 2 % 360, "speed": round(kn, 1), "tol_dir": tol_d,
            "tol_speed": tol_kn, "display": f_dir_speed(d, kn)}


def a_compound(parts: dict) -> dict:
    return {"type": "compound", "parts": parts, "display": "; ".join(p["display"] for p in parts.values())}


def a_self(reference: str) -> dict:
    return {"type": "self", "reference": reference, "display": reference}


def a_datetime(iso: str, tol: float) -> dict:
    return {"type": "datetime", "value": iso, "tol": tol, "display": f_dt(iso)}


def a_choice(v: str, options: list[str]) -> dict:
    return {"type": "choice", "value": v, "options": options, "display": v}


def q(qid: str, text: str, answer: dict, module: str, ref: str | None = None) -> dict:
    item = {"id": qid, "text": text, "module": module, "answer": answer}
    if ref:
        item["ref"] = ref
    return item


# =========================================================================== sheets

def sheet_task1(t: dict, a: dict) -> dict:
    return {
        "key": "task1", "title": "Aufgabe 1", "module": "motor",
        "given": [
            g("Missweisung", f_mw(t["mw"]), "Mw", t["mw"]),
            g("Startposition", ""),
            gpos("GPS-Position", "Ob1", t["start"]),
            g("Uhrzeit", nav.fmt_hm(t["start_time"]), value=t["start_time"]),
            g("Logstand", f"{f_num(t['start_log'], 0 if t['start_log'] % 1 == 0 else 1)} sm", value=t["start_log"]),
            g("Von dieser Position wird ein Kurs auf einen Wegpunkt abgesetzt.", ""),
            gpos("Wegpunkt", "WPT1", t["waypoint"]),
            g("Der Navigator rechnet mit einer Fahrt von", ""),
            g("Fahrt", f"{f_num(t['speed'])} kn", "FdW", t["speed"]),
            g("Zu einem späteren Zeitpunkt wird ein Loggeort bestimmt.", ""),
            g("Uhrzeit", nav.fmt_hm(t["logge_time"]), value=t["logge_time"]),
        ],
        "questions": [
            q("A1.01", "Kartenkurs (rwK) zum Wegpunkt?", a_angle(a["rwK"], TOL["course_deg"]), "motor", "WPT1"),
            q("A1.02", "Kompasskurs (MgK) zum Wegpunkt?", a_angle(a["MgK"], TOL["course_deg"]), "motor", "WPT1"),
            q("A1.03", "Koordinaten des Loggeorts?", a_pos(a["logge_pos"], TOL["position_nm"]), "motor",
              nav.fmt_hm(t["logge_time"])),
            q("A1.04", "Logstand am Loggeort?", a_num(a["logge_log"], "sm", TOL["log_nm"]), "motor",
              nav.fmt_hm(t["logge_time"])),
            q("A1.05", "Distanz vom Loggeort zum Wegpunkt?", a_num(a["dist_to_wpt"], "sm", TOL["distance_nm"]), "motor"),
            q("A1.06", "Erwartete Fahrtdauer ETE vom Ausgangsort zum Wegpunkt?", a_duration(a["ete_min"], TOL["time_min"]), "motor"),
            q("A1.07", "Erwartete Ankunftszeit ETA am Wegpunkt?", a_clock(a["eta"], TOL["time_min"]), "motor"),
        ],
    }


def _mark_given(m: dict, with_bearing: bool) -> dict:
    item = gpos(m["name"], None, m)
    if with_bearing:
        item["display"] += f"   Peilung (HP) {f_brg(m['bearing'])}"
        item["bearing_hp"] = m["bearing"]
    return item


def sheet_task2(t: dict, a: dict) -> dict:
    light = a["light"]
    hat = a.get("cocked_hat_nm")
    hat_txt = f" (größte Seite ca. {f_num(hat)} sm)" if hat else ""
    return {
        "key": "task2", "title": "Aufgabe 2", "module": "motor",
        "given": [
            g("Missweisung", f_mw(t["mw"]), "Mw", t["mw"]),
            g("Durch zwei Peilungen mit dem Handpeilkompass wird ein beobachteter Ort Ob2 ermittelt.", ""),
            *[_mark_given(m, True) for m in t["fix_bearings"]],
            g("Uhrzeit", nav.fmt_hm(t["fix_time"]), value=t["fix_time"]),
            g("Logstand", f"{f_num(t['fix_log'], 0 if t['fix_log'] % 1 == 0 else 1)} sm", value=t["fix_log"]),
            g("Ab dieser Position gibt der Rudergänger als Kurs und Fahrt an:", ""),
            g("Kurs", f_brg(t["MgK"]), "MgK", t["MgK"]),
            g("Fahrt", f"{f_num(t['speed'])} kn", "FdW", t["speed"]),
            g("Etwas später wird eine Position durch drei Peilungen mit dem Handpeilkompass ermittelt.", ""),
            g("Uhrzeit", nav.fmt_hm(t["three_bearing_time"]), value=t["three_bearing_time"]),
            *[_mark_given(m, True) for m in t["three_bearings"]],
        ],
        "questions": [
            q("A2.08", "Koordinaten des beobachteten Ortes Ob2?", a_pos(a["fix_pos"], TOL["fix_position_nm"]), "motor",
              nav.fmt_hm(t["fix_time"])),
            q("A2.09", "Kartenkurs (rwK) ab Ob2?", a_angle(a["rwK"], TOL["course_deg"]), "motor", nav.fmt_hm(t["fix_time"])),
            q("A2.10", "Zeichnen Sie den Kartenkurs in die Karte ein!",
              a_self(f"Kartenkurs {nav.fmt_deg(a['rwK'])} ab Ob2 in der Karte eingezeichnet (Selbstkontrolle)."), "motor"),
            q("A2.11", "Benennen und interpretieren Sie das Ergebnis der drei Peilungen!",
              a_self("Fehlerdreieck" + hat_txt + ". Bewertung der Peilungen: die drei Standlinien schneiden sich nicht in "
                     "einem Punkt (Peil-, Missweisungs- oder Ablesefehler). Ist das Dreieck groß, Peilungen wiederholen; "
                     "als Standort die für die Navigation ungünstigste Ecke (nächste zur Gefahr) annehmen."), "motor"),
            q("A2.12", f"Beschreiben Sie das Seezeichen/Leuchtfeuer anhand der Angaben in der Karte! {light['name']} "
                       f"{light['text']}",
              a_self(f"{light['characteristic']} = {light['description']}"), "motor", light["name"]),
        ],
    }


def sheet_task3(t: dict, a: dict) -> dict:
    return {
        "key": "task3", "title": "Aufgabe 3", "module": "motor",
        "given": [
            g("Missweisung", f_mw(t["mw"]), "Mw", t["mw"]),
            g("Startposition", ""),
            gpos("Wegpunkt", "WPT3", t["start"]),
            g("Uhrzeit", nav.fmt_hm(t["start_time"]), value=t["start_time"]),
            g("Logstand", f"{f_num(t['start_log'], 0 if t['start_log'] % 1 == 0 else 1)} sm", value=t["start_log"]),
            g("Der Rudergänger meldet Kurs und Fahrt.", ""),
            g("Kurs", f_brg(t["MgK"]), "MgK", t["MgK"]),
            g("Fahrt", f"{f_num(t['speed'])} kn", "FdW", t["speed"]),
            g("Der Navigator bestimmt den Kurs durchs Wasser.", ""),
            g("Wind", t.get("wind_text") or wind_text(t["wind_from"]), value=t["wind_from"]),
            g("Abdrift", f"{int(t['leeway'])}°", value=t["leeway"]),
            g("Während der Fahrt kommen 2 Leuchtfeuer bzw. Seezeichen in Deckung.", ""),
            g("Der Rudergänger hält auf der Deckungslinie auf die beiden Leuchtfeuer / Seezeichen zu.", ""),
            *[_mark_given(m, False) for m in t["transit"]],
            g("Kompasskurs", f_brg(t["transit_MgK"]), "MgK", t["transit_MgK"]),
        ],
        "questions": [
            q("A3.13", "Kurs durchs Wasser (KdW) ab Wegpunkt?", a_angle(a["KdW"], TOL["course_deg"]), "motor", "WPT3"),
            q("A3.14", "Ablenkung (Deviation) für den Kompasskurs (MgK)?",
              {**a_num(a["deviation"], "°", TOL["deviation_deg"]), "display": f"{f_num(round(a['deviation'] * 2) / 2)}°"},
              "motor", f_brg(t["transit_MgK"])),
        ],
    }


def sheet_task4(t: dict, a: dict) -> dict:
    return {
        "key": "task4", "title": "Aufgabe 4", "module": "motor",
        "given": [
            g("Missweisung", f_mw(t["mw"]), "Mw", t["mw"]),
            g("Startposition", ""),
            gpos("Wegpunkt", "WPT4", t["start"]),
            g("Uhrzeit", nav.fmt_hm(t["start_time"]), value=t["start_time"]),
            g("Logstand", f"{f_num(t['start_log'], 0 if t['start_log'] % 1 == 0 else 1)} sm", value=t["start_log"]),
            g("Der Rudergänger meldet Kurs und Fahrt.", ""),
            g("Kurs", f_brg(t["MgK"]), "MgK", t["MgK"]),
            g("Fahrt", f"{f_num(t['speed'])} kn", "FdW", t["speed"]),
            g("Zu einem späteren Zeitpunkt wird eine Position festgestellt.", ""),
            g("Uhrzeit", nav.fmt_hm(t["obs_time"]), value=t["obs_time"]),
            gpos("Position", "Ob4", t["obs_pos"]),
            g("Die ermittelte Besteckversetzung wird auf einen bis dahin nicht erkannten Strom zurückgeführt.", ""),
            g("Der Rudergänger ändert daher den Kurs:", ""),
            g("Uhrzeit", nav.fmt_hm(t["change_time"]), value=t["change_time"]),
            g("Kurs", f_brg(t["new_MgK"]), "MgK", t["new_MgK"]),
            g("Ab diesem Zeitpunkt berücksichtigt der Navigator einen Strom von", ""),
            g("Strom", f_dir_speed(t["current"]["dir"], t["current"]["kn"]), "StR/StG", t["current"]),
        ],
        "questions": [
            q("A4.15", f"Wahrscheinlicher Strom? (von {nav.fmt_hm(t['start_time'])} bis {nav.fmt_hm(t['obs_time'])})",
              a_vector(a["current"]["dir"], a["current"]["kn"], TOL["current_dir_deg"], TOL["current_kn"]), "motor"),
            q("A4.16", "Kurs über Grund (KüG) nach Kursänderung?", a_angle(a["KueG"], TOL["course_deg"]), "motor",
              nav.fmt_hm(t["change_time"])),
        ],
    }


def sheet_task5(t: dict, a: dict) -> dict:
    wind = t.get("wind_text") or f"{wind_text(t['wind_from'])} / {int(t['wind_kn'])} kn"
    return {
        "key": "task5_sail", "title": "Aufgabe 5 (Modul Segeln)", "module": "sail",
        "given": [
            g("Missweisung", f_mw(t["mw"]), "Mw", t["mw"]),
            g("Startposition", ""),
            gpos("Wegpunkt", "Ob5", t["start"]),
            g("Uhrzeit", nav.fmt_hm(t["start_time"]), value=t["start_time"]),
            g("Logstand", f"{f_num(t['start_log'], 0 if t['start_log'] % 1 == 0 else 1)} sm", value=t["start_log"]),
            g("Ziel ist der Wegpunkt", ""),
            gpos("", "WPT5", t["waypoint"]),
            g("Der Rudergänger meldet den Kurs, den er gerade noch anliegen kann und die Fahrt.", ""),
            g("Kurs", f_brg(t["MgK"]), "MgK", t["MgK"]),
            g("Fahrt", f"{f_num(t['speed'])} kn", "FdW", t["speed"]),
            g("Die Abdrift für den vorherrschenden Wind nimmt der Navigator an.", ""),
            g("Wind", wind, value={"from": t["wind_from"], "kn": t["wind_kn"]}),
            g("Abdrift", f"{int(t['leeway'])}°", value=t["leeway"]),
            g("Die Jacht läuft mit Wind von Steuerbord und Wind von Backbord gleiche Fahrt und gleiche Höhe.", ""),
            g("Es setzt kein Strom.", ""),
        ],
        "questions": [
            q("A5.17", "Richtung und Geschwindigkeit des scheinbaren Windes (Winddreieck)?",
              a_vector(a["apparent_wind"]["dir"], a["apparent_wind"]["kn"], TOL["apparent_wind_dir_deg"],
                       TOL["apparent_wind_kn"]), "sail"),
            q("A5.18", "Kurs durchs Wasser KdW nach der Wende?", a_angle(a["KdW_after_tack"], TOL["course_deg"]), "sail"),
            q("A5.19", "Erwartete Fahrtdauer ETE und Ankunftszeit ETA am Ziel?",
              a_compound({"ete": a_duration(a["ete_min"], TOL["time_after_beat_min"]),
                          "eta": a_clock(a["eta"], TOL["time_after_beat_min"])}), "sail"),
            q("A5.20", "Erwarteter Logstand am Ziel?", a_num(a["log_at_target"], "sm", TOL["log_after_beat_nm"]), "sail"),
        ],
    }


def sheet_tide(t: dict, a: dict) -> dict:
    when = f_dt(t["datetime"])
    return {
        "key": "tide", "title": "Gezeitenaufgabe", "module": "tide",
        "given": [
            g("Kartennull und Bezugsniveau des Gezeitenkalenders stimmen überein.", ""),
            g("Datum, Uhrzeit", when, value=t["datetime"]),
            g("Springverspätung", t.get("spring_delay_text") or _delay_text(t["spring_delay_h"]), value=t["spring_delay_h"]),
            g("Tiefgang der Jacht", f"{f_num(t['draft'])} m", value=t["draft"]),
            g("Sicherheitsabstand unter Kiel", f"{f_num(t['safety'])} m", value=t["safety"]),
            g("Vor der Hafeneinfahrt muss eine Barre überwunden werden:", ""),
            g("Kartentiefe", f"{f_num(t['chart_depth'])} m", value=t["chart_depth"]),
        ],
        "questions": [
            q("G1.01", f"Alter der Gezeit? (am {when})",
              a_choice(a["tide_age"], ["Springzeit", "Mittzeit", "Nippzeit"]), "tide"),
            q("G1.02", f"Wann ist mit dem nächsten Hoch- und Niedrigwasser zu rechnen? (nach dem {when})",
              a_compound({"hw": a_datetime(a["next_hw"], TOL["tide_time_min"]),
                          "lw": a_datetime(a["next_lw"], TOL["tide_time_min"])}), "tide"),
            q("G1.03", f"Höhe der Gezeit beim nächsten Hochwasser und beim nächsten Niedrigwasser? (nach dem {when})",
              a_compound({"hw": a_num(a["hw_height"], "m", TOL["tide_height_m"]),
                          "lw": a_num(a["lw_height"], "m", TOL["tide_height_m"])}), "tide"),
            q("G1.04", "Ab wann (dd.mm - hh:mm) ist die Einfahrt in den Hafen unter Einhaltung des Sicherheitsabstands möglich?",
              a_datetime(a["entry_from"], TOL["tide_entry_min"]), "tide"),
        ],
    }


def _delay_text(h: float) -> str:
    d, r = divmod(int(h), 24)
    return f"{d} d" + (f" {r} h" if r else "")


SHEETS = {"task1": sheet_task1, "task2": sheet_task2, "task3": sheet_task3, "task4": sheet_task4,
          "task5_sail": sheet_task5}


# =========================================================================== solving (answer keys)

def answers_task1(t):
    return nav.solve_task1(t)


def answers_task2(t):
    r = nav.solve_task2(t)
    return {"fix_pos": r["fix_pos"], "rwK": r["rwK"], "cocked_hat_nm": r["cocked_hat"]["max_side_nm"],
            "light": t["light"]}


def answers_task3(t):
    return nav.solve_task3(t)


def answers_task4(t):
    return nav.solve_task4(t)


def answers_task5(t):
    return nav.solve_task5(t)


def answers_tide(t):
    r = tides.solve_tide(t)
    if r["entry_from"] is None:
        raise Retry("no entry window")
    return {"tide_age": r["tide_age"]["label"], "next_hw": r["next_hw"].isoformat(timespec="minutes"),
            "next_lw": r["next_lw"].isoformat(timespec="minutes"), "hw_height": round(r["hw_height"], 1),
            "lw_height": round(r["lw_height"], 1), "entry_from": r["entry_from"].isoformat(timespec="minutes")}


SOLVE = {"task1": answers_task1, "task2": answers_task2, "task3": answers_task3, "task4": answers_task4,
         "task5_sail": answers_task5}


# =========================================================================== generation

def U(rng: random.Random, lo: float, hi: float, step: float = 0.1) -> float:
    n = int(round((hi - lo) / step))
    return round(lo + rng.randint(0, n) * step, 6)


def rand_water(rng: random.Random, clear: float | None = None) -> dict:
    clear = GEN["min_land_clearance_point_nm"] if clear is None else clear
    for _ in range(500):
        p = with_text({"lat": rng.uniform(EXTENT["lat_min"], EXTENT["lat_max"]),
                       "lon": rng.uniform(EXTENT["lon_min"], EXTENT["lon_max"])})
        if coastline.on_water(p) and coastline.distance_to_land(p) >= clear:
            return p
    raise Retry("no water point")


def water_ok(p: dict, clear: float | None = None) -> bool:
    clear = GEN["min_land_clearance_point_nm"] if clear is None else clear
    # Stay inside the area the official sets use (the exam chart may not reach further).
    inside = EXTENT["lat_min"] <= p["lat"] <= EXTENT["lat_max"] and EXTENT["lon_min"] <= p["lon"] <= EXTENT["lon_max"]
    return inside and coastline.on_water(p) and coastline.distance_to_land(p) >= clear


def leg_ok(a: dict, b: dict) -> bool:
    return coastline.leg_clear(a, b) and coastline.leg_clearance(a, b) >= GEN["min_land_clearance_leg_nm"]


def visible(p: dict, mark: dict, max_nm: float) -> bool:
    """Line of sight: the line from p to the mark stays on water until close to the mark."""
    brg, d = nav.course_distance(p, mark)
    if not (GEN["task2"]["bearing_distance_nm"][0] <= d <= max_nm):
        return False
    return coastline.leg_clear(p, nav.move(p, brg, d - 0.25))


def rand_time(rng: random.Random, lo_h: float = 6.5, hi_h: float = 20.0) -> int:
    return rng.randint(int(lo_h * 60), int(hi_h * 60))


def rand_log(rng: random.Random) -> float:
    lo, hi = GEN["task1"]["log_nm"]
    return float(rng.randint(lo, hi))


def gen_task1(rng, mw):
    c = GEN["task1"]
    start = rand_water(rng)
    wpt = with_text(nav.move(start, rng.uniform(0, 360), rng.uniform(*c["distance_nm"])))
    if not (water_ok(wpt) and leg_ok(start, wpt)):
        raise Retry("task1 leg")
    speed = U(rng, *c["speed_kn"])
    t0 = rand_time(rng, *c["start_hour"])
    dist = nav.course_distance(start, wpt)[1]
    ete = dist / speed * 60
    return {"mw": mw, "start": start, "start_time": t0, "start_log": rand_log(rng), "waypoint": wpt,
            "speed": speed, "logge_time": t0 + int(round(ete * rng.uniform(*c["logge_fraction"])))}


def _marks_visible(p: dict, max_nm: float = 8.0) -> list[dict]:
    return [m for m in LANDMARKS if visible(p, m, max_nm)]


def _bearing_hp(p: dict, m: dict, mw: float, err: float = 0.0) -> float:
    return float(int(round(nav.norm360(nav.course_distance(p, m)[0] - mw + err))) % 360)


def gen_task2(rng, mw):
    c = GEN["task2"]
    p1 = rand_water(rng)
    marks = _marks_visible(p1, c["bearing_distance_nm"][1])
    pairs = []
    for i, a in enumerate(marks):
        for b in marks[i + 1:]:
            d = abs(nav.angle_diff(nav.course_distance(p1, a)[0], nav.course_distance(p1, b)[0]))
            cut = 180 - d if d > 90 else d
            if c["cut_angle_deg"][0] <= cut <= c["cut_angle_deg"][1]:
                pairs.append((a, b))
    if not pairs:
        raise Retry("task2 no bearing pair")
    a, b = rng.choice(pairs)
    fix_marks = [{**{k: a[k] for k in ("name", "lat", "lon", "text")}, "bearing": _bearing_hp(p1, a, mw)},
                 {**{k: b[k] for k in ("name", "lat", "lon", "text")}, "bearing": _bearing_hp(p1, b, mw)}]
    fix = nav.fix_from_bearings(fix_marks, mw)
    if fix is None or not water_ok(fix, 0.1):
        raise Retry("task2 fix")
    mgk = float(rng.randint(0, 359))
    speed = U(rng, *c["speed_kn"])
    dt = rng.randint(*c["dt_min"])
    p2 = nav.move(fix, nav.mgk_to_rwk(mgk, mw), speed * dt / 60)
    if not (water_ok(p2) and leg_ok(fix, p2)):
        raise Retry("task2 run")
    cands = _marks_visible(p2)
    rng.shuffle(cands)
    trio = None
    for i in range(len(cands)):
        for j in range(i + 1, len(cands)):
            for k in range(j + 1, len(cands)):
                ms = [cands[i], cands[j], cands[k]]
                brgs = [nav.course_distance(p2, m)[0] for m in ms]
                cuts = []
                for x in range(3):
                    for y in range(x + 1, 3):
                        d = abs(nav.angle_diff(brgs[x], brgs[y]))
                        cuts.append(min(d, 180 - d))          # angle between the position *lines*
                if min(cuts) >= c["three_bearing_min_separation_deg"]:
                    trio = ms
                    break
            if trio: break
        if trio: break
    if not trio:
        raise Retry("task2 no trio")
    for _ in range(40):
        errs = [rng.choice([-1, 1]) * rng.uniform(1.0, 4.0) for _ in range(3)]
        three = [{**{k: m[k] for k in ("name", "lat", "lon", "text")}, "bearing": _bearing_hp(p2, m, mw, e)}
                 for m, e in zip(trio, errs)]
        try:
            hat = nav.cocked_hat(three, mw)
        except TypeError:                                 # parallel lines after rounding
            continue
        if c["cocked_hat_nm"][0] <= hat["max_side_nm"] <= c["cocked_hat_nm"][1]:
            break
    else:
        raise Retry("task2 cocked hat")
    described = [m for m in fix_marks + three if m["name"] in LIGHTS]
    if not described:
        raise Retry("task2 no describable light")
    lm = rng.choice(described)
    light = {"name": lm["name"], "lat": lm["lat"], "lon": lm["lon"], "text": lm["text"],
             "characteristic": LIGHTS[lm["name"]]["characteristic"], "description": LIGHTS[lm["name"]]["description"]}
    t0 = rand_time(rng)
    return {"mw": mw, "fix_bearings": fix_marks, "fix_time": t0, "fix_log": rand_log(rng), "MgK": mgk,
            "speed": speed, "three_bearing_time": t0 + dt, "three_bearings": three, "light": light}


_TRANSITS: list[tuple[dict, dict]] | None = None


def transit_pairs() -> list[tuple[dict, dict]]:
    """(far, near) landmark pairs usable as a transit: suitable baseline and open
    water on the extension beyond the near mark (computed once)."""
    global _TRANSITS
    if _TRANSITS is None:
        c = GEN["task3"]
        out = []
        for a in LANDMARKS:
            for b in LANDMARKS:
                if a is b:
                    continue
                base = nav.course_distance(a, b)[1]
                if not (c["transit_baseline_nm"][0] <= base <= c["transit_baseline_nm"][1]):
                    continue
                away = nav.course_distance(a, b)[0]          # far=a -> near=b, continued beyond b
                for d in (1.5, 2.5, 3.5, 4.5):
                    boat = nav.move(b, away, d)
                    if water_ok(boat) and visible(boat, b, 8.0) and visible(boat, a, 12.0):
                        out.append((a, b))
                        break
        _TRANSITS = out
    return _TRANSITS


def gen_task3(rng, mw):
    c = GEN["task3"]
    if not transit_pairs():
        raise RuntimeError("no usable transit pairs on the chart")
    far, near = rng.choice(transit_pairs())
    away, _ = nav.course_distance(far, near)                 # direction far -> near, continued beyond near
    boat = nav.move(near, away, rng.uniform(*c["distance_to_near_mark_nm"]))
    if not water_ok(boat) or not visible(boat, near, 8.0) or not visible(boat, far, 12.0):
        raise Retry("task3 transit position")
    heading_true = nav.course_distance(boat, near)[0]
    wpt = with_text(nav.move(boat, rng.uniform(0, 360), rng.uniform(1.0, 3.0)))
    if not (water_ok(wpt) and leg_ok(wpt, boat)):
        raise Retry("task3 wpt")
    dev = 0
    while dev == 0:
        dev = rng.randint(*c["deviation_deg"])
    transit_mgk = float(int(round(heading_true - mw - dev)) % 360)
    mgk = float(rng.randint(0, 359))
    wind = rng.randrange(16) * 22.5
    leeway = float(rng.randint(*c["leeway_deg"]))
    kdw = nav.kdw_from_rwk(nav.mgk_to_rwk(mgk, mw), wind, leeway)
    if not leg_ok(wpt, nav.move(wpt, kdw, 2.0)):
        raise Retry("task3 initial course runs ashore")
    rel = abs(nav.angle_diff(wind, nav.mgk_to_rwk(mgk, mw)))
    if rel < 25 or rel > 155:
        raise Retry("task3 wind from ahead/astern")
    marks = [{k: m[k] for k in ("name", "lat", "lon", "text")} for m in (far, near)]
    return {"mw": mw, "start": wpt, "start_time": rand_time(rng), "start_log": rand_log(rng), "MgK": mgk,
            "speed": U(rng, *c["speed_kn"]), "wind_from": wind, "wind_text": wind_text(wind),
            "leeway": leeway, "transit": marks, "transit_MgK": transit_mgk}


def gen_task4(rng, mw):
    c = GEN["task4"]
    start = rand_water(rng)
    mgk = float(rng.randint(0, 359))
    speed = U(rng, *c["speed_kn"])
    dt = rng.randint(*c["dt_min"])
    cur_dir, cur_kn = rng.uniform(0, 360), U(rng, *c["current_kn"])
    dr = nav.move(start, nav.mgk_to_rwk(mgk, mw), speed * dt / 60)
    obs = with_text(nav.move(dr, cur_dir, cur_kn * dt / 60))
    if not (water_ok(dr, 0.15) and water_ok(obs) and leg_ok(start, dr) and leg_ok(start, obs)):
        raise Retry("task4 legs")
    t0 = rand_time(rng)
    base = {"mw": mw, "start": start, "start_time": t0, "start_log": rand_log(rng), "MgK": mgk, "speed": speed,
            "obs_time": t0 + dt, "obs_pos": obs, "change_time": t0 + dt}
    measured = nav.solve_task4({**base, "new_MgK": mgk, "current": {"dir": 0, "kn": 0}})["current"]
    given_dir = round(nav.norm360(measured["dir"] + rng.choice([-1, 1]) * rng.uniform(*c["given_current_dir_offset_deg"])))
    given_kn = round(measured["kn"] + rng.choice([0.1, 0.2]) * rng.choice([-1, 1]), 1)
    if given_kn < 0.3:
        raise Retry("task4 current")
    new_mgk = float(int(round(mgk + rng.choice([-1, 1]) * rng.randint(*c["course_change_deg"]))) % 360)
    task = {**base, "new_MgK": new_mgk, "current": {"dir": float(given_dir) % 360, "kn": given_kn}}
    kueg = nav.solve_task4(task)["KueG"]
    if not leg_ok(obs, nav.move(obs, kueg, 1.5)):
        raise Retry("task4 new course runs ashore")
    return task


def gen_task5(rng, mw):
    c = GEN["task5_sail"]
    wind = rng.randrange(72) * 5.0 if rng.random() < 0.5 else rng.randrange(16) * 22.5
    start = rand_water(rng)
    target_brg = nav.norm360(wind + rng.choice([-1, 1]) * rng.uniform(*c["target_off_wind_deg"]))
    wpt = with_text(nav.move(start, target_brg, rng.uniform(*c["distance_nm"])))
    if not water_ok(wpt):
        raise Retry("task5 target")
    alpha = rng.uniform(*c["close_hauled_deg"])
    rwk1 = nav.norm360(wind + rng.choice([-1, 1]) * alpha)
    mgk = float(int(round(nav.rwk_to_mgk(rwk1, mw))) % 360)
    task = {"mw": mw, "start": start, "start_time": rand_time(rng, 6.5, 18.0), "start_log": rand_log(rng),
            "waypoint": wpt, "MgK": mgk, "speed": U(rng, *c["speed_kn"]), "wind_from": wind,
            "wind_kn": float(rng.randint(*c["wind_kn"])), "leeway": float(rng.randint(*c["leeway_deg"]))}
    task["wind_text"] = f"{wind_text(wind)} / {int(task['wind_kn'])} kn"
    r = nav.solve_task5(task)
    a, b = r["legs_nm"]
    if a < 1.0 or b < 1.0:
        raise Retry("task5 target not in the beating cone")
    kdw1 = nav.kdw_from_rwk(nav.mgk_to_rwk(mgk, mw), wind, task["leeway"])
    corner = nav.move(start, kdw1, a)
    if not (water_ok(corner, 0.2) and leg_ok(start, corner) and leg_ok(corner, wpt)):
        raise Retry("task5 beat runs ashore")
    return task


def gen_tide(rng):
    c = GEN["tide"]
    lo, hi = tides.coverage()
    for _ in range(200):
        day = rng.randint(1, 28)
        dt = datetime(2019, 5, day, rng.randint(0, 23))
        if not (lo + timedelta(hours=6) <= dt <= hi - timedelta(days=3)):
            continue
        delay = rng.choice(c["spring_delay_h"])
        age = tides.tide_age(dt, delay)
        margin = c["age_boundary_margin_days"]
        if abs(age["days_from_spring"] - tides.SPRING_NEAP_WINDOW_DAYS) < margin or \
                abs(age["days_from_neap"] - tides.SPRING_NEAP_WINDOW_DAYS) < margin:
            continue
        draft = U(rng, *c["draft_m"])
        safety = rng.choice(c["safety_m"])
        depth = U(rng, *c["chart_depth_m"])
        required = round(draft + safety - depth, 2)
        if not (c["required_m"][0] <= required <= c["required_m"][1]):
            continue
        m = tides.to_min(dt)
        if tides.height_at(m) >= required:
            continue
        # "Next HW/LW" must not hinge on a few minutes of reading accuracy.
        if any(abs(e["t"] - m) < c["min_minutes_from_extremum"] for e in tides.curve()["extrema"]):
            continue
        entry = tides.entry_time(m, required)
        if entry is None:
            continue
        peaks = [e["h"] for e in tides.curve()["extrema"] if e["type"] == "HW" and m < e["t"] <= entry + 60]
        if any(abs(h - required) < c["min_gap_to_hw_peak_m"] for h in peaks):
            continue
        return {"datetime": dt.isoformat(timespec="minutes"), "spring_delay_h": delay,
                "spring_delay_text": _delay_text(delay), "draft": draft, "safety": safety, "chart_depth": depth}
    raise Retry("tide")


GENERATORS = {"task1": gen_task1, "task2": gen_task2, "task3": gen_task3, "task4": gen_task4,
              "task5_sail": gen_task5}


def _retrying(fn, rng, *args, attempts: int = 400):
    for _ in range(attempts):
        try:
            return fn(rng, *args)
        except Retry:
            continue
    raise RuntimeError(f"{fn.__name__}: no valid scenario after {attempts} attempts")


# =========================================================================== exams

def generate_answers_for(scenario: dict) -> dict:
    """Solve every task present in a scenario (answer key from printed values)."""
    out = {k: SOLVE[k](v) for k, v in scenario.items() if k in SOLVE}
    if "tide" in scenario:
        out["tide"] = answers_tide(scenario["tide"])
    return out


def _profile(pid: str) -> dict:
    for p in BLUEPRINT["profiles"]:
        if p["id"] == pid:
            return p
    raise ValueError(f"unknown profile {pid}; known: {[p['id'] for p in BLUEPRINT['profiles']]}")


def _assemble(profile: dict, scenario: dict, answers: dict, meta: dict) -> dict:
    parts = []
    if profile["kartenarbeit_tasks"]:
        parts.append({"part": "kartenarbeit", "name": BLUEPRINT["parts"]["kartenarbeit"]["name"],
                      "materials": BLUEPRINT["parts"]["kartenarbeit"]["materials"],
                      "tasks": [SHEETS[k](scenario[k], answers[k]) for k in profile["kartenarbeit_tasks"]]})
    if profile["gezeiten"]:
        parts.append({"part": "gezeiten", "name": BLUEPRINT["parts"]["gezeiten"]["name"],
                      "materials": BLUEPRINT["parts"]["gezeiten"]["materials"],
                      "tasks": [sheet_tide(scenario["tide"], answers["tide"])]})
    return {"kind": "chart_exam", "profile": profile["id"], "profile_name": profile["name"],
            "duration_minutes": profile["duration_minutes"], **meta,
            "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "tolerances_note": "Toleranzen sind abgeleitet, nicht offiziell (siehe data/charts/chart_blueprint.json).",
            "parts": parts, "scenario": scenario}


def generate_chart_exam(profile_id: str = "ka_fb2_motor_segel", seed: int | None = None) -> dict:
    profile = _profile(profile_id)
    if seed is None:
        seed = random.SystemRandom().randrange(2**31)
    rng = random.Random(seed)
    mw = float(rng.choice(GEN["variation_deg"]) * rng.choice([1, -1]))
    scenario, answers = {}, {}
    for key in profile["kartenarbeit_tasks"]:
        scenario[key] = _retrying(GENERATORS[key], rng, mw)
        answers[key] = SOLVE[key](scenario[key])
    if profile["gezeiten"]:
        for _ in range(50):
            scenario["tide"] = _retrying(lambda r: gen_tide(r), rng)
            try:
                answers["tide"] = answers_tide(scenario["tide"])
                break
            except Retry:
                continue
    return _assemble(profile, scenario, answers, {"source": "generated", "seed": seed})


def official_chart_exam(set_id: str, profile_id: str = "ka_fb2_motor_segel") -> dict:
    """An official OeSV set as an exam, graded against the official answer key."""
    profile = _profile(profile_id)
    sets = {s["id"]: s for s in _load("official_sets.json")["sets"]}
    if set_id not in sets:
        raise ValueError(f"unknown set {set_id}; known: {sorted(sets)}")
    s = sets[set_id]
    scenario, answers = {}, {}
    for key in ("task1", "task2", "task3", "task4", "task5_sail", "tide"):
        scenario[key] = {k: v for k, v in s[key].items() if k != "answers"}
        answers[key] = dict(s[key]["answers"])
    t2 = answers["task2"]
    scenario["task2"]["light"] = t2["light"]          # which light to describe is part of the question
    t2["cocked_hat_nm"] = nav.solve_task2(scenario["task2"])["cocked_hat"]["max_side_nm"]
    exam = _assemble(profile, scenario, answers, {"source": "official", "official_id": set_id,
                                                  "official_source": s["source"]})
    issues = {i["question"]: i["note"] for i in BLUEPRINT.get("official_known_issues", []) if i["set"] == set_id}
    # Bar entry where the required height equals the HW peak: reaching it "at high
    # water" is also a correct reading of the graphic calendar.
    g = scenario["tide"]
    required = g["draft"] + g["safety"] - g["chart_depth"]
    entry_m = tides.to_min(datetime.fromisoformat(answers["tide"]["entry_from"]))
    peak = next((e for e in tides.curve()["extrema"] if e["type"] == "HW" and e["t"] >= entry_m - 30), None)
    if peak and abs(peak["h"] - required) < 0.05:
        widen_to = abs(peak["t"] - entry_m) + 10
        for part in exam["parts"]:
            for task in part["tasks"]:
                for qu in task["questions"]:
                    if qu["id"] == "G1.04" and widen_to > qu["answer"]["tol"]:
                        qu["answer"]["tol"] = round(widen_to)
                        issues.setdefault("G1.04", (
                            f"Die erforderliche Wassertiefe ({f_num(required, 2)} m) entspricht genau der Höhe des "
                            f"Hochwassers um {tides.from_min(peak['t']).strftime('%d.%m. %H:%M')}. Auch 'bei Hochwasser' "
                            f"wird als richtig gewertet."))
    for part in exam["parts"]:
        for task in part["tasks"]:
            for qu in task["questions"]:
                if qu["id"] in issues:
                    qu["note"] = issues[qu["id"]]
    return exam


# =========================================================================== grading

def _parse_angle(v) -> float:
    return float(str(v).replace("°", "").replace(",", ".").strip())


def _parse_pos(v) -> dict:
    if isinstance(v, dict):
        return v
    m = re.search(r"(\d+)°\s*([\d,\.]+)'?\s*N\s*/\s*(\d+)°\s*([\d,\.]+)'?\s*E", str(v))
    if not m:
        raise ValueError(f"cannot read position {v!r}")
    f = lambda s: float(s.replace(",", "."))
    return {"lat": int(m.group(1)) + f(m.group(2)) / 60, "lon": int(m.group(3)) + f(m.group(4)) / 60}


def _parse_minutes(v) -> float:
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v)
    m = re.search(r"(\d+)\s*h\s*(\d+)", s)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    m = re.search(r"(\d{1,2}):(\d{2})", s)
    if m:
        return int(m.group(1)) * 60 + int(m.group(2))
    raise ValueError(f"cannot read time {v!r}")


def _parse_datetime(v, ref_year: int = 2019) -> datetime:
    s = str(v)
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        m = re.search(r"(\d{1,2})\.(\d{1,2})\.?(?:\d{2,4})?\s*[-, ]*\s*(\d{1,2}):(\d{2})", s)
        if not m:
            raise ValueError(f"cannot read date/time {v!r}")
        return datetime(ref_year, int(m.group(2)), int(m.group(1)), int(m.group(3)), int(m.group(4)))


def check_answer(spec: dict, given) -> bool:
    if given is None:
        return False
    t = spec["type"]
    try:
        if t == "angle":
            return abs(nav.angle_diff(_parse_angle(given), spec["value"])) <= spec["tol"] + 1e-9
        if t == "position":
            return nav.course_distance(_parse_pos(given), spec)[1] <= spec["tol_nm"] + 1e-9
        if t == "number":
            return abs(float(str(given).split()[0].replace(",", ".").replace("°", "")) - spec["value"]) <= spec["tol"] + 1e-9
        if t == "duration":
            return abs(_parse_minutes(given) - spec["minutes"]) <= spec["tol"]
        if t == "clock":
            d = (_parse_minutes(given) - spec["minutes"]) % 1440
            return min(d, 1440 - d) <= spec["tol"]
        if t == "vector":
            if isinstance(given, str):
                m = re.search(r"([\d,\.]+)°?\s*/\s*([\d,\.]+)", given)
                given = {"dir": m.group(1), "speed": m.group(2)}
            return (abs(nav.angle_diff(_parse_angle(given["dir"]), spec["dir"])) <= spec["tol_dir"] + 1e-9 and
                    abs(float(str(given["speed"]).replace(",", ".")) - spec["speed"]) <= spec["tol_speed"] + 1e-9)
        if t == "datetime":
            d = abs((_parse_datetime(given) - datetime.fromisoformat(spec["value"])).total_seconds()) / 60
            return d <= spec["tol"]
        if t == "choice":
            return str(given).strip().lower() == spec["value"].lower()
        if t == "compound":
            return all(check_answer(p, given.get(k)) for k, p in spec["parts"].items())
        if t == "self":
            return given is True or str(given).strip().lower() in ("true", "ja", "yes", "1", "richtig")
    except (ValueError, TypeError, KeyError, AttributeError):
        return False
    raise ValueError(f"unknown answer type {t}")


def grade_chart_exam(exam: dict, answers: dict) -> dict:
    out = {"parts": {}, "passed": True}
    for part in exam["parts"]:
        rules = BLUEPRINT["parts"][part["part"]]
        results = []
        for task in part["tasks"]:
            for qu in task["questions"]:
                results.append({"id": qu["id"], "module": qu["module"],
                                "correct": check_answer(qu["answer"], answers.get(qu["id"])),
                                "expected": qu["answer"]["display"], "given": answers.get(qu["id"])})
        n = len(results)
        ok = sum(r["correct"] for r in results)
        passed = n > 0 and ok / n >= rules["pass_overall_min_ratio"]
        sail = [r for r in results if r["module"] == "sail"]
        if sail and "pass_sail_min_ratio" in rules:
            passed = passed and sum(r["correct"] for r in sail) / len(sail) >= rules["pass_sail_min_ratio"]
        out["parts"][part["part"]] = {"correct": ok, "total": n, "passed": passed, "questions": results,
                                      "sail": {"correct": sum(r["correct"] for r in sail), "total": len(sail)} if sail else None}
        out["passed"] = out["passed"] and passed
    return out


def answer_key(exam: dict) -> dict:
    """A perfect answer sheet (useful for tests and as model solution)."""
    def ideal(spec):
        t = spec["type"]
        if t == "angle": return spec["value"]
        if t == "position": return {"lat": spec["lat"], "lon": spec["lon"]}
        if t == "number": return spec["value"]
        if t == "duration": return spec["minutes"]
        if t == "clock": return spec["minutes"]
        if t == "vector": return {"dir": spec["dir"], "speed": spec["speed"]}
        if t in ("datetime", "choice"): return spec["value"]
        if t == "compound": return {k: ideal(v) for k, v in spec["parts"].items()}
        if t == "self": return True
    return {qu["id"]: ideal(qu["answer"]) for p in exam["parts"] for t in p["tasks"] for qu in t["questions"]}


# =========================================================================== text output

def format_chart_exam(exam: dict, with_key: bool = True) -> str:
    head = exam["profile_name"]
    if exam["source"] == "official":
        head += f"  [offizielle OeSV-Kartenarbeit {exam['official_id']}]"
    else:
        head += f"  [generiert, seed {exam['seed']}]"
    lines = [head, ""]
    key = []
    for part in exam["parts"]:
        lines += [f"=== {part['name']} ===", part["materials"], ""]
        for task in part["tasks"]:
            lines.append(task["title"])
            for it in task["given"]:
                if it["display"]:
                    label = f"{it['label']} {it.get('symbol', '')}".strip()
                    lines.append(f"    {label:<28} {it['display']}")
                else:
                    lines.append(f"    {it['label']}")
            lines.append("  Fragen")
            for qu in task["questions"]:
                ref = f"  [{qu['ref']}]" if qu.get("ref") else ""
                lines.append(f"    {qu['id']} {qu['text']}{ref}")
                key.append(f"    {qu['id']}  {qu['answer']['display']}")
            lines.append("")
    if with_key:
        lines += ["=== Lösung ===", *key]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g_ = sub.add_parser("generate"); g_.add_argument("--profile", default="ka_fb2_motor_segel")
    g_.add_argument("--seed", type=int); g_.add_argument("--out", type=Path)
    o_ = sub.add_parser("official"); o_.add_argument("set_id"); o_.add_argument("--profile", default="ka_fb2_motor_segel")
    o_.add_argument("--out", type=Path)
    p_ = sub.add_parser("print"); p_.add_argument("exam", type=Path); p_.add_argument("--no-key", action="store_true")
    r_ = sub.add_parser("grade"); r_.add_argument("exam", type=Path); r_.add_argument("answers", type=Path)
    k_ = sub.add_parser("key", help="write a perfect answer sheet"); k_.add_argument("exam", type=Path)
    args = ap.parse_args(argv)

    if args.cmd in ("generate", "official"):
        exam = generate_chart_exam(args.profile, args.seed) if args.cmd == "generate" \
            else official_chart_exam(args.set_id.upper().replace(" ", ""), args.profile)
        text = json.dumps(exam, ensure_ascii=False, indent=1)
        if args.out:
            args.out.write_text(text + "\n", encoding="utf-8")
            print(f"wrote {args.out}", file=sys.stderr)
        else:
            print(text)
    elif args.cmd == "print":
        print(format_chart_exam(json.loads(args.exam.read_text(encoding="utf-8")), not args.no_key))
    elif args.cmd == "key":
        print(json.dumps(answer_key(json.loads(args.exam.read_text(encoding="utf-8"))), ensure_ascii=False, indent=1))
    elif args.cmd == "grade":
        res = grade_chart_exam(json.loads(args.exam.read_text(encoding="utf-8")),
                               json.loads(args.answers.read_text(encoding="utf-8")))
        for name, p in res["parts"].items():
            wrong = [q["id"] for q in p["questions"] if not q["correct"]]
            sail = f", Segeln {p['sail']['correct']}/{p['sail']['total']}" if p["sail"] else ""
            print(f"{name}: {p['correct']}/{p['total']}{sail} -> {'BESTANDEN' if p['passed'] else 'NICHT BESTANDEN'}"
                  + (f"   falsch: {', '.join(wrong)}" if wrong else ""))
        print("GESAMT:", "BESTANDEN" if res["passed"] else "NICHT BESTANDEN")


if __name__ == "__main__":
    main()
