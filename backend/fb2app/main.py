"""FB2 Trainer API.

    uv run run.py            # serves API + built frontend on http://127.0.0.1:8000

Exams: the server owns the answer key and the clock. Questions go to the
browser without their key; grading happens on submit with the reference
grader (scripts/exam.py). A running exam has a deadline; reloading resumes it,
and it is submitted automatically once the deadline has passed.
"""

from __future__ import annotations

import json
import random
import secrets
from datetime import datetime, timedelta

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import srs
from .config import DATA, FRONTEND_DIST, Clock, db_path
from .content import content, exam_core
from .db import Store

VALID_KEYS = {"a", "b", "c", "d"}


class NewExam(BaseModel):
    profile: str = "fb2_motor_segel"


class SaveAnswer(BaseModel):
    selected: list[str] = Field(default_factory=list)
    flagged: bool | None = None


class PracticeAnswer(BaseModel):
    id: str
    selected: list[str]
    confidence: str | None = None


def create_app(store: Store | None = None, clock: Clock | None = None) -> FastAPI:
    app = FastAPI(title="FB2 Trainer", docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.store = store or Store(db_path())
    app.state.clock = clock or Clock()

    def st(request: Request) -> Store:
        return request.app.state.store

    def now(request: Request) -> datetime:
        return request.app.state.clock.now()

    # ------------------------------------------------------------------ helpers
    def exam_or_404(request: Request, exam_id: str) -> dict:
        row = st(request).exam(exam_id)
        if not row:
            raise HTTPException(404, "Prüfung nicht gefunden")
        return expire_if_needed(request, row)

    def expire_if_needed(request: Request, row: dict) -> dict:
        if row["status"] == "running" and row["deadline"] and now(request) >= datetime.fromisoformat(row["deadline"]):
            return submit_exam(request, row)
        return row

    def submit_exam(request: Request, row: dict) -> dict:
        c, core, store = content(), exam_core(), st(request)
        result = core.grade_exam(row["payload"], row["answers"], data_dir=DATA)
        t = now(request)
        today = t.date()
        cards = store.cards()
        changed: dict[str, srs.Card] = {}
        attempts = []
        # Unanswered questions carry no information about what is known, so
        # they leave the repetition schedule untouched.
        answered = [q for q in result["questions"] if q["given"]]
        for q in answered:
            fam = c.family_of[q["id"]]
            card = changed.get(fam) or cards.get(fam) or srs.Card(family=fam)
            changed[fam] = srs.apply_exam(card, q["correct"], today)
            attempts.append((t.isoformat(), "exam", q["id"], fam, int(q["correct"]), None, row["id"]))
        for q in answered:
            if not q["correct"]:
                for sib in c.siblings(c.family_of[q["id"]]):
                    base = changed.get(sib) or cards.get(sib)
                    if base:
                        changed[sib] = srs.pull_sibling(base, today)
        store.save_cards(list(changed.values()))
        store.add_attempts(attempts)
        store.update_exam(row["id"], status="submitted", submitted_at=t.isoformat(), result=result)
        return store.exam(row["id"])

    def exam_view(request: Request, row: dict) -> dict:
        c = content()
        profile = c.profiles[row["payload"]["profile"]]
        questions = []
        for i, item in enumerate(row["payload"]["questions"]):
            pq = c.public_question(c.by_id[item["id"]], item["option_order"])
            pq["index"] = i
            questions.append(pq)
        remaining = None
        if row["status"] == "running":
            remaining = max(0, int((datetime.fromisoformat(row["deadline"]) - now(request)).total_seconds()))
        view = {
            "id": row["id"],
            "status": row["status"],
            "profile": profile_view(profile),
            "startedAt": row["started_at"],
            "submittedAt": row["submitted_at"],
            "remainingSeconds": remaining,
            "questions": questions,
            "answers": row["answers"],
            "flagged": row["flagged"],
        }
        if row["status"] == "submitted":
            view["result"] = row["result"]
            started = datetime.fromisoformat(row["started_at"])
            view["usedSeconds"] = int((datetime.fromisoformat(row["submitted_at"]) - started).total_seconds())
        return view

    def profile_view(p: dict) -> dict:
        sc = content().blueprints["scoring"]
        return {"id": p["id"], "name": p["name"], "description": p["description"], "total": p["total"],
                "durationMinutes": p["duration_minutes"], "quotas": p["quotas"],
                "passOverall": sc["pass_overall_min_ratio"], "passPerChapter": sc["pass_per_chapter_min_ratio"]}

    def exam_summary(row: dict) -> dict:
        r = row["result"]
        failed = [ch for ch, v in r["chapters"].items() if not v["passed"]]
        return {"id": row["id"], "profile": row["profile"], "submittedAt": row["submitted_at"],
                "correct": r["correct"], "total": r["total"], "ratio": r["ratio"], "passed": r["passed"],
                "failedChapters": failed}

    # ------------------------------------------------------------------ meta
    @app.get("/api/meta")
    def meta():
        c = content()
        per_chapter = {ch["id"]: {"questions": 0, "families": len(c.families_by_chapter[ch["id"]])} for ch in c.chapters}
        for q in c.questions:
            per_chapter[q["chapter"]]["questions"] += 1
        return {
            "dataset": {"version": c.meta["source_version"], "questions": len(c.questions),
                        "families": len(c.playable_families)},
            "chapters": [{**ch, **per_chapter[ch["id"]]} for ch in c.chapters],
            "profiles": [profile_view(p) for p in c.profiles.values()],
            "srs": {"intervals": srs.INTERVAL_DAYS, "unsureDays": srs.UNSURE_DAYS, "sureLevel": srs.SURE_LEVEL},
        }

    # ------------------------------------------------------------------ dashboard
    @app.get("/api/dashboard")
    def dashboard(request: Request):
        c, store = content(), st(request)
        today = request.app.state.clock.today()
        cards = store.cards()
        chapters = []
        for ch in c.chapters:
            fams = c.families_by_chapter[ch["id"]]
            seen = sum(1 for f in fams if f in cards and not cards[f].is_new)
            sure = sum(1 for f in fams if f in cards and cards[f].is_sure)
            due = sum(1 for f in fams if f in cards and cards[f].is_due(today))
            chapters.append({"id": ch["id"], "name": ch["name"], "part": ch["part"],
                             "families": len(fams), "seen": seen, "sure": sure, "due": due,
                             "mastery": round(sure / len(fams) * 100) if fams else 0})
        submitted = [exam_summary(r) for r in store.exams(status="submitted", limit=10)]
        open_exams = [expire_if_needed(request, r) for r in store.open_exams()]
        active = next((r for r in open_exams if r["status"] == "running"), None)
        return {
            "today": today.isoformat(),
            "totals": {"families": sum(x["families"] for x in chapters), "seen": sum(x["seen"] for x in chapters),
                       "sure": sum(x["sure"] for x in chapters), "due": sum(x["due"] for x in chapters)},
            "chapters": chapters,
            "recentExams": submitted,
            "activeExam": {"id": active["id"], "profile": active["profile"]} if active else None,
        }

    # ------------------------------------------------------------------ exams
    @app.post("/api/exams")
    def new_exam(body: NewExam, request: Request):
        c, store = content(), st(request)
        if body.profile not in c.profiles:
            raise HTTPException(400, f"Unbekanntes Profil {body.profile}")
        for r in store.open_exams():
            store.update_exam(r["id"], status="abandoned")
        payload = exam_core().generate_exam(body.profile, data_dir=DATA)
        t = now(request)
        exam_id = secrets.token_hex(6)
        store.insert_exam({"id": exam_id, "profile": body.profile, "seed": payload["seed"], "status": "running",
                           "created_at": t.isoformat(), "payload": json.dumps(payload, ensure_ascii=False)})
        deadline = t + timedelta(minutes=c.profiles[body.profile]["duration_minutes"])
        store.update_exam(exam_id, started_at=t.isoformat(), deadline=deadline.isoformat())
        return exam_view(request, store.exam(exam_id))

    @app.get("/api/exams")
    def list_exams(request: Request, limit: int = 20):
        return [exam_summary(r) for r in st(request).exams(status="submitted", limit=limit)]

    @app.get("/api/exams/{exam_id}")
    def get_exam(exam_id: str, request: Request):
        return exam_view(request, exam_or_404(request, exam_id))

    @app.put("/api/exams/{exam_id}/answers/{qid}")
    def save_answer(exam_id: str, qid: str, body: SaveAnswer, request: Request):
        row = exam_or_404(request, exam_id)
        if row["status"] != "running":
            return JSONResponse(status_code=409, content={"detail": "Die Prüfung ist bereits abgegeben.",
                                                          "status": row["status"]})
        if qid not in {q["id"] for q in row["payload"]["questions"]}:
            raise HTTPException(404, "Frage gehört nicht zu dieser Prüfung")
        if not set(body.selected) <= VALID_KEYS:
            raise HTTPException(422, "Ungültige Antwortschlüssel")
        answers = dict(row["answers"])
        answers[qid] = sorted(set(body.selected))
        flagged = set(row["flagged"])
        if body.flagged is not None:
            (flagged.add if body.flagged else flagged.discard)(qid)
        st(request).update_exam(exam_id, answers=answers, flagged=sorted(flagged))
        return {"ok": True, "savedAt": now(request).isoformat()}

    @app.post("/api/exams/{exam_id}/submit")
    def submit(exam_id: str, request: Request):
        row = exam_or_404(request, exam_id)
        if row["status"] == "running":
            row = submit_exam(request, row)
        elif row["status"] != "submitted":
            raise HTTPException(409, "Diese Prüfung kann nicht abgegeben werden")
        return exam_view(request, row)

    # ------------------------------------------------------------------ practice
    @app.get("/api/practice/session")
    def practice_session(request: Request, mode: str = "chapter", chapter: str | None = None, size: int = 10):
        c, store = content(), st(request)
        today = request.app.state.clock.today()
        cards = store.cards()
        if mode == "chapter":
            if chapter not in c.families_by_chapter:
                raise HTTPException(400, "Sachgebiet fehlt oder ist unbekannt")
            fams = c.families_by_chapter[chapter]
        elif mode in ("due", "wrong"):
            fams = [f for ch in c.families_by_chapter.values() for f in ch]
        else:
            raise HTTPException(400, f"Unbekannter Modus {mode}")
        rng = random.Random()
        due = sorted((f for f in fams if f in cards and cards[f].is_due(today)), key=lambda f: cards[f].due)
        if mode == "due":
            pool = due
        elif mode == "wrong":
            pool = sorted((f for f in fams if f in cards and cards[f].last_result == "wrong"),
                          key=lambda f: cards[f].last_seen, reverse=True)
        else:
            new = [f for f in fams if f not in cards or cards[f].is_new]
            rng.shuffle(new)
            rest = sorted((f for f in fams if f in cards and not cards[f].is_new and not cards[f].is_due(today)),
                          key=lambda f: (cards[f].level, cards[f].due))
            pool = due + new + rest
        chosen, used_clusters = [], set()
        for f in pool:
            cl = c.cluster_of_family[f]
            if cl in used_clusters:
                continue
            used_clusters.add(cl)
            chosen.append(f)
            if len(chosen) >= max(1, min(size, 50)):
                break
        items = []
        for f in chosen:
            q = c.public_question(c.by_id[rng.choice(c.playable_families[f])])
            q["level"] = cards[f].level if f in cards else 0
            items.append(q)
        return {"mode": mode, "chapter": chapter, "available": len(pool), "questions": items}

    @app.post("/api/practice/answer")
    def practice_answer(body: PracticeAnswer, request: Request):
        c, store = content(), st(request)
        q = c.by_id.get(body.id)
        if not q or q["family"] not in c.playable_families:
            raise HTTPException(404, "Unbekannte Frage")
        if not set(body.selected) <= VALID_KEYS or not body.selected:
            raise HTTPException(422, "Bitte mindestens eine Antwort wählen")
        if body.confidence is not None and body.confidence not in srs.CONFIDENCES:
            raise HTTPException(422, "Ungültige Sicherheit")
        t = now(request)
        today = t.date()
        fam = c.family_of[q["id"]]
        before = store.card(fam)
        correct_keys = q["correct"]
        given = sorted(set(body.selected))
        ok = given == sorted(correct_keys)
        after = srs.apply_practice(before, ok, body.confidence, today)
        changed = [after]
        if not ok:
            for sib in c.siblings(fam):
                sc = store.card(sib)
                pulled = srs.pull_sibling(sc, today)
                if pulled != sc:
                    changed.append(pulled)
        store.save_cards(changed)
        store.add_attempts([(t.isoformat(), "practice", q["id"], fam, int(ok), body.confidence, None)])
        return {
            "correct": ok,
            "correctKeys": correct_keys,
            "extra": [k for k in given if k not in correct_keys],
            "missing": [k for k in correct_keys if k not in given],
            "levelBefore": before.level,
            "levelAfter": after.level,
            "due": after.due.isoformat(),
            "dueInDays": (after.due - today).days,
            "siblingsPulled": len(changed) - 1,
        }

    # ------------------------------------------------------------------ static files
    app.mount("/images", StaticFiles(directory=DATA / "images"), name="images")
    if (FRONTEND_DIST / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404)
        candidate = (FRONTEND_DIST / path).resolve()
        if path and candidate.is_file() and FRONTEND_DIST.resolve() in candidate.parents:
            return FileResponse(candidate)
        index = FRONTEND_DIST / "index.html"
        if index.is_file():
            return FileResponse(index)
        return JSONResponse({"detail": "Frontend nicht gebaut: pnpm --dir frontend build"}, status_code=503)

    return app
