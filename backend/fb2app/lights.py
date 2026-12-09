"""Learning module "Lichter & Signale": reference data and quiz item ids.

The data lives in data/lights/*.json (sourced from KVR, SeeSchStrO Anlage I, IALA and
the ÖSV catalogue). Quizzes are generated in the browser from this data; the server only
records answers so the items take part in spaced repetition like catalogue questions.

Item ids are "<unit>:<id>", stored as card family "L:<unit>:<id>" so they never collide
with catalogue families and stay out of the catalogue statistics.
"""

from __future__ import annotations

import json
from functools import lru_cache

from .config import DATA

UNITS = {
    "kennungen": "characteristics.json",
    "seezeichen": "marks.json",
    "schiffe": "vessels.json",
    "tagzeichen": "dayshapes.json",
    "schall": "sounds.json",
    "flaggen": "flags.json",
}
PREFIX = "L:"
SOURCE = "lights"


@lru_cache(maxsize=1)
def data() -> dict[str, dict]:
    return {unit: json.loads((DATA / "lights" / name).read_text(encoding="utf-8")) for unit, name in UNITS.items()}


@lru_cache(maxsize=1)
def item_ids() -> frozenset[str]:
    """All quiz items. Ship lights also have an aspect item per vessel ("Von wo siehst du es?")."""
    ids = {f"{unit}:{it['id']}" for unit, d in data().items() for it in d["items"]}
    ids |= {f"schiffe-seite:{it['id']}" for it in data()["schiffe"]["items"] if any(l["kind"] != "allround" for l in it["lights"])}
    return frozenset(ids)

