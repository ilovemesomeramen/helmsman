"""Generate and grade practice exams from the FB2 question pool.

Reference implementation of the sampling and grading rules. Standard library
only, so a later GUI/backend can import it directly (or port it 1:1).

    uv run scripts/exam.py generate --profile fb2_motor_segel --seed 7 --out exam.json
    uv run scripts/exam.py print exam.json            # readable exam, answer key at the end
    uv run scripts/exam.py grade exam.json answers.json

answers.json maps question id -> list of ticked option keys (original keys a-d,
not display positions), e.g. {"A010201A": ["b"], "C040502": ["b", "c"]}.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def load_pool(data_dir: Path = DATA) -> tuple[dict, dict, list[str]]:
    qdata = json.loads((data_dir / "questions.json").read_text(encoding="utf-8"))
    blueprints = json.loads((data_dir / "exam_blueprints.json").read_text(encoding="utf-8"))
    chapters = json.loads((data_dir / "chapters.json").read_text(encoding="utf-8"))["chapters"]
    return qdata, blueprints, [c["id"] for c in chapters]


def _pick_chapter(pool: list[dict], quota: int, limits: dict, rng: random.Random) -> tuple[list[dict], list[str]]:
    """Draw `quota` questions from one chapter.

    Families are visited in random order and the first acceptable question of
    each family is taken, subject to per-family / per-cluster / per-topic
    caps. Visiting *families* (not questions) uniformly means a question with
    three rewordings is not three times as likely as one without, and with a
    cluster cap of 1 a cluster is chosen with probability proportional to the
    number of distinct families in it. If the caps make the quota impossible,
    the topic cap and then the cluster cap are relaxed (reported back).
    """
    families: dict[str, list[dict]] = defaultdict(list)
    for q in pool:
        families[q["family"]].append(q)
    order = sorted(families)
    rng.shuffle(order)

    relaxed: list[str] = []
    caps = dict(limits)
    for attempt in range(3):
        chosen: list[dict] = []
        per_cluster: Counter = Counter()
        per_topic: Counter = Counter()
        for fam in order:
            if len(chosen) == quota:
                break
            q = rng.choice(families[fam])
            if per_cluster[q["cluster"]] >= caps["max_per_cluster"]:
                continue
            if caps["max_per_topic"] and per_topic[q["topic"]] >= caps["max_per_topic"]:
                continue
            chosen.append(q)
            per_cluster[q["cluster"]] += 1
            per_topic[q["topic"]] += 1
        if len(chosen) == quota:
            return chosen, relaxed
        if attempt == 0:
            caps["max_per_topic"] = None
            relaxed.append("max_per_topic")
        else:
            caps["max_per_cluster"] = quota
            relaxed.append("max_per_cluster")
    raise ValueError(f"chapter pool too small: need {quota}, have {len(families)} families")


def generate_exam(profile_id: str, seed: int | None = None, data_dir: Path = DATA,
                  include_flagged: bool = False, **limit_overrides) -> dict:
    qdata, blueprints, chapter_order = load_pool(data_dir)
    profile = next((p for p in blueprints["profiles"] if p["id"] == profile_id), None)
    if profile is None:
        raise ValueError(f"unknown profile {profile_id}; known: {[p['id'] for p in blueprints['profiles']]}")
    defaults = blueprints["sampling_defaults"]
    limits = {k: limit_overrides.get(k, defaults[k]) for k in ("max_per_cluster", "max_per_topic")}
    shuffle_options = limit_overrides.get("shuffle_options", defaults["shuffle_options"])

    if seed is None:
        seed = random.SystemRandom().randrange(2**31)
    rng = random.Random(seed)

    by_chapter: dict[str, list[dict]] = defaultdict(list)
    for q in qdata["questions"]:
        if not include_flagged and any(i["severity"] == "blocking" for i in q["issues"]):
            continue
        by_chapter[q["chapter"]].append(q)

    items, relaxed = [], {}
    for ch in chapter_order:
        quota = profile["quotas"].get(ch, 0)
        if not quota:
            continue
        chosen, rel = _pick_chapter(by_chapter[ch], quota, limits, rng)
        if rel:
            relaxed[ch] = rel
        rng.shuffle(chosen)
        for q in chosen:
            order = ["a", "b", "c", "d"]
            if shuffle_options and q["shuffle"]:
                rng.shuffle(order)
            items.append({"id": q["id"], "chapter": ch, "option_order": order})

    return {
        "profile": profile["id"],
        "profile_name": profile["name"],
        "seed": seed,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dataset": {k: qdata["meta"][k] for k in ("source_version", "source_sha256")},
        "limits": limits,
        "relaxed_limits": relaxed,
        "duration_minutes": profile["duration_minutes"],
        "questions": items,
    }


def grade_exam(exam: dict, answers: dict[str, list[str]], data_dir: Path = DATA) -> dict:
    """Grade with the official rule: a question is correct only if the set of
    ticked options equals the set of correct options exactly."""
    qdata, blueprints, _ = load_pool(data_dir)
    scoring = blueprints["scoring"]
    by_id = {q["id"]: q for q in qdata["questions"]}

    results, per_chapter = [], defaultdict(lambda: {"correct": 0, "total": 0})
    for item in exam["questions"]:
        q = by_id[item["id"]]
        given = sorted(set(answers.get(item["id"], [])))
        ok = given == sorted(q["correct"])
        results.append({"id": q["id"], "chapter": q["chapter"], "given": given,
                        "expected": q["correct"], "correct": ok})
        per_chapter[q["chapter"]]["total"] += 1
        per_chapter[q["chapter"]]["correct"] += ok

    total = len(results)
    correct = sum(r["correct"] for r in results)
    chapters = {}
    for ch, c in per_chapter.items():
        ratio = c["correct"] / c["total"]
        chapters[ch] = {**c, "ratio": round(ratio, 3), "passed": ratio >= scoring["pass_per_chapter_min_ratio"]}
    overall_ok = total > 0 and correct / total >= scoring["pass_overall_min_ratio"]
    return {
        "correct": correct,
        "total": total,
        "ratio": round(correct / total, 3) if total else 0.0,
        "passed": overall_ok and all(c["passed"] for c in chapters.values()),
        "chapters": chapters,
        "questions": results,
    }


def format_exam(exam: dict, with_key: bool = True, data_dir: Path = DATA) -> str:
    qdata, _, _ = load_pool(data_dir)
    by_id = {q["id"]: q for q in qdata["questions"]}
    lines = [f"{exam['profile_name']}  (seed {exam['seed']}, {len(exam['questions'])} Fragen, "
             f"{exam['duration_minutes']} min)", ""]
    key = []
    for n, item in enumerate(exam["questions"], start=1):
        q = by_id[item["id"]]
        opts = {o["key"]: o for o in q["options"]}
        lines.append(f"{n:>2}. [{q['chapter']}] {q['question']}")
        for img in q["images"]:
            lines.append(f"      (Abbildung: data/{img})")
        shown_correct = []
        for label, orig in zip("abcd", item["option_order"]):
            lines.append(f"      {label}) {opts[orig]['text']}")
            if opts[orig]["correct"]:
                shown_correct.append(label)
        lines.append("")
        key.append(f"{n:>2}. {', '.join(shown_correct):<10} ({q['id']})")
    if with_key:
        lines += ["", "Lösung (mehrere Antworten können richtig sein):", *key]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate", help="draw a new exam")
    g.add_argument("--profile", default="fb2_motor_segel")
    g.add_argument("--seed", type=int)
    g.add_argument("--out", type=Path, help="write exam JSON here (default: stdout)")
    g.add_argument("--max-per-cluster", type=int)
    g.add_argument("--max-per-topic", type=int)
    g.add_argument("--no-shuffle-options", action="store_true")
    p = sub.add_parser("print", help="print an exam as text")
    p.add_argument("exam", type=Path)
    p.add_argument("--no-key", action="store_true")
    r = sub.add_parser("grade", help="grade answers for an exam")
    r.add_argument("exam", type=Path)
    r.add_argument("answers", type=Path)
    args = ap.parse_args(argv)

    if args.cmd == "generate":
        overrides = {}
        if args.max_per_cluster is not None:
            overrides["max_per_cluster"] = args.max_per_cluster
        if args.max_per_topic is not None:
            overrides["max_per_topic"] = args.max_per_topic or None
        if args.no_shuffle_options:
            overrides["shuffle_options"] = False
        exam = generate_exam(args.profile, seed=args.seed, **overrides)
        text = json.dumps(exam, ensure_ascii=False, indent=1)
        if args.out:
            args.out.write_text(text + "\n", encoding="utf-8")
            print(f"wrote {args.out} ({len(exam['questions'])} questions, seed {exam['seed']})", file=sys.stderr)
        else:
            print(text)
    elif args.cmd == "print":
        print(format_exam(json.loads(args.exam.read_text(encoding="utf-8")), with_key=not args.no_key))
    elif args.cmd == "grade":
        res = grade_exam(json.loads(args.exam.read_text(encoding="utf-8")),
                         json.loads(args.answers.read_text(encoding="utf-8")))
        for ch, c in res["chapters"].items():
            print(f"  {ch}: {c['correct']:>2}/{c['total']:<2} {'ok' if c['passed'] else 'NICHT BESTANDEN (<50 %)'}")
        print(f"Gesamt {res['correct']}/{res['total']} = {res['ratio']:.0%} -> "
              f"{'BESTANDEN' if res['passed'] else 'NICHT BESTANDEN'}")


if __name__ == "__main__":
    main()
