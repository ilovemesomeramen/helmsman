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
    expected = [(2, 3), (3, 7), (4, 14), (5, 30), (5, 30)]
    for level, interval in expected:
        c = srs.apply_practice(c, correct=True, confidence="sure", today=TODAY)
        assert (c.level, days(c)) == (level, interval)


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
