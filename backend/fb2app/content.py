"""Read-only question content: questions, groups, chapters, exam blueprints.

The exam sampler and grader are the reference implementation in
scripts/exam.py, loaded in place (scripts/validate.py imports it by name, so it
must stay where it is). Its pool loader is cached so the 1.2 MB question file is
read once per process.
"""

from __future__ import annotations

import functools
import importlib.util
import json
from dataclasses import dataclass, field
from types import ModuleType

from .config import DATA, SCRIPTS


@functools.lru_cache(maxsize=1)
def exam_core() -> ModuleType:
    spec = importlib.util.spec_from_file_location("fb2_exam_core", SCRIPTS / "exam.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    mod.load_pool = functools.lru_cache(maxsize=4)(mod.load_pool)
    return mod


@dataclass
class Content:
    meta: dict
    questions: list[dict]
    by_id: dict[str, dict]
    chapters: list[dict]
    chapter_names: dict[str, str]
    blueprints: dict
    profiles: dict[str, dict]
    families: dict[str, list[str]]
    family_of: dict[str, str]
    cluster_of_family: dict[str, str]
    families_of_cluster: dict[str, list[str]]
    playable_families: dict[str, list[str]] = field(default_factory=dict)   # family -> playable qids
    families_by_chapter: dict[str, list[str]] = field(default_factory=dict)  # playable only

    # ------------------------------------------------------------------ helpers
    def family_chapter(self, family: str) -> str:
        return self.by_id[self.families[family][0]]["chapter"]

    def siblings(self, family: str) -> list[str]:
        """Other families in the same similarity cluster."""
        return [f for f in self.families_of_cluster[self.cluster_of_family[family]] if f != family]

    def public_question(self, q: dict, order: list[str] | None = None) -> dict:
        """A question as sent to the browser before it is answered (no key)."""
        opts = {o["key"]: o["text"] for o in q["options"]}
        keys = order or [o["key"] for o in q["options"]]
        fam = q["family"]
        return {
            "id": q["id"],
            "chapter": q["chapter"],
            "chapterName": self.chapter_names[q["chapter"]],
            "question": q["question"],
            "image": f"/images/{q['images'][0].split('/')[-1]}" if q["images"] else None,
            "options": [{"key": k, "text": opts[k]} for k in keys],
            "family": fam,
            "variants": len(self.families[fam]),
            "siblings": len(self.families_of_cluster[self.cluster_of_family[fam]]),
            "page": q["source"]["printed_page"],
        }


def _blocking(q: dict) -> bool:
    return any(i["severity"] == "blocking" for i in q.get("issues", []))


@functools.lru_cache(maxsize=1)
def content() -> Content:
    qdata = json.loads((DATA / "questions.json").read_text(encoding="utf-8"))
    groups = json.loads((DATA / "groups.json").read_text(encoding="utf-8"))
    chapters = json.loads((DATA / "chapters.json").read_text(encoding="utf-8"))["chapters"]
    blueprints = json.loads((DATA / "exam_blueprints.json").read_text(encoding="utf-8"))

    questions = qdata["questions"]
    by_id = {q["id"]: q for q in questions}
    families = groups["families"]
    family_of = {qid: fam for fam, qids in families.items() for qid in qids}
    cluster_of_family: dict[str, str] = {}
    families_of_cluster: dict[str, list[str]] = {}
    for c in groups["clusters"]:
        families_of_cluster[c["id"]] = list(c["families"])
        for f in c["families"]:
            cluster_of_family[f] = c["id"]

    playable: dict[str, list[str]] = {}
    for fam, qids in families.items():
        ok = [qid for qid in qids if not _blocking(by_id[qid])]
        if ok:
            playable[fam] = ok
    by_chapter: dict[str, list[str]] = {c["id"]: [] for c in chapters}
    for fam in sorted(playable):
        by_chapter[by_id[playable[fam][0]]["chapter"]].append(fam)

    return Content(
        meta=qdata["meta"],
        questions=questions,
        by_id=by_id,
        chapters=chapters,
        chapter_names={c["id"]: c["name"] for c in chapters},
        blueprints=blueprints,
        profiles={p["id"]: p for p in blueprints["profiles"]},
        families=families,
        family_of=family_of,
        cluster_of_family=cluster_of_family,
        families_of_cluster=families_of_cluster,
        playable_families=playable,
        families_by_chapter=by_chapter,
    )
