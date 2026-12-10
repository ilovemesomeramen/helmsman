import { useEffect, useMemo, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { api } from '../api';
import { isTypingTarget } from '../components/Question';
import { Buoy } from './Buoy';
import { Lamp, reduced } from './Lamp';
import { makeQuestion, type Question, type Visual } from './quiz';
import { DayShapes, PlayButton, SoundPattern } from './Signals';
import { SourceRefs } from './SourceRef';
import { Flag, FlagHoist } from './Flag';
import type { LightsUnits } from './types';
import { NightView, TopView } from './Vessel';

export function QuizVisual({ units, visual, revealed }: { units: LightsUnits; visual: Visual; revealed?: boolean }) {
  switch (visual.kind) {
    // Without animation the rhythm strip is the only way to see the characteristic.
    case 'lamp': return <Lamp notation={visual.notation} size={90} strip={!!revealed || reduced()} label="Unbekanntes Leuchtfeuer" />;
    case 'buoy': return <Buoy mark={units.seezeichen.items.find((m) => m.id === visual.id)!} size={120} />;
    case 'shapes': return <DayShapes item={units.tagzeichen.items.find((s) => s.id === visual.id)!} size={170} />;
    case 'sound': return <span className="row gap-16 wrap"><SoundPattern pattern={visual.pattern} /><PlayButton pattern={visual.pattern} /></span>;
    case 'text': return <span className="quiz-abbr">{visual.text}</span>;
    case 'flag': {
      const f = units.flaggen.items.find((x) => x.id === visual.id)!;
      return <Flag design={f.design!} shape={f.shape} width={180} label="Signalflagge" />;
    }
    case 'hoist': return <FlagHoist flags={visual.ids.map((id) => units.flaggen.items.find((x) => x.id === id)!)} width={110} />;
    case 'none': return null;
    case 'vessel': {
      const v = units.schiffe.items.find((x) => x.id === visual.id)!;
      return (
        <span className="row gap-16 wrap" style={{ alignItems: 'center' }}>
          <NightView vessel={v} aspect={visual.aspect} outline={revealed} />
          {revealed && <TopView vessel={v} aspect={visual.aspect} />}
        </span>
      );
    }
  }
}

/** One practice round over the given items; answers feed the spaced-repetition schedule. */
export function Quiz({ units, items, onNewRound }: { units: LightsUnits; items: string[]; onNewRound: () => void }) {
  const qc = useQueryClient();
  const questions = useMemo<Question[]>(() => items.map((i) => makeQuestion(units, i)), [units, items]);
  const [idx, setIdx] = useState(0);
  const [chosen, setChosen] = useState<number | null>(null);
  const [results, setResults] = useState<boolean[]>([]);
  const [saveFailed, setSaveFailed] = useState(false);
  const nextBtn = useRef<HTMLButtonElement>(null);
  const q = questions[idx];

  const choose = (i: number) => {
    if (chosen !== null || !q) return;
    const ok = i === q.answer;
    setChosen(i);
    setResults((r) => [...r, ok]);
    api.lightsAnswer(q.item, ok)
      .then(() => setSaveFailed(false), () => setSaveFailed(true))
      .finally(() => qc.invalidateQueries({ queryKey: ['lights'] }));
  };
  const next = () => { setChosen(null); setIdx((x) => x + 1); };

  useEffect(() => { if (chosen !== null) nextBtn.current?.focus(); }, [chosen]);
  // One listener reading the latest render through a ref (same pattern as the catalogue practice).
  const keys = useRef({ chosen, choose, next });
  keys.current = { chosen, choose, next };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey || isTypingTarget(e.target)) return;
      const k = keys.current;
      const n = '1234'.indexOf(e.key) >= 0 ? '1234'.indexOf(e.key) : 'abcd'.indexOf(e.key.toLowerCase());
      if (n >= 0 && k.chosen === null) { e.preventDefault(); k.choose(n); }
      else if (e.key === 'Enter' && k.chosen !== null) { e.preventDefault(); k.next(); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  if (questions.length === 0) return <p className="muted">Keine Elemente zum Üben.</p>;
  if (!q) {
    const right = results.filter(Boolean).length;
    return (
      <section className="card pad stack gap-16" style={{ alignItems: 'flex-start' }}>
        <h2 className="section-title">{right} von {results.length} richtig</h2>
        <div className="dots" aria-hidden="true">{results.map((r, i) => <span key={i} className={r ? 'ok' : 'bad'} />)}</div>
        <button type="button" className="btn btn-primary" onClick={onNewRound}>Neue Runde</button>
      </section>
    );
  }

  const ok = chosen !== null && chosen === q.answer;
  return (
    <section className="card question-card" aria-live="polite">
      <div className="row between gap-12 small muted">
        <span>Frage <strong style={{ color: 'var(--ink)' }}>{idx + 1}</strong> von {questions.length}</span>
        <span className="dots" aria-hidden="true">
          {questions.map((_, i) => <span key={i} className={i < results.length ? (results[i] ? 'ok' : 'bad') : i === idx ? 'cur' : ''} />)}
        </span>
      </div>
      <h2 className="question-text">{q.prompt}</h2>
      {q.visual.kind !== 'none' && <div className="quiz-visual"><QuizVisual units={units} visual={q.visual} revealed={chosen !== null} /></div>}
      <div className="options" role="group" aria-label="Antworten">
        {q.options.map((o, i) => {
          const state = chosen === null ? '' : i === q.answer ? ' is-ok' : i === chosen ? ' is-bad' : ' is-neutral';
          return (
            <button key={i} type="button" className={'option' + state} disabled={chosen !== null} onClick={() => choose(i)}>
              <span className="letter">{'abcd'[i]})</span>
              <span className="option-text">{o}</span>
            </button>
          );
        })}
      </div>
      {chosen !== null && (
        <div className={'feedback ' + (ok ? 'ok' : 'bad')}>
          <strong>{ok ? 'Richtig' : 'Falsch'} – {q.explain.title}</strong>
          {q.explain.lines.map((l) => <span key={l} style={{ color: 'var(--ink-2)' }}>{l}</span>)}
          <SourceRefs item={q.explain} fallback={q.explain.rule} />
        </div>
      )}
      <div className="row between gap-12 wrap">
        {saveFailed && <span className="small" role="alert" style={{ color: 'var(--bad-text)' }}>Antwort nicht gespeichert</span>}
        <span className="tiny muted">Tastatur: <span className="kbd">a</span>–<span className="kbd">d</span> antworten · <span className="kbd">Enter</span> weiter</span>
        {chosen !== null && <button ref={nextBtn} type="button" className="btn btn-primary" onClick={next}>{idx + 1 < questions.length ? 'Weiter' : 'Auswertung'}</button>}
      </div>
    </section>
  );
}
