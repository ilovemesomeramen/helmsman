// Feedback text after a practice answer must match what the scheduler actually did.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { feedbackText } from '../src/feedbackText';

const base = { correct: true, extra: [], missing: [], levelBefore: 1, levelAfter: 2, counted: true } as const;

test('right and sure, counted: moves up', () => {
  assert.match(feedbackText(base, 'sure'), /rückt eine Lernstufe weiter/);
});

test('right but not due yet: says nothing moved', () => {
  const t = feedbackText({ ...base, levelAfter: 1, counted: false }, 'sure');
  assert.doesNotMatch(t, /Lernstufe weiter/);
  assert.match(t, /noch nicht fällig/);
});

test('right and unsure, counted: stays on level', () => {
  assert.match(feedbackText({ ...base, levelAfter: 1 }, 'unsure'), /bleibt auf ihrer Lernstufe/);
});

test('wrong: lists what was off', () => {
  const t = feedbackText({ ...base, correct: false, extra: ['a'], missing: [] }, 'sure');
  assert.match(t, /1 Antwort falsch angekreuzt/);
});
