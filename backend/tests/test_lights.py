"""Lights & signals module: data consistency (checked against facts the ÖSV catalogue asks) and API."""

from __future__ import annotations

import json
import re
from pathlib import Path

from fb2app import lights

D = lights.data()
NOTATION = re.compile(
    r"^(?:(?:F|Fl|LFl|Q|VQ|UQ|IQ|Oc|Iso)(?:\(\d+(?:\+\d+)?\))?|Mo\([A-Z]\))"
    r"(?:\+(?:Fl|LFl|Q|VQ|Oc)(?:\(\d+\))?)*"
    r"(?: (?:W|R|G|Y|Bu)+)?(?: \d+(?:\.\d+)?s)?$"
    r"|^Al (?:Oc )?(?:WR|WG|RG|Bu Y)(?: \d+s)?$"
)


def by_id(unit: str) -> dict[str, dict]:
    return {it["id"]: it for it in D[unit]["items"]}


def test_ids_unique_and_sources_present():
    for unit, d in D.items():
        ids = [it["id"] for it in d["items"]]
        assert len(ids) == len(set(ids)), unit
        assert d["sources"], unit


def test_all_light_notations_are_well_formed():
    notations = [it["example"] for it in D["kennungen"]["items"]]
    notations += [n for it in D["seezeichen"]["items"] for n in it["lights"]]
    for n in notations:
        assert NOTATION.match(n), n


def test_characteristic_names_match_catalogue():
    names = {it["abbr"]: it["name"] for it in D["kennungen"]["items"]}
    # C100106, C100108–C100115
    assert names["F"] == "Festfeuer"
    assert names["Oc"] == "Unterbrochenes Feuer"
    assert names["Iso"] == "Gleichtaktfeuer"
    assert names["LFl"] == "Blinkfeuer"
    assert names["Fl"] == "Blitzfeuer"
    assert names["Q"] == "Funkelfeuer"
    assert names["VQ"] == "Schnelles Funkelfeuer"
    assert names["IQ"] == "Unterbrochenes Funkelfeuer"
    assert names["Al"] == "Wechselfeuer"
    assert by_id("kennungen")["VQ"]["abbrDe"] == "SFkl"        # C090403 "SFkl(9)"


def test_cardinal_marks_match_catalogue():
    m = by_id("seezeichen")
    # C090405–C090408: Q W north, Q(3) east, Q(6)+LFl south, Q(9) west
    assert m["north"]["light"].startswith("Q W")
    assert m["east"]["light"].startswith("Q(3) W")
    assert m["south"]["light"].startswith("Q(6)+LFl W")
    assert m["west"]["light"].startswith("Q(9) W")
    assert any(l.startswith("VQ(9)") for l in m["west"]["lights"])
    assert m["isolated"]["colors"]["values"] == ["black", "red", "black"]            # C090503
    assert m["safe-water"]["colors"] == {"type": "stripes", "values": ["red", "white"]}  # C090302
    assert m["port"]["topmark"] == "cylinder"                                          # C090202A


def _lights(v, kind=None, color=None):
    return [l for l in v["lights"] if (kind is None or l["kind"] == kind) and (color is None or l["color"] == color)]


def _stack(v):
    """Colours of the all-round signal lights at the mast, top to bottom (on the centre line, not the anchor light)."""
    sig = [l for l in v["lights"] if l["kind"] == "allround" and abs(l.get("y", 0)) < 0.05 and l["x"] <= 0.2]
    return [l["color"] for l in sorted(sig, key=lambda l: -l["z"])]


def test_vessel_lights_match_kvr_and_catalogue():
    v = by_id("schiffe")
    assert _stack(v["pilot"]) == ["white", "red"]                      # D010253
    assert _stack(v["nuc"]) == ["red", "red"] and not _lights(v["nuc"], "side")   # D010252
    assert _stack(v["nuc-way"]) == ["red", "red"] and len(_lights(v["nuc-way"], "side")) == 2   # D010249
    assert _stack(v["ram-way"]) == ["red", "white", "red"] and _lights(v["ram-way"], "masthead")  # D010254
    assert _stack(v["cbd"]) == ["red", "red", "red"]
    assert _stack(v["trawling"]) == ["green", "white"] and _stack(v["fishing"]) == ["red", "white"]
    m = _lights(v["power50"], "masthead")
    assert len(m) == 2 and max(m, key=lambda l: l["z"])["x"] < min(m, key=lambda l: l["z"])["x"]  # aft one higher (D010247)
    assert not _lights(v["sail"], "masthead") and _lights(v["motorsail"], "masthead")         # D010258
    assert _lights(v["towing"], "towing", "yellow") and len(_lights(v["towing"], "masthead")) == 2
    assert len(_lights(v["towing200"], "masthead")) == 3
    assert [l["color"] for l in v["power7"]["lights"]] == ["white"]                          # D010246
    assert [l["color"] for l in v["anchor"]["lights"]] == ["white"]                          # D010245A
    arcs = {a["kind"]: a["arc"] for a in D["schiffe"]["arcs"]}
    assert (arcs["masthead"], arcs["side"], arcs["stern"]) == (225, 112.5, 135)               # D010244


def test_day_shapes_match_catalogue():
    s = by_id("tagzeichen")
    assert s["nuc"]["columns"] == [["ball", "ball"]]                 # D010237
    assert s["motorsail"]["columns"] == [["cone-down"]]               # D010238, D010239
    assert s["anchor"]["columns"] == [["ball"]]                       # A020605
    assert s["aground"]["columns"] == [["ball", "ball", "ball"]]
    assert s["ram"]["columns"] == [["ball", "diamond", "ball"]]
    assert s["cbd"]["columns"] == [["cylinder"]]
    assert s["fishing"]["columns"] == [["hourglass"]]


def test_sound_signals_match_catalogue():
    s = by_id("schall")
    assert s["stb"]["pattern"] == "s" and "Steuerbord" in s["stb"]["meaning"]          # D010262
    assert s["astern"]["pattern"] == "s s s"                                           # D010267
    assert s["overtake-stb"]["pattern"] == "l l s" and s["overtake-bb"]["pattern"] == "l l s s"   # D010266, D010268
    assert s["agree"]["pattern"] == "l s l s"                                          # D010270
    assert s["doubt"]["pattern"] == "s s s s s"                                        # D010269
    assert s["fog-way"]["pattern"] == "l" and s["fog-noway"]["pattern"] == "l l"        # D010271, D010272
    assert s["fog-restricted"]["pattern"] == "l s s" and "Segel" in s["fog-restricted"]["meaning"]  # D010264
    assert s["fog-pilot"]["pattern"] == "s s s s" and s["fog-anchor-warn"]["pattern"] == "s l s"   # D010261


# ------------------------------------------------------------------ API

def test_lights_endpoint_and_progress(client):
    r = client.get("/api/lights").json()
    assert set(r["units"]) == set(lights.UNITS) and r["progress"] == {}
    a = client.post("/api/lights/answer", json={"item": "seezeichen:north", "correct": True}).json()
    assert a["state"] == "right" and a["levelAfter"] == 2
    client.post("/api/lights/answer", json={"item": "schiffe-seite:power50", "correct": False})
    p = client.get("/api/lights").json()["progress"]
    assert p["seezeichen:north"]["state"] == "right" and p["schiffe-seite:power50"]["state"] == "wrong"


def test_lights_unknown_item_rejected(client):
    assert client.post("/api/lights/answer", json={"item": "seezeichen:nope", "correct": True}).status_code == 404


def test_lights_answers_stay_out_of_catalogue_stats(client):
    client.post("/api/lights/answer", json={"item": "kennungen:Fl", "correct": True})
    s = client.get("/api/stats").json()
    assert s["totals"]["answers"] == 0
    d = client.get("/api/dashboard").json()
    assert d["totals"]["seen"] == 0


def test_lights_level_rises_only_when_due(client, clock):
    item = {"item": "tagzeichen:nuc", "correct": True}
    assert client.post("/api/lights/answer", json=item).json()["levelAfter"] == 2
    r = client.post("/api/lights/answer", json=item).json()      # same day, not due: no promotion
    assert r["levelAfter"] == 2 and r["state"] == "right"
    clock.advance(days=3)                                          # level 2 is due after 3 days
    assert client.post("/api/lights/answer", json=item).json()["state"] == "sure"


def test_lights_wrong_then_right_same_day_shows_right(client):
    client.post("/api/lights/answer", json={"item": "schall:stb", "correct": False})
    r = client.post("/api/lights/answer", json={"item": "schall:stb", "correct": True}).json()
    assert r["state"] == "right" and r["levelAfter"] == 1



# ------------------------------------------------------------------ source backing

ROOT = Path(__file__).resolve().parents[2]
SNAPSHOTS = {  # official texts stored in the repo (public law, § 5 UrhG)
    "https://www.gesetze-im-internet.de/seestro_1972/": ROOT / "sources" / "kvr",
    "https://www.gesetze-im-internet.de/seeschstro_1971/": ROOT / "sources" / "seeschstro",
    # International Code of Signals, US edition (US government work, public domain): one file
    "https://web.archive.org/web/20260308033921id_/https://msi.nga.mil/": ROOT / "sources" / "ics" / "pub102.txt",
}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _contains(text: str, quote: str) -> bool:
    """Quote fragments separated by "…" must appear in this order."""
    text, pos = _norm(text), 0
    for frag in [_norm(f) for f in quote.split("…") if _norm(f)]:
        i = text.find(frag, pos)
        if i < 0:
            return False
        pos = i + len(frag)
    return True


def _all_sources():
    for unit, d in D.items():
        for it in d["items"]:
            yield f"{unit}:{it['id']}", it.get("source"), True
            for extra in ("source2", "source3"):
                if it.get(extra):
                    yield f"{unit}:{it['id']} ({extra})", it[extra], True
        for r in d.get("rules", []):
            yield f"{unit}:rule {r['title']}", r.get("source"), True
        if "answering" in d:
            yield f"{unit}:answering", d["answering"].get("source"), True
        for t in d.get("terms", []):
            yield f"{unit}:term {t['term']}", t.get("source"), True
            if t.get("source2"):
                yield f"{unit}:term {t['term']} (2)", t["source2"], True
        for key in ("notesSource", "distressSource", "toneSource", "setSource", "substituteSource"):
            if key in d:
                yield f"{unit}:{key}", d[key], True


def test_every_item_and_term_is_backed_by_a_source():
    missing = [name for name, s, _ in _all_sources() if not s or not s.get("ref") or not s.get("quote")]
    assert not missing, missing


def test_law_quotes_appear_verbatim_in_the_official_text():
    checked = 0
    for name, s, _ in _all_sources():
        url = (s or {}).get("url") or ""
        for prefix, folder in SNAPSHOTS.items():
            if url.startswith(prefix):
                if folder.is_file():
                    page, text = folder.name, folder.read_text(encoding="utf-8")
                else:
                    page = url[len(prefix):].removesuffix(".html")
                    text = (folder / f"{page}.txt").read_text(encoding="utf-8")
                assert _contains(text, s["quote"]), f"{name}: quote not in {page}: {s['quote']!r}"
                checked += 1
    assert checked >= 60


def test_oesv_quotes_appear_in_the_catalogue_answers():
    qs = json.loads((ROOT / "data" / "questions.json").read_text(encoding="utf-8"))
    qs = {q["id"]: q for q in (qs["questions"] if isinstance(qs, dict) else qs)}
    checked = 0
    for name, s, _ in _all_sources():
        ref = (s or {}).get("ref", "")
        if ref.startswith("ÖSV-Fragenkatalog "):
            q = qs[ref.split()[-1]]
            texts = [q["question"]] + [o["text"] for o in q["options"] if o["correct"]]
            assert any(_contains(t, s["quote"]) for t in texts), f"{name}: {s['quote']!r} not in {q['id']}"
            checked += 1
    assert checked >= 15


def test_flags_match_catalogue_and_code():
    f = by_id("flaggen")
    letters = [i for i in f.values() if i["kind"] == "letter"]
    assert [i["letter"] for i in letters] == [chr(c) for c in range(ord("A"), ord("Z") + 1)]
    assert "Taucher" in f["A"]["meaning"] and f["A"]["shape"] == "swallowtail"             # D010235
    assert f["A"]["design"] == {"type": "hoistfly", "colors": ["white", "blue"]}
    assert f["L"]["design"]["colors"] == ["yellow", "black", "black", "yellow"]            # D010241 image
    assert "sofort zum Stehen" in f["L"]["meaning"]
    assert "gesund" in f["Q"]["meaning"] and f["Q"]["design"] == {"type": "solid", "color": "yellow"}   # A030511
    assert f["NC"]["flags"] == ["N", "C"] and "Seenot" in f["NC"]["meaning"]               # F010607, F010608A
    assert f["pos-gast"]["position"] == "Unter der Steuerbordsaling"                       # A030516
    assert f["pos-signal"]["position"] == "Unter der Backbordsaling"                       # A030514
    assert f["pos-stander"]["position"] == "Im Masttopp"                                   # A030517
    assert len(D["flaggen"]["numerals"]) == 10 and len(D["flaggen"]["substitutes"]) == 3


def test_translated_meanings_are_marked_and_backed_by_the_original():
    for it in D["flaggen"]["items"]:
        if it.get("translated"):
            assert "Pub. 102" in it["source"]["ref"] and it["source"]["quote"] == it["meaningEn"], it["id"]
