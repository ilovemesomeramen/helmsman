"""FB2 Trainer API.

    uv run run.py            # serves API + built frontend on http://127.0.0.1:8000

Exams: the server owns the answer key and the clock. Questions go to the
browser without their key; grading happens on submit with the reference
grader (scripts/exam.py). A running exam has a deadline; reloading resumes it,
and it is submitted automatically once the deadline has passed.
"""

from __future__ import annotations

import dataclasses
import json
from collections import Counter
import random
import secrets
from datetime import date, datetime, timedelta

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import lights, srs
from .config import DATA, FRONTEND_DIST, Clock, db_path
from .content import content, exam_core
from .db import Store

VALID_KEYS = {"a", "b", "c", "d"}


class NewExam(BaseModel):
    profile: str = "fb2_motor_segel"


class SaveAnswer(BaseModel):
    selected: list[str] = Field(default_factory=list)
    flagged: bool | None = None


class LightsAnswer(BaseModel):
    item: str
    correct: bool


class Settings(BaseModel):
    examDate: date | None = None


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
            attempts.append((t.isoformat(), "exam", q["id"], fam, int(q["correct"]), None, row["id"], q["given"]))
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
            states = Counter(srs.state(cards.get(f)) for f in fams)
            seen = len(fams) - states["new"]
            due = sum(1 for f in fams if f in cards and cards[f].is_due(today))
            chapters.append({"id": ch["id"], "name": ch["name"], "part": ch["part"],
                             "families": len(fams), "seen": seen, "sure": states["sure"], "due": due,
                             "right": states["right"], "wrong": states["wrong"],
                             "mastery": round(states["sure"] / len(fams) * 100) if fams else 0})
        submitted = [exam_summary(r) for r in store.exams(status="submitted", limit=10)]
        open_exams = [expire_if_needed(request, r) for r in store.open_exams()]
        active = next((r for r in open_exams if r["status"] == "running"), None)
        return {
            "today": today.isoformat(),
            "totals": {k: sum(x[k] for x in chapters) for k in ("families", "seen", "sure", "due", "right", "wrong")},
            "chapters": chapters,
            "recentExams": submitted,
            "activeExam": {"id": active["id"], "profile": active["profile"]} if active else None,
            "countdown": countdown(store, c, cards, today),
        }

    def countdown(store: Store, c, cards: dict, today: date) -> dict | None:
        """Days to the exam and today's target of new question families.

        The target spreads the families still unseen at the start of today evenly over
        the days left (today included, exam day excluded), so it stays fixed during the day."""
        raw = store.setting("exam_date")
        if not raw:
            return None
        exam = date.fromisoformat(raw)
        days_left = (exam - today).days
        fams = [f for ch in c.families_by_chapter.values() for f in ch]
        first = store.first_answered()
        new_today = sum(1 for f in fams if first.get(f, "")[:10] == today.isoformat())
        unseen = sum(1 for f in fams if srs.state(cards.get(f)) == "new")
        target = -(-(unseen + new_today) // days_left) if days_left > 0 else None
        return {"examDate": raw, "daysLeft": days_left, "newToday": new_today, "dailyTarget": target}

    @app.put("/api/settings")
    def put_settings(body: Settings, request: Request):
        st(request).set_setting("exam_date", body.examDate.isoformat() if body.examDate else None)
        return {"examDate": st(request).setting("exam_date")}

    # ------------------------------------------------------------------ statistics
    @app.get("/api/stats")
    def stats(request: Request, days: int = 28):
        """Answer history: activity per day, hit rate per chapter and per self-assessment.

        Counts every recorded answer (practice and exam). The current state of each
        question family (neu/falsch/richtig/sicher) comes from /api/dashboard.
        """
        c, store = content(), st(request)
        today = request.app.state.clock.today()
        chapter_of = {f: ch for ch, fams in c.families_by_chapter.items() for f in fams}
        # Catalogue answers only; the lights module has its own progress view.
        rows = [r for r in store.attempts() if r["source"] in ("practice", "exam")]

        per_day: dict[str, list[int]] = {}
        per_chapter: dict[str, list[int]] = {}
        per_conf: dict[str, list[int]] = {k: [0, 0] for k in srs.CONFIDENCES}
        for r in rows:
            ok = int(r["correct"])
            d = per_day.setdefault(r["ts"][:10], [0, 0]); d[0] += 1; d[1] += ok
            ch = chapter_of.get(r["family"])
            if ch:
                x = per_chapter.setdefault(ch, [0, 0]); x[0] += 1; x[1] += ok
            if r["source"] == "practice" and r["confidence"] in per_conf:
                per_conf[r["confidence"]][0] += 1; per_conf[r["confidence"]][1] += ok

        days = max(7, min(days, 120))
        daily = []
        for i in range(days - 1, -1, -1):
            d = (today - timedelta(days=i)).isoformat()
            n, ok = per_day.get(d, [0, 0])
            daily.append({"date": d, "answers": n, "correct": ok})

        # Streak: consecutive days with answers, ending today (or yesterday if today is still open).
        streak, day = 0, today
        if day.isoformat() not in per_day:
            day -= timedelta(days=1)
        while day.isoformat() in per_day:
            streak += 1
            day -= timedelta(days=1)

        return {
            "today": today.isoformat(),
            "totals": {
                "answers": len(rows),
                "correct": sum(int(r["correct"]) for r in rows),
                "practice": sum(1 for r in rows if r["source"] == "practice"),
                "exam": sum(1 for r in rows if r["source"] == "exam"),
                "activeDays": len(per_day),
                "streak": streak,
                "todayAnswers": per_day.get(today.isoformat(), [0, 0])[0],
            },
            "daily": daily,
            "chapters": [{"id": ch["id"], "name": ch["name"], "answers": per_chapter.get(ch["id"], [0, 0])[0],
                          "correct": per_chapter.get(ch["id"], [0, 0])[1]} for ch in c.chapters],
            "confidence": [{"key": k, "answers": v[0], "correct": v[1]} for k, v in per_conf.items()],
            "calibration": calibration(rows, today),
        }

    def calibration(rows: list[dict], today, days: int = 14) -> dict:
        """How well the self-assessment predicts the outcome (practice answers with a rating).

        "sicher" counts as sure; "unsicher" and "geraten" count as not sure.
        match = sure & right + not sure & wrong; overconfidence = share of sure answers that were wrong.
        gamma = Goodman-Kruskal gamma between the ordinal rating (geraten < unsicher < sicher)
        and the outcome, -1..1 (0 = the rating says nothing about the outcome).
        """
        rated = [r for r in rows if r["source"] == "practice" and r["confidence"] in srs.CONFIDENCES]

        def summary(rs: list[dict]) -> dict:
            n = {(k, ok): 0 for k in srs.CONFIDENCES for ok in (0, 1)}
            for r in rs:
                n[(r["confidence"], int(r["correct"]))] += 1
            sr, sw = n[("sure", 1)], n[("sure", 0)]
            nr = n[("unsure", 1)] + n[("guess", 1)]
            nw = n[("unsure", 0)] + n[("guess", 0)]
            order = ("guess", "unsure", "sure")
            conc = disc = 0
            for i, lo in enumerate(order):
                for hi in order[i + 1:]:
                    conc += n[(hi, 1)] * n[(lo, 0)]
                    disc += n[(hi, 0)] * n[(lo, 1)]
            total = sr + sw + nr + nw
            return {
                "answers": total, "sureRight": sr, "sureWrong": sw, "notSureRight": nr, "notSureWrong": nw,
                "match": round((sr + nw) / total, 4) if total else None,
                "overconfidence": round(sw / (sr + sw), 4) if sr + sw else None,
                "underconfidence": round(nr / (nr + nw), 4) if nr + nw else None,
                "gamma": round((conc - disc) / (conc + disc), 4) if conc + disc else None,
            }

        per_day: dict[str, list[dict]] = {}
        for r in rated:
            per_day.setdefault(r["ts"][:10], []).append(r)
        daily = []
        for i in range(days - 1, -1, -1):
            d = (today - timedelta(days=i)).isoformat()
            x = summary(per_day.get(d, []))
            daily.append({"date": d, "answers": x["answers"], "match": x["match"], "overconfidence": x["overconfidence"]})
        return {**summary(rated), "daily": daily}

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
            answered = store.last_answered()                      # longest ago first, so rounds rotate
            pool = sorted((f for f in fams if f in cards and cards[f].last_result == "wrong"),
                          key=lambda f: answered.get(f, ""))
        else:
            pool = srs.practice_order(fams, cards, store.last_answered(), rng, today=today)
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
        store.add_attempts([(t.isoformat(), "practice", q["id"], fam, int(ok), body.confidence, None, given)])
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
            "counted": (not ok) or before.level == 0 or before.due is None or before.due <= today,
        }

    # ------------------------------------------------------------------ question catalogue
    def card_view(card: srs.Card | None, today: date) -> dict:
        if card is None or card.is_new:
            return {"state": "new", "level": 0, "due": None, "isDue": False, "seen": 0, "correct": 0, "wrong": 0,
                    "lastResult": None, "lastConfidence": None, "lastSeen": None}
        return {"state": srs.state(card), "level": card.level, "due": card.due.isoformat() if card.due else None,
                "isDue": card.is_due(today), "seen": card.seen, "correct": card.correct, "wrong": card.wrong,
                "lastResult": card.last_result, "lastConfidence": card.last_confidence,
                "lastSeen": card.last_seen.isoformat() if card.last_seen else None}

    @app.get("/api/questions")
    def question_list(request: Request):
        """The whole catalogue with the learning state of each question's family (key not included)."""
        c, store = content(), st(request)
        cards = store.cards()
        counts = store.answer_counts()
        items = []
        for q in c.questions:
            fam = q["family"]
            card = cards.get(fam)
            n, ok, last = counts.get(q["id"], (0, 0, None))
            items.append({
                "id": q["id"], "chapter": q["chapter"], "section": q["section"], "family": fam,
                "variant": q["variant"], "question": q["question"], "image": bool(q["images"]),
                "playable": fam in c.playable_families and q["id"] in c.playable_families[fam],
                "state": srs.state(card), "level": card.level if card else 0,
                "answers": n, "correct": ok, "lastAnswered": last,
            })
        return {"chapters": [{"id": ch["id"], "name": ch["name"]} for ch in c.chapters], "questions": items}

    @app.get("/api/questions/{qid}")
    def question_detail(qid: str, request: Request):
        """One question with its key, variants, similar questions and every answer given to its family."""
        c, store = content(), st(request)
        q = c.by_id.get(qid)
        if not q:
            raise HTTPException(404, "Unbekannte Frage")
        today = request.app.state.clock.today()
        fam = q["family"]
        playable = c.playable_families.get(fam, [])

        history = store.family_attempts([fam])
        exams: dict[str, dict | None] = {}
        for h in history:   # answers from exams before selections were recorded: take them from the exam
            if h["selected"] is None and h["exam_id"]:
                if h["exam_id"] not in exams:
                    exams[h["exam_id"]] = store.exam(h["exam_id"])
                row = exams[h["exam_id"]]
                if row:
                    h["selected"] = row["answers"].get(h["qid"])

        def brief(x: dict) -> dict:
            return {"id": x["id"], "variant": x["variant"], "question": x["question"], "playable": x["id"] in c.playable_families.get(x["family"], [])}

        public = c.public_question(q)
        return {
            "question": {
                **public,
                "section": q["section"],
                "variant": q["variant"],
                "options": [{"key": o["key"], "text": o["text"], "correct": o["correct"]} for o in q["options"]],
                "correct": q["correct"],
                "notes": [i["note"] for i in q.get("issues", [])],
                "playable": qid in playable,
            },
            "card": card_view(store.cards().get(fam), today),
            "variants": [brief(c.by_id[x]) for x in c.families[fam] if x != qid],
            "similar": [brief(c.by_id[c.families[f][0]]) for f in c.siblings(fam)],
            "history": [{"ts": h["ts"], "source": h["source"], "qid": h["qid"], "correct": bool(h["correct"]),
                         "confidence": h["confidence"], "examId": h["exam_id"], "selected": h["selected"]}
                        for h in history],
        }

    # ------------------------------------------------------------------ lights & signals
    @app.get("/api/lights")
    def lights_data(request: Request):
        store = st(request)
        today = request.app.state.clock.today()
        cards = store.cards()
        progress = {}
        for item in lights.item_ids():
            card = cards.get(lights.PREFIX + item)
            if card and not card.is_new:
                progress[item] = {"state": srs.state(card), "level": card.level, "due": card.due.isoformat() if card.due else None,
                                  "isDue": card.is_due(today), "seen": card.seen}
        return {"today": today.isoformat(), "units": lights.data(), "progress": progress}

    @app.post("/api/lights/answer")
    def lights_answer(body: LightsAnswer, request: Request):
        if body.item not in lights.item_ids():
            raise HTTPException(404, "Unbekanntes Element")
        store = st(request)
        t = now(request)
        today = t.date()
        fam = lights.PREFIX + body.item
        before = store.card(fam)
        # Recognition items carry no separate confidence: a right answer counts as sure.
        # Like catalogue questions, the level only rises when the item is due.
        after = srs.apply_practice(before, body.correct, "sure" if body.correct else None, today)
        if body.correct:  # the lights page shows the latest result, even before the item is due
            after = dataclasses.replace(after, last_result="right", last_confidence="sure")
        store.save_cards([after])
        store.add_attempts([(t.isoformat(), lights.SOURCE, body.item, fam, int(body.correct), None, None)])
        return {"state": srs.state(after), "levelBefore": before.level, "levelAfter": after.level,
                "dueInDays": (after.due - today).days}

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
