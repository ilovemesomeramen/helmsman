"""Consistency checks for the generated dataset.

    uv run scripts/validate.py

Checks
  * structural invariants of data/questions.json and data/groups.json
  * every image question has an image, every image file is referenced
  * answer keys and texts against the independent Anki export in sources/
  * every exam profile can be filled under the sampling constraints
Exits non-zero on any error; prints warnings for things worth a human look.
"""

from __future__ import annotations

import html
import json
import re
import sqlite3
import sys
import tempfile
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ANKI = ROOT / "sources" / "OeSV_FB2_Fragensammlung.apkg.zip"

errors: list[str] = []
warnings: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


def warn(msg: str) -> None:
    warnings.append(msg)


def load(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def norm(s: str) -> str:
    """Normalise for comparison with the Anki export (which loses symbol glyphs
    and inserts a space after line-break hyphens)."""
    s = re.sub(r"[√Ωα@]", "", s)
    s = re.sub(r"-\s+", "-", s)
    s = re.sub(r"\[\s+", "[", s)                    # "Ohm [ ]" after its Ω was lost
    s = re.sub(r"(\d) (?=[A-Za-z]\b)", r"\1", s)    # Anki drops the space in "5 A", "3 h" (PDF has it)
    return re.sub(r"\s+", " ", s).strip()


def check_structure(questions: list[dict], groups: dict, chapters: set[str]) -> None:
    ids = [q["id"] for q in questions]
    if len(set(ids)) != len(ids):
        err("duplicate ids")
    if [q["number"] for q in questions] != list(range(1, len(questions) + 1)):
        err("numbers not consecutive")
    for q in questions:
        where = q["id"]
        if q["chapter"] not in chapters:
            err(f"{where}: unknown chapter")
        if not (q["section"].startswith(q["chapter"]) and q["topic"].startswith(q["section"])):
            err(f"{where}: inconsistent hierarchy")
        if [o["key"] for o in q["options"]] != ["a", "b", "c", "d"]:
            err(f"{where}: option keys")
        if q["correct"] != [o["key"] for o in q["options"] if o["correct"]] or not q["correct"]:
            err(f"{where}: correct list mismatch")
        if not q["question"] or any(not o["text"] for o in q["options"]):
            err(f"{where}: empty text")
        if any(ch in q["question"] + "".join(o["text"] for o in q["options"]) for ch in "¥ƻĮ@"):
            err(f"{where}: unmapped glyph or stray character")
        if q["cluster"] is None or q["family"] not in groups["families"]:
            err(f"{where}: missing family/cluster")
        verdicts = defaultdict(set)
        for o in q["options"]:
            verdicts[o["text"]].add(o["correct"])
        if len(verdicts) < 4:
            blocking = any(i["severity"] == "blocking" for i in q["issues"])
            if any(len(v) > 1 for v in verdicts.values()) and not blocking:
                err(f"{where}: identical options with different verdicts; add a blocking known_issue")
            elif not q["issues"]:
                warn(f"{where}: duplicate option texts (add a known_issue in overrides.json): "
                     f"{[o['text'] for o in q['options']]}")

    in_clusters = Counter(qid for c in groups["clusters"] for qid in c["questions"])
    if set(in_clusters) != set(ids) or max(in_clusters.values()) != 1:
        err("every question must be in exactly one cluster")
    fam_members = Counter(qid for qs in groups["families"].values() for qid in qs)
    if set(fam_members) != set(ids) or max(fam_members.values()) != 1:
        err("every question must be in exactly one family")


# Wording that only makes sense with a figure. (Broader words such as
# "dargestellt" also occur in pure text questions like "Wie wird eine
# Kaltfront dargestellt?".)
IMAGE_HINT = re.compile(r"abgebildet|Abbildung|dargestellten|dieses (Tagzeichen|Symbol|Bauteil)|dieser vier", re.I)

# Questions the Anki export tags "Bild" although the PDF shows no figure
# (checked visually on the rendered pages).
ANKI_BILD_WITHOUT_FIGURE = {
    "C050301", "E020107", "E040302", "E080102", "E080103A", "E080103B", "E080105", "F060503",
}


def check_images(questions: list[dict]) -> None:
    referenced = set()
    for q in questions:
        for img in q["images"]:
            referenced.add(img)
            if not (DATA / img).is_file():
                err(f"{q['id']}: missing image file {img}")
        if IMAGE_HINT.search(q["question"]) and not q["images"]:
            warn(f"{q['id']}: question text hints at a figure but has no image: {q['question']!r}")
    on_disk = {f"images/{p.name}" for p in (DATA / "images").glob("*.png")}
    for orphan in sorted(on_disk - referenced):
        err(f"unreferenced image {orphan}")


def check_anki(questions: list[dict]) -> None:
    if not ANKI.is_file():
        warn("Anki export not found, skipping cross-check")
        return
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(ANKI) as z:
            z.extract("collection.anki2", tmp)
        db = sqlite3.connect(Path(tmp) / "collection.anki2")
        rows = db.execute("select tags, flds from notes").fetchall()
        db.close()
    anki = {}
    for tags, flds in rows:
        front, back = flds.split("\x1f")
        code = re.search(r'class="info">Frage [\d.]+ · (\S+)', back).group(1)
        text = html.unescape(re.sub(r"<[^>]+>", "", re.search(r'<div class="frage">(.*?)</div>', front, re.S).group(1)))
        opts = [html.unescape(re.sub(r"<[^>]+>", "", o)) for o in re.findall(r"<li>(.*?)</li>", front, re.S)]
        opts = [re.sub(r"^[a-d]\)", "", o) for o in opts]
        correct = re.search(r"Richtig: ([^<]*)", back).group(1).replace(" ", "").split(",")
        anki[code] = {"text": text, "opts": opts, "correct": correct, "bild": "Bild" in tags.split()}

    ours = {q["id"]: q for q in questions}
    if set(anki) != set(ours):
        err(f"id sets differ from Anki: only ours {sorted(set(ours) - set(anki))[:5]}, only Anki {sorted(set(anki) - set(ours))[:5]}")
    text_diffs = 0
    for qid, a in anki.items():
        q = ours.get(qid)
        if q is None:
            continue
        if a["correct"] != q["correct"]:
            err(f"{qid}: answer key differs from Anki ({q['correct']} vs {a['correct']})")
        fixed = bool(q["fixes"])
        if norm(a["text"]) != norm(q["question"]) and not fixed:
            text_diffs += 1
            warn(f"{qid}: question text differs from Anki: {q['question']!r} vs {a['text']!r}")
        for o, at in zip(q["options"], a["opts"]):
            if norm(at) != norm(o["text"]) and not fixed:
                text_diffs += 1
                warn(f"{qid}/{o['key']}: option text differs from Anki: {o['text']!r} vs {at!r}")
        # Anki's "Bild" tag is a keyword heuristic, the PDF is authoritative.
        if a["bild"] and not q["images"] and qid not in ANKI_BILD_WITHOUT_FIGURE:
            err(f"{qid}: Anki marks it as image question but no image was extracted")
    print(f"anki cross-check: {len(anki)} notes, answer keys compared, {text_diffs} text differences")


def check_blueprints(questions: list[dict], blueprints: dict) -> None:
    """Every quota must be satisfiable with at most one question per cluster."""
    clusters_per_chapter: dict[str, set] = defaultdict(set)
    for q in questions:
        clusters_per_chapter[q["chapter"]].add(q["cluster"])
    for p in blueprints["profiles"]:
        if sum(p["quotas"].values()) != p["total"]:
            err(f"profile {p['id']}: quotas do not add up to total")
        for ch, n in p["quotas"].items():
            avail = len(clusters_per_chapter[ch])
            if avail < n:
                err(f"profile {p['id']}: chapter {ch} needs {n} but only {avail} clusters exist")
            elif avail < 5 * n:
                warn(f"profile {p['id']}: chapter {ch} has only {avail} clusters for {n} questions")


def check_sampler(questions: list[dict], blueprints: dict, runs: int = 300) -> None:
    """Draw many exams and verify every sampling rule holds."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from exam import generate_exam  # noqa: E402

    by_id = {q["id"]: q for q in questions}
    for p in blueprints["profiles"]:
        relaxed = 0
        seen: set[str] = set()
        for seed in range(runs):
            exam = generate_exam(p["id"], seed=seed, data_dir=DATA)
            items = [by_id[i["id"]] for i in exam["questions"]]
            seen.update(q["id"] for q in items)
            if Counter(q["chapter"] for q in items) != Counter(p["quotas"]):
                err(f"sampler {p['id']} seed {seed}: quotas violated")
            if len({q["family"] for q in items}) != len(items):
                err(f"sampler {p['id']} seed {seed}: two questions from one family")
            if any(i["severity"] == "blocking" for q in items for i in q["issues"]):
                err(f"sampler {p['id']} seed {seed}: drew a question with a blocking issue")
            if exam["relaxed_limits"]:
                relaxed += 1
                continue
            if max(Counter(q["cluster"] for q in items).values()) > exam["limits"]["max_per_cluster"]:
                err(f"sampler {p['id']} seed {seed}: cluster cap violated")
            cap = exam["limits"]["max_per_topic"]
            if cap and max(Counter(q["topic"] for q in items).values()) > cap:
                err(f"sampler {p['id']} seed {seed}: topic cap violated")
            for item in exam["questions"]:
                if sorted(item["option_order"]) != ["a", "b", "c", "d"]:
                    err(f"sampler {p['id']} seed {seed}: bad option order")
                if not by_id[item["id"]]["shuffle"] and item["option_order"] != ["a", "b", "c", "d"]:
                    err(f"sampler {p['id']} seed {seed}: shuffled a no-shuffle question")
        if relaxed:
            warn(f"sampler {p['id']}: limits had to be relaxed in {relaxed}/{runs} exams")
        pool = sum(1 for q in questions if q["chapter"] in p["quotas"])
        print(f"sampler {p['id']}: {runs} exams ok, {len(seen)}/{pool} questions drawn at least once")


def main() -> None:
    qdata, groups, blueprints = load("questions.json"), load("groups.json"), load("exam_blueprints.json")
    chapters = {c["id"] for c in load("chapters.json")["chapters"]}
    questions = qdata["questions"]

    check_structure(questions, groups, chapters)
    check_images(questions)
    check_anki(questions)
    check_blueprints(questions, blueprints)
    if not errors:
        check_sampler(questions, blueprints)

    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    print(f"{len(questions)} questions, {len(errors)} errors, {len(warnings)} warnings")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
