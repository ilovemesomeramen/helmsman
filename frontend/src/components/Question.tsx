import type { OptionKey, Question } from '../api';
import { IconCheck, IconInfo } from './icons';

export const LETTERS = ['a', 'b', 'c', 'd'] as const;

export function QuestionFigure({ q }: { q: Question }) {
  if (!q.image) return null;
  return (
    <figure className="figure">
      <img src={q.image} alt={`Abbildung zu Frage ${q.id}`} />
    </figure>
  );
}

export function MultiHint() {
  return (
    <p className="hint">
      <IconInfo size={16} />
      Mindestens eine Antwort ist richtig, mehrere oder alle können richtig sein.
    </p>
  );
}

export type OptionState = 'ok' | 'bad' | 'missed' | 'neutral' | null;

/** Evaluation of one option after the answer is known. */
export function optionState(key: OptionKey, selected: OptionKey[], correct: OptionKey[] | null): OptionState {
  if (!correct) return null;
  const s = selected.includes(key);
  const c = correct.includes(key);
  if (s && c) return 'ok';
  if (s && !c) return 'bad';
  if (!s && c) return 'missed';
  return 'neutral';
}

const TAGS: Record<Exclude<OptionState, null | 'neutral'>, string> = {
  ok: 'richtig',
  bad: 'falsch angekreuzt',
  missed: 'fehlt',
};

export function OptionList({
  q, selected, onToggle, correct = null, disabled = false,
}: {
  q: Question;
  selected: OptionKey[];
  onToggle?: (key: OptionKey) => void;
  correct?: OptionKey[] | null;
  disabled?: boolean;
}) {
  return (
    <div className="options" role="group" aria-label="Antworten">
      {q.options.map((o, i) => {
        const sel = selected.includes(o.key);
        const state = optionState(o.key, selected, correct);
        return (
          <button
            key={o.key}
            type="button"
            className={'option' + (state ? ` is-${state}` : '')}
            aria-pressed={sel}
            disabled={disabled || !!correct}
            onClick={() => onToggle?.(o.key)}
          >
            <span className="box">{sel && <IconCheck size={14} />}</span>
            <span className="letter">{LETTERS[i]})</span>
            <span className="option-text">{o.text}</span>
            {state && state !== 'neutral' && <span className="tag">{TAGS[state]}</span>}
          </button>
        );
      })}
    </div>
  );
}

/** "Falsch · 1 zu viel angekreuzt · 1 fehlt" – what exactly went wrong. */
export function errorSummary(given: OptionKey[], expected: OptionKey[]): string {
  if (!given.length) return 'Nicht beantwortet';
  const extra = given.filter((k) => !expected.includes(k)).length;
  const missing = expected.filter((k) => !given.includes(k)).length;
  const parts = ['Falsch'];
  if (extra) parts.push(`${extra} zu viel angekreuzt`);
  if (missing) parts.push(`${missing} fehlt`);
  return parts.join(' · ');
}

/** Maps the a-d keys pressed by the user to the displayed option order. */
export function keyToOption(q: Question, key: string): OptionKey | null {
  const idx = 'abcd'.indexOf(key.toLowerCase());
  const num = '1234'.indexOf(key);
  const i = idx >= 0 ? idx : num;
  return i >= 0 && q.options[i] ? q.options[i].key : null;
}

export function isTypingTarget(t: EventTarget | null): boolean {
  return t instanceof HTMLElement && (t.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName));
}
