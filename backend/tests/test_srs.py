from datetime import date, timedelta

from fb2app import srs

TODAY = date(2026, 12, 1)


def days(card):
    return (card.due - TODAY).days


def test_wrong_resets_to_level_1_tomorrow():
    c = srs.Card("A010101", level=4, due=TODAY + timedelta(days=10))
    out = srs.apply_practice(c, correct=False, confidence="sure", today=TODAY)
    assert out.level == 1 and days(out) == 1 and out.wrong == 1 and out.last_result == "wrong"


def test_right_and_sure_climbs_the_ladder():
    c = srs.Card("A010101")
    day = TODAY
    expected = [(2, 3), (3, 7), (4, 14), (5, 30), (5, 30)]
    for level, interval in expected:
        c = srs.apply_practice(c, correct=True, confidence="sure", today=day)
        assert (c.level, (c.due - day).days) == (level, interval)
        day = c.due                                   # answer again when it is due


def test_right_before_due_does_not_climb():
    c = srs.apply_practice(srs.Card("X"), True, "sure", TODAY)             # level 2, due in 3 days
    again = srs.apply_practice(c, True, "sure", TODAY)                    # same day
    assert (again.level, again.due) == (2, c.due) and again.correct == 2 and again.last_result == "right"
    assert not srs.apply_practice(c, True, "sure", TODAY + timedelta(days=2)).is_sure   # still early
    assert srs.apply_practice(c, True, "sure", TODAY + timedelta(days=3)).is_sure       # due: sicher


def test_right_but_unsure_or_guessed_stays_and_returns_in_two_days():
    for conf in ("unsure", "guess", None):
        c = srs.apply_practice(srs.Card("X", level=3, due=TODAY), True, conf, TODAY)
        assert c.level == 3 and days(c) == 2
    new = srs.apply_practice(srs.Card("X"), True, "unsure", TODAY)
    assert new.level == 1


def test_exam_answers():
    new_right = srs.apply_exam(srs.Card("X"), True, TODAY)
    assert new_right.level == 1 and days(new_right) == 2
    known_right = srs.apply_exam(srs.Card("X", level=4, due=TODAY + timedelta(days=9)), True, TODAY)
    assert known_right.level == 4 and days(known_right) == 9
    wrong = srs.apply_exam(srs.Card("X", level=4, due=TODAY + timedelta(days=9)), False, TODAY)
    assert wrong.level == 1 and days(wrong) == 1


def test_sibling_pull_only_moves_seen_cards_forward():
    far = srs.Card("S", level=3, due=TODAY + timedelta(days=7))
    assert days(srs.pull_sibling(far, TODAY)) == 1
    near = srs.Card("S", level=2, due=TODAY)
    assert srs.pull_sibling(near, TODAY) == near
    unseen = srs.Card("S")
    assert srs.pull_sibling(unseen, TODAY) == unseen


def test_mastery_threshold():
    assert not srs.Card("X", level=2).is_sure
    assert srs.Card("X", level=3).is_sure


def test_confidence_is_remembered():
    assert srs.apply_practice(srs.Card("X"), False, "sure", TODAY).last_confidence == "sure"
    assert srs.apply_practice(srs.Card("X"), True, "guess", TODAY).last_confidence == "guess"
    assert srs.apply_exam(srs.Card("X"), False, TODAY).last_confidence is None
    assert srs.apply_exam(srs.Card("X"), True, TODAY).last_confidence is None


def test_right_before_due_does_not_launder_a_wrong_answer():
    w = srs.apply_practice(srs.Card("X"), False, "sure", TODAY)
    again = srs.apply_practice(w, True, "sure", TODAY)
    assert (again.last_result, again.last_confidence, again.level) == ("wrong", "sure", 1)
    assert again.correct == 1 and again.seen == 2
    assert srs.apply_exam(w, True, TODAY).last_result == "wrong"
    assert srs.apply_practice(w, True, "sure", TODAY + timedelta(days=1)).last_result == "right"   # due: counts
    assert srs.apply_exam(w, True, TODAY + timedelta(days=1)).last_result == "right"


def _c(result, conf, level=1, family="X"):
    return srs.Card(family, level=level, due=TODAY + timedelta(days=5), last_result=result, last_confidence=conf)


def test_bucket():
    assert srs.bucket(None) == srs.bucket(srs.Card("X")) == "new"
    assert srs.bucket(_c("wrong", "sure")) == "wrong_sure"
    assert {srs.bucket(_c("wrong", c)) for c in ("unsure", "guess", None)} == {"dont_know"}
    assert srs.bucket(_c("right", "guess")) == "dont_know"
    assert {srs.bucket(_c("right", c)) for c in ("unsure", None)} == {"right_unsure"}
    assert srs.bucket(_c("right", "sure")) == "right_sure"


BUCKET_CARDS = {"new": None, "wrong_sure": ("wrong", "sure"), "dont_know": ("wrong", "guess"),
                "right_unsure": ("right", "unsure"), "right_sure": ("right", "sure")}
T0 = "2026-12-01T10:00:00"


def _deck(n):
    """n families per bucket, all answered at T0 and none of them due."""
    fams, cards, ts = [], {}, {}
    for b, spec in BUCKET_CARDS.items():
        for i in range(n):
            f = f"{b}-{i:03d}"
            fams.append(f)
            if spec:
                cards[f] = _c(*spec, family=f)
                ts[f] = T0
    return fams, cards, ts


def test_practice_order_weights_buckets_and_ignores_due():
    import random
    fams, cards, ts = _deck(300)
    counts = dict.fromkeys(BUCKET_CARDS, 0)
    for seed in range(200):
        for f in srs.practice_order(fams, cards, ts, random.Random(seed))[:10]:
            counts[f.split("-")[0]] += 1
    shares = {b: v / 2000 for b, v in counts.items()}
    for b, w in srs.MIX_WEIGHTS.items():
        assert abs(shares[b] - w / 16) < 0.04, (b, shares)
    assert shares["new"] > shares["wrong_sure"] > shares["dont_know"] > shares["right_unsure"] > shares["right_sure"]


def test_practice_order_least_recently_answered_first():
    import random
    fams = ["a", "b", "c", "d"]
    cards = {f: _c("wrong", "sure", family=f) for f in fams}
    ts = {"a": "2026-12-01T10:00:00", "b": "2026-12-01T09:00:00", "c": "2026-12-01T11:00:00"}   # d: no attempt
    for seed in range(5):
        assert srs.practice_order(fams, cards, ts, random.Random(seed)) == ["d", "b", "a", "c"]


def test_practice_order_right_sure_lowest_level_first():
    import random
    cards = {"hi": _c("right", "sure", level=4, family="hi"), "lo": _c("right", "sure", level=2, family="lo")}
    ts = {"hi": "2026-11-01T10:00:00", "lo": "2026-12-01T10:00:00"}
    assert srs.practice_order(["hi", "lo"], cards, ts, random.Random(0)) == ["lo", "hi"]


def test_practice_order_contains_everything_once():
    import random
    fams, cards, ts = _deck(7)
    assert sorted(srs.practice_order(fams, cards, ts, random.Random(3))) == sorted(fams)


def test_practice_order_answered_today_goes_last():
    """A small wrong_sure bucket must not bring today's mistake back in the next round."""
    import random
    fams, cards, ts = _deck(5)                                   # all answered at T0 (2026-12-01 = TODAY)
    ts = {f: "2026-11-30T10:00:00" for f in ts}                  # ... except: answered yesterday
    cards["mistake"] = _c("wrong", "sure", family="mistake")
    ts["mistake"] = TODAY.isoformat() + "T18:11:59"
    for seed in range(20):
        order = srs.practice_order(fams + ["mistake"], cards, ts, random.Random(seed), today=TODAY)
        assert order[-1] == "mistake"
    # nothing else left: it still comes
    assert srs.practice_order(["mistake"], cards, ts, random.Random(0), today=TODAY) == ["mistake"]


def test_practice_order_rotates_when_everything_was_answered_today():
    """Second pass on the same day: rounds must cycle through all families, not
    keep opening with the same weak bucket (bucket does not change on a same-day
    right answer, so a strict bucket sort repeated the same questions)."""
    import random
    fams, cards, _ = _deck(6)
    rng = random.Random(1)
    ts = {f: f"{TODAY.isoformat()}T08:{i // 60:02d}:{i % 60:02d}" for i, f in enumerate(rng.sample(fams, len(fams)))}
    shown: list[str] = []
    for r in range(3):                                          # 30 families, rounds of 10
        round_ = srs.practice_order(fams, cards, ts, random.Random(r), today=TODAY)[:10]
        shown += round_
        for i, f in enumerate(round_):                          # answering moves them to the back
            ts[f] = f"{TODAY.isoformat()}T12:{r:02d}:{i:02d}"
    assert sorted(shown) == sorted(fams)
