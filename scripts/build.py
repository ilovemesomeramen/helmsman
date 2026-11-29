"""Build the structured FB2 question dataset from the official OeSV PDF.

    uv run scripts/build.py

Reads
    sources/oesv_fragensammlung_fb2_v01a_230206.pdf   official question collection
    data/overrides.json                                hand-curated corrections
    data/chapters.json                                 chapter metadata
Writes
    data/questions.json    all questions (one record per question)
    data/groups.json       variant families and similarity clusters
    data/images/*.png      figures referenced by image questions

The PDF layout is fixed: every page holds up to five question slots, each with
the running number (bold) and the code in the left margin, the question text in
one column and four options (marker o/x, key a-d, text) below it. Figures sit
in a right-hand column next to their question.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "sources" / "oesv_fragensammlung_fb2_v01a_230206.pdf"
DATA = ROOT / "data"
IMAGES = DATA / "images"

SOURCE_VERSION = "v01a-FB2+_230206"
EXPECTED_QUESTIONS = 1412

# Two question families are "siblings" (same question template with one
# parameter changed, e.g. left- vs right-handed propeller) when they are in the
# same topic and their answer options are nearly identical.
SIBLING_OPTION_SIMILARITY = 0.85

CODE_RE = re.compile(r"^([A-Z])(\d{2})(\d{2})(\d{2})([A-Z]?)$")
NUMBER_RE = re.compile(r"^\d{1,3}(?:\.\d{3})?$")
HEADER_MAX_Y = 0  # header lines sit above the first number and never fall into a slot
FOOTER_MIN_Y = 790
IMAGE_MIN_X = 380


def fail(msg: str) -> None:
    sys.exit(f"BUILD FAILED: {msg}")


def join_lines(lines: list[str]) -> str:
    """Join wrapped lines. A line ending in '-' is a hyphenated compound
    ("GFK-" + "Rumpfs"), so the hyphen is kept and no space is inserted."""
    out = ""
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if not out:
            out = line
        elif out.endswith("-") and not out.endswith(" -"):
            out += line
        else:
            out += " " + line
    return re.sub(r"\s+", " ", out).strip()


def page_lines(page: pymupdf.Page, glyph_map: dict[str, str]) -> list[dict]:
    """Text lines of a page with position and dominant font info."""
    out = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = [s for s in line["spans"] if s["text"].strip()]
            if not spans:
                continue
            text = "".join(s["text"] for s in line["spans"])
            for bad, good in glyph_map.items():
                text = text.replace(bad, good)
            x0, y0, x1, y1 = line["bbox"]
            out.append({
                "text": text.strip(),
                "x": x0,
                "y": (y0 + y1) / 2,
                "font": spans[0]["font"],
                "size": spans[0]["size"],
            })
    return out


def parse_pdf(doc: pymupdf.Document, glyph_map: dict[str, str]) -> list[dict]:
    questions: list[dict] = []
    for page in doc:
        lines = [l for l in page_lines(page, glyph_map) if HEADER_MAX_Y < l["y"] < FOOTER_MIN_Y]
        codes = [l for l in lines if l["x"] < 50 and CODE_RE.match(l["text"]) and l["size"] < 8]
        if not codes:
            continue  # cover / introduction pages
        numbers = sorted(
            (l for l in lines if "Bold" in l["font"] and NUMBER_RE.match(l["text"]) and l["x"] < 80),
            key=lambda l: l["y"],
        )
        if len(numbers) != len(codes):
            fail(f"page {page.number + 1}: {len(numbers)} numbers vs {len(codes)} codes")

        images = [
            info for info in page.get_image_info()
            if info["bbox"][0] >= IMAGE_MIN_X and info["bbox"][3] - info["bbox"][1] > 5
        ]

        for i, num in enumerate(numbers):
            top = num["y"] - 10
            bottom = numbers[i + 1]["y"] - 10 if i + 1 < len(numbers) else FOOTER_MIN_Y
            slot = [l for l in lines if top <= l["y"] < bottom]

            code = [l["text"] for l in slot if l["x"] < 50 and CODE_RE.match(l["text"])]
            q_lines = sorted((l for l in slot if 75 <= l["x"] < 88), key=lambda l: l["y"])
            markers = sorted(
                (l for l in slot if l["x"] < 50 and l["text"] in ("o", "x")), key=lambda l: l["y"]
            )
            keys = sorted(
                (l for l in slot if 55 <= l["x"] < 75 and l["text"] in ("a", "b", "c", "d")),
                key=lambda l: l["y"],
            )
            o_lines = sorted((l for l in slot if 88 <= l["x"] < IMAGE_MIN_X), key=lambda l: l["y"])

            where = f"page {page.number + 1}, question {num['text']}"
            if len(code) != 1:
                fail(f"{where}: expected one code, got {code}")
            if len(markers) != 4 or [k["text"] for k in keys] != ["a", "b", "c", "d"]:
                fail(f"{where}: options malformed (markers={len(markers)}, keys={[k['text'] for k in keys]})")

            option_text: list[list[str]] = [[] for _ in range(4)]
            for l in o_lines:
                idx = max((j for j, m in enumerate(markers) if m["y"] <= l["y"] + 3), default=None)
                if idx is None:
                    fail(f"{where}: option text above first marker: {l['text']!r}")
                option_text[idx].append(l["text"])

            slot_images = [
                img["bbox"] for img in images
                if top <= (img["bbox"][1] + img["bbox"][3]) / 2 < bottom
            ]

            questions.append({
                "number": int(num["text"].replace(".", "")),
                "code": code[0],
                "question": join_lines([l["text"] for l in q_lines]),
                "options": [
                    {"key": "abcd"[j], "text": join_lines(option_text[j]), "correct": markers[j]["text"] == "x"}
                    for j in range(4)
                ],
                "pdf_page": page.number + 1,
                "image_bboxes": sorted(slot_images, key=lambda b: (b[1], b[0])),
            })
    return questions


def apply_text_fixes(by_id: dict[str, dict], fixes: list[dict]) -> None:
    for fix in fixes:
        q = by_id.get(fix["id"])
        if q is None:
            fail(f"text_fix for unknown id {fix['id']}")
        field = fix["field"]
        if field == "question":
            target, attr = q, "question"
        elif field.startswith("option:"):
            target, attr = q["options"]["abcd".index(field.split(":")[1])], "text"
        else:
            fail(f"text_fix {fix['id']}: unknown field {field}")
        if target[attr].count(fix["find"]) != 1:
            fail(f"text_fix {fix['id']} {field}: {fix['find']!r} found {target[attr].count(fix['find'])}x")
        target[attr] = target[attr].replace(fix["find"], fix["replace"])
        q.setdefault("fixes", []).append(f"{field}: {fix['reason']}")


def option_similarity(a: dict, b: dict) -> float:
    """Symmetric similarity of two option sets, independent of option order."""
    def one_way(x: list[str], y: list[str]) -> float:
        return sum(max(difflib.SequenceMatcher(None, s, t).ratio() for t in y) for s in x) / len(x)
    ta = [o["text"] for o in a["options"]]
    tb = [o["text"] for o in b["options"]]
    return min(one_way(ta, tb), one_way(tb, ta))


class UnionFind:
    def __init__(self, items):
        self.parent = {i: i for i in items}

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def build_clusters(questions: list[dict], overrides: dict) -> tuple[dict, list[dict]]:
    families: dict[str, list[str]] = defaultdict(list)
    for q in questions:
        families[q["family"]].append(q["id"])

    fam_questions: dict[str, list[dict]] = defaultdict(list)
    for q in questions:
        fam_questions[q["family"]].append(q)
    rep = {fam: qs[0] for fam, qs in fam_questions.items()}

    unlinked = {frozenset(u["families"]) for u in overrides.get("cluster_unlinks", [])}
    edges = []
    by_topic: dict[str, list[str]] = defaultdict(list)
    for fam in families:
        by_topic[rep[fam]["topic"]].append(fam)
    for fams in by_topic.values():
        fams.sort()
        for i, fa in enumerate(fams):
            for fb in fams[i + 1:]:
                if frozenset((fa, fb)) in unlinked:
                    continue
                pairs = [(qa, qb) for qa in fam_questions[fa] for qb in fam_questions[fb]]
                if any(qa["question"] == qb["question"] for qa, qb in pairs):
                    # e.g. "Zu welcher Gattung gehört die abgebildete Wolke?" with different pictures
                    edges.append({"families": [fa, fb], "score": 1.0, "source": "computed:identical_stem"})
                    continue
                score = max(option_similarity(qa, qb) for qa, qb in pairs)
                if score >= SIBLING_OPTION_SIMILARITY:
                    edges.append({"families": [fa, fb], "score": round(score, 3), "source": "computed:options"})
    for link in overrides.get("cluster_links", []):
        for fam in link["families"]:
            if fam not in families:
                fail(f"cluster_link references unknown family {fam}")
        edges.append({"families": link["families"], "score": None, "source": "curated", "reason": link["reason"]})

    uf = UnionFind(families)
    for e in edges:
        for other in e["families"][1:]:
            uf.union(e["families"][0], other)

    members: dict[str, list[str]] = defaultdict(list)
    for fam in families:
        members[uf.find(fam)].append(fam)

    clusters = []
    for root, fams in sorted(members.items()):
        fams.sort()
        fam_set = set(fams)
        clusters.append({
            "id": fams[0],
            "families": fams,
            "questions": sorted(qid for f in fams for qid in families[f]),
            "edges": [e for e in edges if e["families"][0] in fam_set],
        })
    return dict(sorted(families.items())), clusters


def render_images(doc: pymupdf.Document, questions: list[dict]) -> None:
    for old in IMAGES.glob("*.png"):
        old.unlink()
    for q in questions:
        bboxes = q.pop("image_bboxes")
        q["images"] = []
        for n, bbox in enumerate(bboxes, start=1):
            name = f"{q['id']}.png" if len(bboxes) == 1 else f"{q['id']}-{n}.png"
            pix = doc[q["source"]["pdf_page"] - 1].get_pixmap(clip=pymupdf.Rect(bbox), dpi=200)
            pix.save(IMAGES / name)
            q["images"].append(f"images/{name}")


def main() -> None:
    overrides = json.loads((DATA / "overrides.json").read_text(encoding="utf-8"))
    chapters = {c["id"]: c for c in json.loads((DATA / "chapters.json").read_text(encoding="utf-8"))["chapters"]}
    glyph_map = {k: v for k, v in overrides["glyph_map"].items() if not k.startswith("_")}

    pdf_bytes = PDF.read_bytes()
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    raw = parse_pdf(doc, glyph_map)

    if len(raw) != EXPECTED_QUESTIONS:
        fail(f"expected {EXPECTED_QUESTIONS} questions, parsed {len(raw)}")
    if [q["number"] for q in raw] != list(range(1, len(raw) + 1)):
        fail("question numbers are not consecutive")

    family_override = {o["id"]: o for o in overrides.get("family_overrides", [])}
    no_shuffle_ids = set(overrides.get("no_shuffle", {}).get("ids", []))

    questions = []
    for r in raw:
        m = CODE_RE.match(r["code"])
        chapter, sec, topic, _, variant = m.groups()
        base = r["code"][:7]
        q = {
            "id": r["code"],
            "number": r["number"],
            "chapter": chapter,
            "section": f"{chapter}{sec}",
            "topic": f"{chapter}{sec}{topic}",
            "family": base,
            "variant": variant or None,
            "question": r["question"],
            "options": r["options"],
            "correct": [o["key"] for o in r["options"] if o["correct"]],
            "images": [],
            "shuffle": True,
            "cluster": None,
            "fixes": [],
            "issues": [],
            "source": {"pdf_page": r["pdf_page"], "printed_page": r["pdf_page"] - 2},
            "image_bboxes": r["image_bboxes"],
        }
        if chapter not in chapters:
            fail(f"{q['id']}: unknown chapter {chapter}")
        if not q["correct"]:
            fail(f"{q['id']}: no correct option")
        if q["id"] in family_override:
            o = family_override[q["id"]]
            q["family"] = o["family"]
            q.setdefault("fixes", []).append(f"family: {o['reason']}")
        if q["id"] in no_shuffle_ids or all(re.fullmatch(r"\d", o["text"]) for o in q["options"]):
            q["shuffle"] = False
        questions.append(q)

    by_id = {q["id"]: q for q in questions}
    if len(by_id) != len(questions):
        fail("duplicate question ids")
    for fid in family_override:
        if fid not in by_id:
            fail(f"family_override for unknown id {fid}")
    apply_text_fixes(by_id, overrides.get("text_fixes", []))
    for issue in overrides.get("known_issues", []):
        if issue["id"] not in by_id:
            fail(f"known_issue for unknown id {issue['id']}")
        if issue["severity"] not in ("blocking", "info"):
            fail(f"known_issue {issue['id']}: severity must be 'blocking' or 'info'")
        by_id[issue["id"]]["issues"].append({"severity": issue["severity"], "note": issue["note"]})

    families, clusters = build_clusters(questions, overrides)
    for c in clusters:
        for qid in c["questions"]:
            by_id[qid]["cluster"] = c["id"]

    IMAGES.mkdir(parents=True, exist_ok=True)
    render_images(doc, questions)

    meta = {
        "title": "OeSV Fragensammlung FB 2 – Motor- und Segelantrieb",
        "source_pdf": str(PDF.relative_to(ROOT)),
        "source_version": SOURCE_VERSION,
        "source_sha256": hashlib.sha256(pdf_bytes).hexdigest(),
        "generated_by": "scripts/build.py",
        "question_count": len(questions),
        "note": "Grundsätzlich gilt, dass MINDESTENS 1 Antwort richtig ist, es können aber auch mehrere oder alle vier Antworten richtig sein.",
    }
    (DATA / "questions.json").write_text(
        json.dumps({"meta": meta, "questions": questions}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    (DATA / "groups.json").write_text(
        json.dumps({
            "meta": {
                "generated_by": "scripts/build.py",
                "sibling_option_similarity": SIBLING_OPTION_SIMILARITY,
                "family_count": len(families),
                "cluster_count": len(clusters),
            },
            "families": families,
            "clusters": clusters,
        }, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )

    multi = [c for c in clusters if len(c["families"]) > 1]
    n_img = sum(1 for q in questions if q["images"])
    print(f"questions: {len(questions)}  families: {len(families)}  clusters: {len(clusters)} "
          f"({len(multi)} with siblings)  image questions: {n_img}  "
          f"no-shuffle: {sum(not q['shuffle'] for q in questions)}  fixed: {sum(bool(q['fixes']) for q in questions)}")


if __name__ == "__main__":
    main()
