from fb2app.config import DATA
from fb2app.content import content, exam_core


def correct_answers(exam):
    by_id = content().by_id
    return {q["id"]: by_id[q["id"]]["correct"] for q in exam["questions"]}


def test_meta(client):
    m = client.get("/api/meta").json()
    assert m["dataset"]["questions"] == 1412
    assert {p["id"] for p in m["profiles"]} >= {"fb2_motor_segel", "fb2_motor"}
    assert sum(ch["questions"] for ch in m["chapters"]) == 1412


def test_empty_dashboard_is_honest(client):
    d = client.get("/api/dashboard").json()
    assert d["totals"]["seen"] == 0 and d["totals"]["sure"] == 0 and d["totals"]["due"] == 0
    assert d["recentExams"] == [] and d["activeExam"] is None
    assert all(ch["mastery"] == 0 and ch["seen"] == 0 for ch in d["chapters"])


def test_exam_does_not_leak_the_key(client):
    e = client.post("/api/exams", json={"profile": "fb2_motor_segel"}).json()
    assert e["status"] == "running" and len(e["questions"]) == 74
    assert e["remainingSeconds"] == 90 * 60
    assert "result" not in e
    for q in e["questions"]:
        assert set(q) >= {"id", "options", "question"}
        assert "correct" not in q and all(set(o) == {"key", "text"} for o in q["options"])


def test_full_exam_matches_reference_grader(client, clock):
    e = client.post("/api/exams", json={"profile": "fb2_motor_segel"}).json()
    key = correct_answers(e)
    wrong_ids = [q["id"] for q in e["questions"] if q["chapter"] == "B"][:3]
    answers = {}
    for qid, keys in key.items():
        sel = keys if qid not in wrong_ids else [k for k in "abcd" if k not in keys][:1]
        answers[qid] = sel
        r = client.put(f"/api/exams/{e['id']}/answers/{qid}", json={"selected": sel})
        assert r.status_code == 200
    clock.advance(minutes=40)
    res = client.post(f"/api/exams/{e['id']}/submit").json()
    assert res["status"] == "submitted" and res["usedSeconds"] == 40 * 60
    ref = exam_core().grade_exam({"questions": [{"id": q["id"]} for q in e["questions"]]}, answers, data_dir=DATA)
    assert res["result"]["correct"] == ref["correct"] == 71
    assert res["result"]["passed"] is False            # chapter B 1/4 < 50 %
    assert res["result"]["chapters"]["B"]["passed"] is False
    # wrong answers went into the repetition schedule
    d = client.get("/api/dashboard").json()
    assert d["recentExams"][0]["correct"] == 71
    assert d["totals"]["seen"] >= 71


def test_unanswered_exam_questions_do_not_enter_the_schedule(client, store):
    e = client.post("/api/exams", json={}).json()
    q0 = e["questions"][0]
    wrong = [k for k in "abcd" if k not in content().by_id[q0["id"]]["correct"]][:1]
    client.put(f"/api/exams/{e['id']}/answers/{q0['id']}", json={"selected": wrong})
    client.post(f"/api/exams/{e['id']}/submit")
    cards = store.cards()
    assert content().family_of[q0["id"]] in cards
    assert all(f == content().family_of[q0["id"]] or f in content().siblings(content().family_of[q0["id"]])
               for f in cards)


def test_resume_and_flags(client):
    e = client.post("/api/exams", json={}).json()
    qid = e["questions"][5]["id"]
    client.put(f"/api/exams/{e['id']}/answers/{qid}", json={"selected": ["b", "a"], "flagged": True})
    again = client.get(f"/api/exams/{e['id']}").json()
    assert again["answers"][qid] == ["a", "b"] and again["flagged"] == [qid]
    assert client.get("/api/dashboard").json()["activeExam"]["id"] == e["id"]


def test_expired_exam_is_submitted_automatically(client, clock):
    e = client.post("/api/exams", json={}).json()
    clock.advance(minutes=91)
    got = client.get(f"/api/exams/{e['id']}").json()
    assert got["status"] == "submitted" and got["result"]["correct"] == 0
    late = client.put(f"/api/exams/{e['id']}/answers/{e['questions'][0]['id']}", json={"selected": ["a"]})
    assert late.status_code == 409


def test_new_exam_abandons_the_open_one(client, store):
    first = client.post("/api/exams", json={}).json()
    client.post("/api/exams", json={})
    assert store.exam(first["id"])["status"] == "abandoned"


def test_invalid_answers_rejected(client):
    e = client.post("/api/exams", json={}).json()
    qid = e["questions"][0]["id"]
    assert client.put(f"/api/exams/{e['id']}/answers/{qid}", json={"selected": ["z"]}).status_code == 422
    assert client.put(f"/api/exams/{e['id']}/answers/NOPE", json={"selected": ["a"]}).status_code == 404


def test_practice_session_one_per_cluster_and_no_key(client):
    s = client.get("/api/practice/session", params={"mode": "chapter", "chapter": "A", "size": 25}).json()
    qs = s["questions"]
    assert len(qs) == 25 and all(q["chapter"] == "A" for q in qs)
    c = content()
    clusters = [c.cluster_of_family[q["family"]] for q in qs]
    assert len(set(clusters)) == len(clusters)
    assert all("correct" not in q for q in qs)


def test_blocking_question_never_practised():
    assert "D010271" not in content().playable_families


def test_practice_answer_schedules_and_pulls_siblings(client, store, clock):
    c = content()
    # A010203 and A010205 are siblings (right- vs left-handed propeller)
    assert "A010205" in c.siblings("A010203")
    right = c.by_id["A010205"]["correct"]
    r = client.post("/api/practice/answer", json={"id": "A010205", "selected": right, "confidence": "sure"}).json()
    assert r["correct"] and r["levelAfter"] == 2 and r["dueInDays"] == 3
    wrong = [k for k in "abcd" if k not in c.by_id["A010203"]["correct"]][:1]
    r = client.post("/api/practice/answer", json={"id": "A010203", "selected": wrong, "confidence": "sure"}).json()
    assert not r["correct"] and r["levelAfter"] == 1 and r["dueInDays"] == 1 and r["siblingsPulled"] == 1
    assert (store.card("A010205").due - clock.today()).days == 1
    due = client.get("/api/practice/session", params={"mode": "due"}).json()
    assert due["questions"] == []                      # nothing due today yet
    clock.advance(days=1)
    due = client.get("/api/practice/session", params={"mode": "due"}).json()
    assert len(due["questions"]) == 1                  # same cluster -> only one of the two per session


def test_practice_requires_a_selection(client):
    assert client.post("/api/practice/answer", json={"id": "A010101", "selected": []}).status_code == 422


def test_question_images_are_served(client):
    s = client.get("/api/practice/session", params={"mode": "chapter", "chapter": "A", "size": 50}).json()
    imgs = [q["image"] for q in s["questions"] if q["image"]] or ["/images/A020402.png"]
    r = client.get(imgs[0])
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"


def test_spa_fallback_does_not_swallow_api(client):
    assert client.get("/api/nope").status_code == 404


def _answer(client, qid, right: bool, confidence="sure"):
    c = content()
    key = c.by_id[qid]["correct"]
    sel = key if right else [k for k in "abcd" if k not in key][:1]
    return client.post("/api/practice/answer", json={"id": qid, "selected": sel, "confidence": confidence}).json()


def test_progress_moves_from_the_first_answer(client):
    """Answering distinct questions once each must show progress, even though nothing is 'sicher' yet."""
    c = content()
    fams = c.families_by_chapter["A"][:5]
    qids = [c.families[f][0] for f in fams]
    for i, q in enumerate(qids):
        _answer(client, q, right=i < 3, confidence="sure" if i < 2 else "unsure")
    d = client.get("/api/dashboard").json()
    a = next(ch for ch in d["chapters"] if ch["id"] == "A")
    assert (a["seen"], a["right"], a["wrong"], a["sure"]) == (5, 3, 2, 0)
    assert a["seen"] == a["right"] + a["wrong"] + a["sure"]
    assert d["totals"]["seen"] == 5 and d["totals"]["right"] == 3 and d["totals"]["wrong"] == 2


def test_sure_state_after_repeated_sure_answers(client, clock):
    q = content().families[content().families_by_chapter["B"][0]][0]
    _answer(client, q, right=True)                      # level 2
    clock.advance(days=3)
    _answer(client, q, right=True)                      # level 3 -> sicher
    b = next(ch for ch in client.get("/api/dashboard").json()["chapters"] if ch["id"] == "B")
    assert (b["sure"], b["right"], b["wrong"]) == (1, 0, 0)


def test_stats_counts_answers_days_and_confidence(client, clock):
    c = content()
    fams = c.families_by_chapter["C"][:4]
    _answer(client, c.families[fams[0]][0], True, "sure")
    _answer(client, c.families[fams[1]][0], False, "sure")
    clock.advance(days=1)
    _answer(client, c.families[fams[2]][0], True, "guess")
    _answer(client, c.families[fams[3]][0], False, "unsure")
    s = client.get("/api/stats").json()
    assert s["totals"] == {"answers": 4, "correct": 2, "practice": 4, "exam": 0, "activeDays": 2, "streak": 2, "todayAnswers": 2}
    assert s["daily"][-1] == {"date": clock.today().isoformat(), "answers": 2, "correct": 1}
    assert len(s["daily"]) == 28
    conf = {x["key"]: (x["answers"], x["correct"]) for x in s["confidence"]}
    assert conf == {"sure": (2, 1), "unsure": (1, 0), "guess": (1, 1)}
    ch = {x["id"]: (x["answers"], x["correct"]) for x in s["chapters"]}
    assert ch["C"] == (4, 2) and ch["A"] == (0, 0)
    clock.advance(days=2)                                # a day without answers breaks the streak
    assert client.get("/api/stats").json()["totals"]["streak"] == 0


def test_calibration_matrix_and_gamma(client, clock):
    c = content()
    fams = c.families_by_chapter["E"][:6]
    q = [c.families[f][0] for f in fams]
    _answer(client, q[0], True, "sure")       # sure & right
    _answer(client, q[1], True, "sure")       # sure & right
    _answer(client, q[2], False, "sure")      # sure & wrong  -> overconfident
    _answer(client, q[3], False, "unsure")    # not sure & wrong
    _answer(client, q[4], True, "guess")      # not sure & right -> underconfident
    _answer(client, q[5], False, "guess")     # not sure & wrong
    cal = client.get("/api/stats").json()["calibration"]
    assert (cal["sureRight"], cal["sureWrong"], cal["notSureRight"], cal["notSureWrong"]) == (2, 1, 1, 2)
    assert cal["answers"] == 6 and cal["match"] == round(4 / 6, 4)
    assert cal["overconfidence"] == round(1 / 3, 4) and cal["underconfidence"] == round(1 / 3, 4)
    # concordant: sure-right x (unsure-wrong + guess-wrong) = 2*2, unsure-right x guess-wrong = 0 -> 4
    # discordant: sure-wrong x guess-right = 1, unsure-wrong x guess-right = 1                -> 2
    assert cal["gamma"] == round((4 - 2) / (4 + 2), 4)
    assert len(cal["daily"]) == 14 and cal["daily"][-1]["date"] == clock.today().isoformat()
    assert cal["daily"][-1]["answers"] == 6 and cal["daily"][-1]["match"] == round(4 / 6, 4)
    assert all(d["answers"] == 0 and d["match"] is None for d in cal["daily"][:-1])
    assert "weekly" not in cal


def test_calibration_empty_is_null(client):
    cal = client.get("/api/stats").json()["calibration"]
    assert cal["answers"] == 0 and cal["match"] is None and cal["gamma"] is None


def test_chapter_practice_ranks_sure_wrong_over_not_due(client, store, clock):
    from datetime import timedelta
    from fb2app import srs
    c = content()
    fams = c.families_by_chapter["M"]
    later = clock.today() + timedelta(days=5)
    cards = [srs.Card(f, level=2, due=later, last_result="right", last_confidence="sure") for f in fams]
    bad = {fams[i] for i in (0, 20, 40, 60, 80)}                       # different clusters
    assert len({c.cluster_of_family[f] for f in bad}) == 5
    cards = [srs.Card(k.family, level=1, due=later, last_result="wrong", last_confidence="sure")
             if k.family in bad else k for k in cards]
    store.save_cards(cards)
    hits = 0
    for _ in range(5):
        s = client.get("/api/practice/session", params={"mode": "chapter", "chapter": "M", "size": 10}).json()
        assert len(s["questions"]) == 10
        hits += sum(q["family"] in bad for q in s["questions"])
    assert hits >= 15                                                   # 4:1 weight, nothing due → ≈ 25 of 50


def test_answered_question_moves_to_back_of_its_bucket(client, store, clock):
    from datetime import timedelta
    from fb2app import srs
    c = content()
    later = clock.today() + timedelta(days=5)
    store.save_cards([srs.Card(f, level=2, due=later, last_result="right", last_confidence="sure")
                      for f in c.families_by_chapter["M"]])
    for _ in range(3):
        first = client.get("/api/practice/session", params={"mode": "chapter", "chapter": "M", "size": 10}).json()["questions"][0]
        clock.advance(minutes=1)
        client.post("/api/practice/answer", json={"id": first["id"], "selected": c.by_id[first["id"]]["correct"], "confidence": "sure"})
        nxt = client.get("/api/practice/session", params={"mode": "chapter", "chapter": "M", "size": 10}).json()["questions"]
        assert first["family"] not in {q["family"] for q in nxt}


def test_wrong_mode_rotates_after_same_day_right_answers(client, store, clock):
    from datetime import timedelta
    from fb2app import srs
    c = content()
    fams = c.families_by_chapter["M"][:40]
    store.save_cards([srs.Card(f, level=1, due=clock.today() + timedelta(days=1), last_result="wrong",
                               last_confidence="sure") for f in fams])
    first = client.get("/api/practice/session", params={"mode": "wrong", "size": 10}).json()["questions"]
    for q in first:
        clock.advance(minutes=1)
        client.post("/api/practice/answer", json={"id": q["id"], "selected": c.by_id[q["id"]]["correct"], "confidence": "sure"})
    second = client.get("/api/practice/session", params={"mode": "wrong", "size": 10}).json()["questions"]
    assert not {q["family"] for q in first} & {q["family"] for q in second}


def test_practice_answer_reports_whether_it_counted(client):
    c = content()
    q = c.by_id["A010205"]
    first = client.post("/api/practice/answer", json={"id": "A010205", "selected": q["correct"], "confidence": "sure"}).json()
    again = client.post("/api/practice/answer", json={"id": "A010205", "selected": q["correct"], "confidence": "sure"}).json()
    assert first["counted"] is True and again["counted"] is False


def test_exam_countdown_needs_a_date(client):
    d = client.get("/api/dashboard").json()
    assert d["countdown"] is None
    assert client.put("/api/settings", json={"examDate": "nope"}).status_code == 422


def test_exam_countdown_daily_target_counts_new_questions(client, clock):
    c = content()
    assert client.put("/api/settings", json={"examDate": "2026-12-09"}).status_code == 200   # today 2026-12-01
    total = sum(len(f) for f in c.families_by_chapter.values())
    d = client.get("/api/dashboard").json()["countdown"]
    assert d == {"examDate": "2026-12-09", "daysLeft": 8, "newToday": 0, "dailyTarget": -(-total // 8)}
    fams = c.families_by_chapter["E"][:3]
    for f in fams:
        _answer(client, c.families[f][0], True, "sure")
    _answer(client, c.families[fams[0]][0], True, "sure")                 # repeat: not new
    d = client.get("/api/dashboard").json()["countdown"]
    assert d["newToday"] == 3 and d["dailyTarget"] == -(-total // 8)       # target fixed for the day
    clock.advance(days=1)
    d = client.get("/api/dashboard").json()["countdown"]
    assert (d["daysLeft"], d["newToday"], d["dailyTarget"]) == (7, 0, -(-(total - 3) // 7))
    clock.advance(days=7)
    d = client.get("/api/dashboard").json()["countdown"]
    assert d["daysLeft"] == 0 and d["dailyTarget"] is None                  # exam day


# ---------------------------------------------------------------------- question catalogue
def test_question_list_covers_the_catalogue_without_keys(client):
    r = client.get("/api/questions").json()
    assert len(r["questions"]) == 1412
    assert [c["id"] for c in r["chapters"]] == ["A", "B", "C", "D", "E", "F", "M", "S"]
    q = r["questions"][0]
    assert q["state"] == "new" and q["answers"] == 0 and q["lastAnswered"] is None
    assert all("correct" not in x or isinstance(x["correct"], int) for x in r["questions"])  # counts, not keys
    assert all("options" not in x for x in r["questions"])
    assert sum(1 for x in r["questions"] if not x["playable"]) == 1


def test_question_detail_shows_practice_and_exam_history(client):
    by_id = content().by_id
    right = by_id["A010205"]["correct"]
    wrong = [k for k in "abcd" if k not in right][:1]
    client.post("/api/practice/answer", json={"id": "A010205", "selected": wrong, "confidence": "sure"})
    client.post("/api/practice/answer", json={"id": "A010205", "selected": right, "confidence": "unsure"})

    d = client.get("/api/questions/A010205").json()
    assert d["question"]["correct"] == right
    assert [o["correct"] for o in d["question"]["options"]] == [o["key"] in right for o in d["question"]["options"]]
    assert [(h["correct"], h["selected"], h["confidence"]) for h in d["history"]] == \
        [(True, sorted(right), "unsure"), (False, wrong, "sure")]           # newest first
    assert d["card"]["state"] == "wrong" and d["card"]["seen"] == 2

    lst = {q["id"]: q for q in client.get("/api/questions").json()["questions"]}
    assert lst["A010205"]["answers"] == 2 and lst["A010205"]["correct"] == 1
    assert lst["A010205"]["state"] == "wrong"

    e = client.post("/api/exams", json={}).json()
    qid = e["questions"][0]["id"]
    sel = by_id[qid]["correct"]
    client.put(f"/api/exams/{e['id']}/answers/{qid}", json={"selected": sel})
    client.post(f"/api/exams/{e['id']}/submit")
    h = client.get(f"/api/questions/{qid}").json()["history"][0]
    assert h["source"] == "exam" and h["examId"] == e["id"] and h["selected"] == sorted(sel) and h["correct"]


def test_question_detail_lists_variants_and_similar(client):
    c = content()
    fam = next(f for f, q in c.families.items() if len(q) > 1)
    d = client.get(f"/api/questions/{c.families[fam][0]}").json()
    assert {v["id"] for v in d["variants"]} == set(c.families[fam][1:])
    assert len(d["similar"]) == len(c.siblings(fam))
    assert client.get("/api/questions/NOPE").status_code == 404
