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
When a family is answered wrong, already-seen families of the same similarity
cluster are pulled forward to tomorrow ("die Gruppe wird gemeinsam wiederholt").

Practice exam:
* wrong answer   -> as in practice (level 1, due tomorrow, siblings pulled)
* correct answer -> no promotion (no confidence information); an unseen
                    family enters level 1, due in 2 days

"Sicher beherrscht" (mastery on the dashboard) = level >= 3, i.e. answered
right and sure at least twice in a row after the last mistake.
"""

from __future__ import annotations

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

    @property
    def is_new(self) -> bool:
        return self.level == 0

    def is_due(self, today: date) -> bool:
        return self.level >= 1 and self.due is not None and self.due <= today

    @property
    def is_sure(self) -> bool:
        return self.level >= SURE_LEVEL


def _wrong(card: Card, today: date) -> Card:
    return replace(card, level=1, due=today + timedelta(days=1), seen=card.seen + 1,
                   wrong=card.wrong + 1, last_result="wrong", last_seen=today)


def apply_practice(card: Card, correct: bool, confidence: str | None, today: date) -> Card:
    if not correct:
        return _wrong(card, today)
    if confidence == "sure":
        level = min(max(card.level, 1) + 1, MAX_LEVEL)
        due = today + timedelta(days=INTERVAL_DAYS[level])
    else:
        level = max(card.level, 1)
        due = today + timedelta(days=UNSURE_DAYS)
    return replace(card, level=level, due=due, seen=card.seen + 1, correct=card.correct + 1,
                   last_result="right", last_seen=today)


def apply_exam(card: Card, correct: bool, today: date) -> Card:
    if not correct:
        return _wrong(card, today)
    if card.level == 0:
        return replace(card, level=1, due=today + timedelta(days=UNSURE_DAYS), seen=card.seen + 1,
                       correct=card.correct + 1, last_result="right", last_seen=today)
    return replace(card, seen=card.seen + 1, correct=card.correct + 1, last_result="right", last_seen=today)


def pull_sibling(card: Card, today: date) -> Card:
    """A sibling of a family answered wrong comes back tomorrow at the latest."""
    tomorrow = today + timedelta(days=1)
    if card.level >= 1 and (card.due is None or card.due > tomorrow):
        return replace(card, due=tomorrow)
    return card
