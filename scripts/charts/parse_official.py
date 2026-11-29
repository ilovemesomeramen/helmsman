"""Parse the 20 official OeSV FB2 chart-work sets (KA201-KA220, each with its
tide task GA2xx) into structured JSON.

    uv run scripts/charts/parse_official.py

Reads  sources/kartenarbeit/ka2xx_res*.pdf
Writes data/charts/official_sets.json

Every value is kept exactly as printed (`*_text`) and also parsed into numbers.
The answers are the official "RESULTATE"; they are the oracle the solver is
validated against.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "sources" / "kartenarbeit"
OUT = ROOT / "data" / "charts" / "official_sets.json"

# Lenient: the sheets contain typos such as 43°19,0° N, 43°29,3 N, 016°05' E, 16°12,6' E.
POS = r"0?(\d{2})°\s?(\d{1,2}(?:,\d)?)\s?['°]?\s?N\s?/\s?(\d{2,3})°\s?(\d{1,2}(?:,\d)?)\s?['°]?\s?E"
POS_RE = re.compile(POS)
# "Lt" is a typo for "Lf" in KA204.
MARK_RE = re.compile(r"((?:Lf|Lt|Sz) [^\d\n]+?)\s+" + POS + r"(?:\s+Peilung \(HP\)\s+(\d{1,3})°)?")


def fail(msg: str):
    sys.exit(f"PARSE FAILED: {msg}")


def num(s: str) -> float:
    return float(s.replace(",", "."))


def pos(m: tuple) -> dict:
    lat = int(m[0]) + num(m[1]) / 60
    lon = int(m[2]) + num(m[3]) / 60
    return {"lat": round(lat, 6), "lon": round(lon, 6),
            "text": f"{int(m[0]):02d}°{num(m[1]):04.1f}' N / {int(m[2]):03d}°{num(m[3]):04.1f}' E".replace(".", ",")}


def one(pattern: str, text: str, what: str, group: int = 1, flags: int = 0) -> str:
    ms = re.findall(pattern, text, flags)
    if len(ms) != 1:
        fail(f"{what}: expected 1 match for {pattern!r}, got {len(ms)}")
    m = ms[0]
    if isinstance(m, str) or group == 0:
        return m  # group 0: the whole tuple of groups
    return m[group - 1]


def all_(pattern: str, text: str) -> list:
    return re.findall(pattern, text)


def minutes(hhmm: str) -> int:
    parts = [int(x) for x in hhmm.split(":")]
    return parts[0] * 60 + parts[1] + (1 if len(parts) > 2 and parts[2] >= 30 else 0)


def mw(text: str, where: str) -> float:
    m = re.search(r"Mw\s+(\d+)°\s*([EW])", text)
    if not m:
        fail(f"{where}: Missweisung")
    return int(m.group(1)) * (1 if m.group(2) == "E" else -1)


def wind_dir(s: str) -> float:
    points = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
    s = s.strip()
    if s in points:
        return points.index(s) * 22.5
    return float(s.rstrip("°"))


def split_inputs_answers(page_text: str) -> tuple[str, str]:
    if "Fragen" not in page_text:
        fail("page without 'Fragen'")
    a, b = page_text.split("Fragen", 1)
    return a, b


def answer_lines(text: str, prefix: str) -> dict[str, str]:
    """Map answer code (e.g. 'A1.03') -> rest of its line(s)."""
    out: dict[str, str] = {}
    for line in text.splitlines():
        m = re.match(rf"\s*({prefix}\d\.\d{{2}}[a-c]?|G1\.\d{{2}}b?)\s+(.*)$", line)
        if m:
            out[m.group(1)] = re.sub(r"\s{2,}", " | ", m.group(2).strip())
    return out


def last_field(s: str) -> str:
    return s.split(" | ")[-1].strip()


def angle(s: str) -> float:
    return num(one(r"(-?[\d,]+)°", s, f"angle in {s!r}"))


def course_speed(s: str) -> dict:
    m = re.search(r"(\d{1,3}(?:,\d)?)°\s*/\s*([\d,]+)\s*kn", s)
    if not m:
        fail(f"direction/speed in {s!r}")
    return {"dir": num(m.group(1)), "kn": num(m.group(2)), "text": m.group(0)}


def duration(s: str) -> int:
    m = re.search(r"(\d+)\s*h\s*(\d+)\s*min", s)
    if not m:
        fail(f"duration in {s!r}")
    return int(m.group(1)) * 60 + int(m.group(2))


def parse_task1(t: str, ans: dict, sid: str) -> dict:
    times = all_(r"Uhrzeit\s+(\d{2}:\d{2})", t)
    return {
        "mw": mw(t, sid),
        "start": pos(one(r"Ob1\s+" + POS, t, f"{sid} Ob1", 0)),
        "start_time": minutes(times[0]),
        "start_log": num(one(r"Logstand\s+([\d,]+)\s*sm", t, f"{sid} log")),
        "waypoint": pos(one(r"WPT1\s+" + POS, t, f"{sid} WPT1", 0)),
        "speed": num(one(r"Fahrt\s+\S+\s+([\d,]+)\s*(?:kn|sm)", t, f"{sid} FdW")),
        "logge_time": minutes(times[1]),
        "answers": {
            "rwK": angle(last_field(ans["A1.01"])),
            "MgK": angle(last_field(ans["A1.02"])),
            "logge_pos": pos(POS_RE.findall(ans["A1.03"])[0]),
            "logge_log": num(re.search(r"([\d,]+)\s*sm", last_field(ans["A1.04"])).group(1)),
            "dist_to_wpt": num(re.search(r"([\d,]+)\s*sm", ans["A1.05"]).group(1)),
            "ete_min": duration(ans["A1.06"]),
            "eta": minutes(last_field(ans["A1.07"])),
        },
    }


def parse_marks(t: str) -> list[dict]:
    out = []
    for m in MARK_RE.finditer(t):
        name = re.sub(r"\s+", " ", m.group(1)).strip()
        name = re.sub(r"^Lt ", "Lf ", name).rstrip(" |")
        d = {"name": name, **pos(m.groups()[1:5])}
        if m.group(6):
            d["bearing"] = float(m.group(6))
        out.append(d)
    return out


def parse_task2(t: str, ans: dict, sid: str) -> dict:
    times = all_(r"Uhrzeit\s+(\d{2}:\d{2})", t)
    head, tail = t.split("Etwas später", 1)
    fix1, fix2 = parse_marks(head), parse_marks(tail)
    if len(fix1) != 2 or len(fix2) != 3 or any("bearing" not in m for m in fix1 + fix2):
        fail(f"{sid} task 2 bearings: {len(fix1)} + {len(fix2)}")
    light_line = ans["A2.12b"]
    light = parse_marks(light_line)
    if len(light) != 1:
        fail(f"{sid} A2.12b light")
    return {
        "mw": mw(t, sid),
        "fix_bearings": fix1,
        "fix_time": minutes(times[0]),
        "fix_log": num(one(r"Logstand\s+([\d,]+)\s*sm", t, f"{sid} log")),
        "MgK": float(one(r"MgK\s+(\d{1,3})°?", t, f"{sid} MgK")),
        "speed": num(one(r"Fahrt\s+\S+\s+([\d,]+)\s*(?:kn|sm)", t, f"{sid} FdW")),
        "three_bearing_time": minutes(times[1]),
        "three_bearings": fix2,
        "answers": {
            "fix_pos": pos(POS_RE.findall(ans["A2.08"])[0]),
            "rwK": angle(last_field(ans["A2.09"])),
            "draw_course": "(Karte)",
            "three_bearing_result": last_field(ans["A2.11"]),
            "three_bearing_result_b": last_field(ans.get("A2.11a", "")),
            "light": {
                "name": light[0]["name"],
                "lat": light[0]["lat"], "lon": light[0]["lon"], "text": light[0]["text"],
                "characteristic": last_field(light_line),
                "description": last_field(ans["A2.12c"]),
            },
        },
    }


def parse_task3(t: str, ans: dict, sid: str) -> dict:
    mgks = all_(r"MgK\s+(\d{1,3})°?", t)
    marks = parse_marks(t)
    if len(mgks) != 2 or len(marks) != 2:
        fail(f"{sid} task 3: {len(mgks)} MgK, {len(marks)} marks")
    return {
        "mw": mw(t, sid),
        "start": pos(one(r"WPT3\s+" + POS, t, f"{sid} WPT3", 0)),
        "start_time": minutes(one(r"Uhrzeit\s+(\d{2}:\d{2})", t, f"{sid} time")),
        "start_log": num(one(r"Logstand\s+([\d,]+)\s*sm", t, f"{sid} log")),
        "MgK": float(mgks[0]),
        "speed": num(one(r"Fahrt\s+\S+\s+([\d,]+)\s*(?:kn|sm)", t, f"{sid} FdW")),
        "wind_from": wind_dir(one(r"Wind\s+([A-Z]{1,3}|\d{1,3}°)", t, f"{sid} wind")),
        "wind_text": one(r"Wind\s+([A-Z]{1,3}|\d{1,3}°)", t, f"{sid} wind"),
        "leeway": num(one(r"Abdrift\s+([\d,]+)°", t, f"{sid} Abdrift")),
        "transit": marks,
        "transit_MgK": float(mgks[1]),
        "answers": {
            "KdW": angle(last_field(ans["A3.13"])),
            "deviation": angle(last_field(ans["A3.14"])),
        },
    }


def parse_task4(t: str, ans: dict, sid: str) -> dict:
    times = all_(r"Uhrzeit\s+(\d{2}:\d{2})", t)
    mgks = all_(r"MgK\s+(\d{1,3})°?", t)
    cur = course_speed(one(r"StR/StG\s+([^\n]+)", t, f"{sid} Strom"))
    if len(times) != 3 or len(mgks) != 2:
        fail(f"{sid} task 4: {len(times)} times, {len(mgks)} MgK")
    return {
        "mw": mw(t, sid),
        "start": pos(one(r"WPT4\s+" + POS, t, f"{sid} WPT4", 0)),
        "start_time": minutes(times[0]),
        "start_log": num(one(r"Logstand\s+([\d,]+)\s*sm", t, f"{sid} log")),
        "MgK": float(mgks[0]),
        "speed": num(one(r"Fahrt\s+\S+\s+([\d,]+)\s*(?:kn|sm)", t, f"{sid} FdW")),
        "obs_time": minutes(times[1]),
        "obs_pos": pos(one(r"Ob4\s+" + POS, t, f"{sid} Ob4", 0)),
        "change_time": minutes(times[2]),
        "new_MgK": float(mgks[1]),
        "current": {"dir": cur["dir"], "kn": cur["kn"]},
        "answers": {
            "current": (lambda c: {"dir": c["dir"], "kn": c["kn"]})(course_speed(ans["A4.15"])),
            "KueG": angle(last_field(ans["A4.16"])),
        },
    }


def parse_task5(t: str, ans: dict, sid: str) -> dict:
    wind = one(r"^\s*Wind\s+(\S[^\n]+)", t, f"{sid} wind", flags=re.M)
    wm = re.match(r"\s*([A-Z]{1,3}|\d{1,3}°?)\s*/\s*([\d,]+)\s*kn", wind)
    if not wm:
        fail(f"{sid} task 5 wind {wind!r}")
    m19 = re.search(r"(\d+)\s*h\s*(\d+)\s*min;[\s|]*(\d{2}:\d{2})", ans["A5.19"])
    return {
        "mw": mw(t, sid),
        "start": pos(one(r"Ob5\s+" + POS, t, f"{sid} Ob5", 0)),
        "start_time": minutes(one(r"Uhrzeit\s+(\d{2}:\d{2})", t, f"{sid} time")),
        "start_log": num(one(r"Logstand\s+([\d,]+)\s*sm", t, f"{sid} log")),
        "waypoint": pos(one(r"WPT5\s+" + POS, t, f"{sid} WPT5", 0)),
        "MgK": float(one(r"MgK\s+(\d{1,3})°?", t, f"{sid} MgK")),
        "speed": num(one(r"Fahrt\s+\S+\s+([\d,]+)\s*(?:kn|sm)", t, f"{sid} FdW")),
        "wind_from": wind_dir(wm.group(1)),
        "wind_kn": num(wm.group(2)),
        "wind_text": wind.strip(),
        "leeway": num(one(r"Abdrift\s+([\d,]+)°", t, f"{sid} Abdrift")),
        "answers": {
            "apparent_wind": (lambda c: {"dir": c["dir"], "kn": c["kn"]})(course_speed(ans["A5.17"])),
            "KdW_after_tack": angle(last_field(ans["A5.18"])),
            "ete_min": int(m19.group(1)) * 60 + int(m19.group(2)),
            "eta": minutes(m19.group(3)),
            "log_at_target": num(re.search(r"([\d,]+)\s*sm", ans["A5.20"]).group(1)),
        },
    }


def _dt(day: int, month: int, year: int, hhmm: str) -> str:
    h, m = hhmm.split(":")[:2]
    return f"{year:04d}-{month:02d}-{day:02d}T{int(h):02d}:{int(m):02d}"


def parse_tide(t: str, answers_text: str, sid: str) -> dict:
    dt = re.search(r"Datum, Uhrzeit\s+(\d{2})\.(\d{2})\.(\d{2})\s+(\d{2}:\d{2})", t)
    spring = one(r"Springverspätung\s+([^\n]+)", t, f"{sid} Springverspätung").strip()
    sm = re.match(r"(\d+)\s*d(?:\s*(\d+)\s*h)?", spring)
    if not (dt and sm):
        fail(f"{sid} tide inputs")
    day, month, year = int(dt.group(1)), int(dt.group(2)), 2000 + int(dt.group(3))
    lines = [re.sub(r"\s{2,}", " | ", l.strip()) for l in answers_text.splitlines() if l.strip()]
    age = next(l for l in lines if l.startswith("G1.01 "))
    i = next(k for k, l in enumerate(lines) if l.startswith("G1.02 Wann"))
    # The two times follow on this line and the next. Their order is "HW; LW",
    # matching the heights in G1.03. A time without a date is on the task's date.
    times = []
    for l in lines[i:i + 2]:
        m = re.search(r"(?:(\d{2})\.(\d{2})\.(\d{2}) )?(\d{2}:\d{2})(?::\d{2})?\s*$", l)
        if not m:
            fail(f"{sid} tide time line {l!r}")
        d, mo = (int(m.group(1)), int(m.group(2))) if m.group(1) else (day, month)
        times.append(_dt(d, mo, year, m.group(4)))
    hline = next(l for l in lines if l.startswith("G1.03b"))
    heights = re.findall(r"(-?\d+,\d)\s*m", hline)
    eline = next(l for l in lines if l.startswith("G1.04b"))
    entry = re.search(r"(\d{2})\.(\d{2})\.(\d{2})\s+(\d{2}:\d{2})", eline)
    if len(heights) != 2 or not entry:
        fail(f"{sid} tide answers")
    return {
        "datetime": _dt(day, month, year, dt.group(4)),
        "spring_delay_h": int(sm.group(1)) * 24 + int(sm.group(2) or 0),
        "spring_delay_text": spring,
        "draft": num(one(r"Tiefgang der Jacht\s+([\d,]+)\s*m", t, f"{sid} Tiefgang")),
        "safety": num(one(r"Sicherheitsabstand unter Kiel\s+([\d,]+)\s*m", t, f"{sid} Sicherheit")),
        "chart_depth": num(one(r"Kartentiefe\s+([\d,]+)\s*m", t, f"{sid} Kartentiefe")),
        "answers": {
            "tide_age": last_field(age),
            "next_hw": times[0],
            "next_lw": times[1],
            "hw_height": num(heights[0]),
            "lw_height": num(heights[1]),
            "entry_from": _dt(int(entry.group(1)), int(entry.group(2)), 2000 + int(entry.group(3)), entry.group(4)),
        },
    }


def parse_set(path: Path) -> dict:
    doc = pymupdf.open(path)
    pages = [p.get_text(sort=True) for p in doc]
    sid = one(r"Kartenarbeit (KA \d{3})", pages[0], f"{path.name} id").replace(" ", "")
    gid = one(r"Gezeitenarbeit (GA \d{3})", "\n".join(pages), f"{path.name} GA id").replace(" ", "")
    version = one(r"KA\d{3}-1 - (\d{2}\.\d{2}\.\d{4})", "\n".join(pages), f"{sid} date")
    by_task: dict[str, str] = {}
    for p in pages:
        m = re.search(r"^\s*(Aufgabe [1-5])", p, re.M)
        if m:
            by_task[m.group(1)] = p
        elif "Gezeitenaufgabe" in p:
            by_task["Gezeiten"] = p
    if sorted(by_task) != ["Aufgabe 1", "Aufgabe 2", "Aufgabe 3", "Aufgabe 4", "Aufgabe 5", "Gezeiten"]:
        fail(f"{sid}: pages found {sorted(by_task)}")
    parsers = {"Aufgabe 1": parse_task1, "Aufgabe 2": parse_task2, "Aufgabe 3": parse_task3,
               "Aufgabe 4": parse_task4, "Aufgabe 5": parse_task5, "Gezeiten": parse_tide}
    tasks = {}
    for key, fn in parsers.items():
        inputs, answers_text = split_inputs_answers(by_task[key])
        ans = answers_text if key == "Gezeiten" else answer_lines(answers_text, "A")
        tasks[key] = fn(inputs, ans, sid)
    return {
        "id": sid, "tide_id": gid, "version_date": version, "source": f"sources/kartenarbeit/{path.name}",
        "task1": tasks["Aufgabe 1"], "task2": tasks["Aufgabe 2"], "task3": tasks["Aufgabe 3"],
        "task4": tasks["Aufgabe 4"], "task5_sail": tasks["Aufgabe 5"], "tide": tasks["Gezeiten"],
    }


def main() -> None:
    files = sorted(SRC.glob("ka2*_res*.pdf"))
    if len(files) != 20:
        fail(f"expected 20 KA files, found {len(files)}")
    sets = [parse_set(f) for f in files]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"meta": {"generated_by": "scripts/charts/parse_official.py",
                                        "count": len(sets)}, "sets": sets},
                              ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"parsed {len(sets)} sets -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
