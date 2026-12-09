"""Spaced repetition (Leitner boxes) – the rules the practice screen promises.

Unit of learning is the question *family* (all rewordings of one question):
knowing one variant should mean knowing the family, and a family that comes
due is asked with a random variant.

Levels ("Lernstufe") 1-5, level 0 = never seen. Intervals in days:

    level  1  2  3  4   5
    days   1  3  7  14  30

Practice answer:
* wrong                      -> level 1, due tomorrow
* right and "sicher"         -> one level up, due after that level's interval
* right but unsure / guessed -> level unchanged (at least 1), due in 2 days
* right, but not due yet     -> only counted: level, due date, last result and
                                confidence stay (repetition must be spaced over
                                days, and a mistake cannot be "washed out" by
                                answering again right away)
When a family is answered wrong, already-seen families of the same similarity
cluster are pulled forward to tomorrow ("die Gruppe wird gemeinsam wiederholt").

Practice exam:
* wrong answer   -> as in practice (level 1, due tomorrow, siblings pulled)
* correct answer -> no promotion (no confidence information); an unseen
                    family enters level 1, due in 2 days; a seen one counts
                    as right only when it is due

"Sicher beherrscht" (mastery on the dashboard) = level >= 3, i.e. answered
right and sure at least twice in a row after the last mistake, the second
time when it was due again (at least 3 days later).

Practice round by chapter (see `practice_order`): one rule, independent of due
dates. Every family sits in a bucket by its last counted answer and the
confidence given with it (`bucket`); each slot of a round is drawn from a
non-empty bucket with these weights:

    new           never answered                              6
    wrong_sure    wrong, although "sicher"                    4
    dont_know     wrong + unsure/guessed/no rating, or        3
                  right + guessed
    right_unsure  right + unsure (or no rating, e.g. exam)    2
    right_sure    right + sicher                              1

Within a bucket the family answered longest ago comes first (right_sure: lowest
level first), new ones in random order. Families already answered today only come
after all others, in the order they were answered (oldest first) – a repeat on
the same day would not count, so mistakes return from the next day on, and a
second pass on the same day goes through the whole chapter before repeating. Due dates and levels still drive the
"Fällig" mode and the mastery figures.

Because mastery needs repetition over days, progress is also reported as four
states that move from the first answer (see `state`):
neu (never answered) / falsch (last answer wrong) / richtig (last answer right,
not yet sure) / sicher (level >= 3).
"""

from __future__ import annotations

import random
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from datetime import date, timedelta

INTERVAL_DAYS = {1: 1, 2: 3, 3: 7, 4: 14, 5: 30}
UNSURE_DAYS = 2
MAX_LEVEL = 5
SURE_LEVEL = 3
CONFIDENCES = ("sure", "unsure", "guess")


@dataclass(frozen=True)
class Card:
    family: str
    level: int = 0
    due: date | None = None
    seen: int = 0
    correct: int = 0
    wrong: int = 0
    last_result: str | None = None     # "right" | "wrong"
    last_seen: date | None = None
    last_confidence: str | None = None # confidence of the last counted answer

    @property
    def is_new(self) -> bool:
        return self.level == 0

    def is_due(self, today: date) -> bool:
        return self.level >= 1 and self.due is not None and self.due <= today

    @property
    def is_sure(self) -> bool:
        return self.level >= SURE_LEVEL


def _wrong(card: Card, today: date, confidence: str | None) -> Card:
    return replace(card, level=1, due=today + timedelta(days=1), seen=card.seen + 1,
                   wrong=card.wrong + 1, last_result="wrong", last_confidence=confidence, last_seen=today)


def apply_practice(card: Card, correct: bool, confidence: str | None, today: date) -> Card:
    if not correct:
        return _wrong(card, today, confidence)
    if card.level >= 1 and card.due is not None and card.due > today:
        # not due: counted, but neither level nor ranking moves (no laundering a mistake)
        return replace(card, seen=card.seen + 1, correct=card.correct + 1, last_seen=today)
    if confidence == "sure":
        level = min(max(card.level, 1) + 1, MAX_LEVEL)
        due = today + timedelta(days=INTERVAL_DAYS[level])
    else:
        level = max(card.level, 1)
        due = today + timedelta(days=UNSURE_DAYS)
    return replace(card, level=level, due=due, seen=card.seen + 1, correct=card.correct + 1,
                   last_result="right", last_confidence=confidence, last_seen=today)


def apply_exam(card: Card, correct: bool, today: date) -> Card:
    if not correct:
        return _wrong(card, today, None)
    if card.level == 0:
        return replace(card, level=1, due=today + timedelta(days=UNSURE_DAYS), seen=card.seen + 1,
                       correct=card.correct + 1, last_result="right", last_confidence=None, last_seen=today)
    if card.is_due(today):
        return replace(card, seen=card.seen + 1, correct=card.correct + 1, last_result="right",
                       last_confidence=None, last_seen=today)
    return replace(card, seen=card.seen + 1, correct=card.correct + 1, last_seen=today)


def pull_sibling(card: Card, today: date) -> Card:
    """A sibling of a family answered wrong comes back tomorrow at the latest."""
    tomorrow = today + timedelta(days=1)
    if card.level >= 1 and (card.due is None or card.due > tomorrow):
        return replace(card, due=tomorrow)
    return card


STATES = ("sure", "right", "wrong", "new")


def state(card: Card | None) -> str:
    """Progress state of a family: 'new', 'wrong', 'right' (not yet sure) or 'sure'."""
    if card is None or card.is_new:
        return "new"
    if card.is_sure:
        return "sure"
    return "wrong" if card.last_result == "wrong" else "right"


# Practice ranking: weight of each bucket when drawing the next question of a round.
BUCKETS = ("new", "wrong_sure", "dont_know", "right_unsure", "right_sure")
MIX_WEIGHTS = {"new": 6, "wrong_sure": 4, "dont_know": 3, "right_unsure": 2, "right_sure": 1}


def bucket(card: Card | None) -> str:
    """Ranking bucket of a family by its last counted answer and the confidence given."""
    if card is None or card.is_new:
        return "new"
    if card.last_result == "wrong":
        return "wrong_sure" if card.last_confidence == "sure" else "dont_know"
    if card.last_confidence == "guess":
        return "dont_know"
    return "right_sure" if card.last_confidence == "sure" else "right_unsure"


def practice_order(families: Iterable[str], cards: Mapping[str, Card], last_answered: Mapping[str, str],
                   rng: random.Random | None = None, today: date | None = None) -> list[str]:
    """All `families` in the order a practice round should ask them.

    `last_answered` maps a family to the ISO timestamp of its latest answer.
    Slots are drawn bucket by bucket with MIX_WEIGHTS (see module doc); within a
    bucket the family answered longest ago comes first (right_sure: lowest level
    first), new ones in random order. Families already answered `today` come last,
    the one answered longest ago first, so further rounds on the same day cycle
    through all of them (a same-day repeat would not count anyway; sorting them by
    bucket kept the same weak ones in front). Due dates play no role here."""
    rng = rng or random.Random()
    groups: dict[str, list[str]] = {b: [] for b in BUCKETS}
    answered_today: list[str] = []
    day = today.isoformat() if today else None
    for f in families:
        if day and last_answered.get(f, "")[:10] == day:
            answered_today.append(f)
        else:
            groups[bucket(cards.get(f))].append(f)
    for b, g in groups.items():
        rng.shuffle(g)                                            # random among equals
        if b == "right_sure":
            g.sort(key=lambda f: (cards[f].level, last_answered.get(f, "")))
        elif b != "new":
            g.sort(key=lambda f: last_answered.get(f, ""))
        g.reverse()                                               # pop() from the front
    order: list[str] = []
    while True:
        live = [b for b in BUCKETS if groups[b]]
        if not live:
            break
        b = rng.choices(live, weights=[MIX_WEIGHTS[x] for x in live])[0]
        order.append(groups[b].pop())
    answered_today.sort(key=lambda f: last_answered[f])           # rotate: nothing repeats before all came again
    return order + answered_today
