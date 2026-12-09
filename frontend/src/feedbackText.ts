import type { Confidence, PracticeFeedback } from './api';

type Fb = Pick<PracticeFeedback, 'correct' | 'extra' | 'missing' | 'levelBefore' | 'levelAfter' | 'counted'>;

/** Explanation under a practice answer – says what the scheduler actually did. */
export function feedbackText(fb: Fb, conf: Confidence | null): string {
  if (!fb.correct) {
    const parts: string[] = [];
    if (fb.extra.length) parts.push(`${fb.extra.length} ${fb.extra.length === 1 ? 'Antwort' : 'Antworten'} falsch angekreuzt`);
    if (fb.missing.length) parts.push(`${fb.missing.length} richtige ${fb.missing.length === 1 ? 'Antwort fehlt' : 'Antworten fehlen'}`);
    return `${parts.join(' · ')}. In der Prüfung zählt die Frage damit als falsch.${conf === 'sure' ? ' Sicher geglaubte Fehler prägen sich beim Korrigieren besonders gut ein.' : ''}`;
  }
  if (!fb.counted) return 'Gut geübt – die Frage war aber noch nicht fällig: Lernstufe und Einstufung bleiben, bis sie wieder dran ist.';
  if (fb.levelAfter > fb.levelBefore) return 'Die Frage rückt eine Lernstufe weiter.';
  return 'Richtig, aber nicht sicher: Die Frage bleibt auf ihrer Lernstufe und kommt bald wieder.';
}
