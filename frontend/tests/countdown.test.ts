// Wording of the exam countdown card on the overview page.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { countdownText } from '../src/countdownText';

const cd = { examDate: '2026-12-13', daysLeft: 8, newToday: 34, dailyTarget: 90 };

test('days left and weekday/date', () => {
  const t = countdownText(cd);
  assert.equal(t.headline, 'Prüfung am So 13.12. · noch 8 Tage');
  assert.equal(t.target, 'Tagesziel: 90 neue Fragengruppen · heute 34');
  assert.equal(t.done, false);
  assert.equal(t.share, 34 / 90);
});

test('one day left / exam day / past', () => {
  assert.match(countdownText({ ...cd, daysLeft: 1 }).headline, /noch 1 Tag$/);
  assert.match(countdownText({ ...cd, daysLeft: 0, dailyTarget: null }).headline, /heute$/);
  assert.equal(countdownText({ ...cd, daysLeft: 0, dailyTarget: null }).target, null);
  assert.match(countdownText({ ...cd, daysLeft: -2, dailyTarget: null }).headline, /vorbei$/);
});

test('target reached, and nothing left to learn', () => {
  const t = countdownText({ ...cd, newToday: 95 });
  assert.equal(t.done, true);
  assert.equal(t.share, 1);
  const none = countdownText({ ...cd, newToday: 0, dailyTarget: 0 });
  assert.equal(none.target, 'Alle Fragengruppen gesehen – jetzt Fehler wiederholen');
  assert.equal(none.done, true);
});
