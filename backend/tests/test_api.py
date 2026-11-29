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
