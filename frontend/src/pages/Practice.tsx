import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, CHAPTER_ORDER, type ChapterId, type Confidence, type OptionKey, type PracticeFeedback } from '../api';
import { isTypingTarget, keyToOption, MultiHint, OptionList, QuestionFigure } from '../components/Question';
import { IconCalendar, IconGroup, IconNext } from '../components/icons';
import { inDays } from '../format';

type Mode = 'chapter' | 'due' | 'wrong';
const MODES: { id: Mode; label: string }[] = [
  { id: 'chapter', label: 'Nach Sachgebiet' },
  { id: 'due', label: 'Fällig' },
  { id: 'wrong', label: 'Zuletzt falsch' },
];
const CONFS: { id: Confidence; label: string; key: string }[] = [
  { id: 'sure', label: 'Sicher', key: 's' },
  { id: 'unsure', label: 'Unsicher', key: 'u' },
  { id: 'guess', label: 'Geraten', key: 'g' },
];

export function Practice() {
  const [params, setParams] = useSearchParams();
  const mode = (params.get('modus') as Mode) || 'chapter';
  const chapter = (params.get('kapitel') as ChapterId) || 'A';
  const [round, setRound] = useState(0);
  const qc = useQueryClient();
  const dash = useQuery({ queryKey: ['dashboard'], queryFn: api.dashboard });
  const session = useQuery({
    queryKey: ['practice', mode, mode === 'chapter' ? chapter : null, round],
    queryFn: () => api.practiceSession({ mode, chapter: mode === 'chapter' ? chapter : undefined, size: 10 }),
    staleTime: Infinity, gcTime: 0, refetchOnWindowFocus: false,
  });

  const [idx, setIdx] = useState(0);
  const [sel, setSel] = useState<OptionKey[]>([]);
  const [conf, setConf] = useState<Confidence | null>(null);
  const [feedback, setFeedback] = useState<PracticeFeedback | null>(null);
  const [results, setResults] = useState<Record<number, boolean>>({});   // by question position (skips leave gaps)

  const reset = () => { setIdx(0); setSel([]); setConf(null); setFeedback(null); setResults({}); };
  useEffect(reset, [mode, chapter, round]);

  const qs = session.data?.questions ?? [];
  const q = qs[idx];
  const finished = session.data && idx >= qs.length && qs.length > 0;

  const answer = useMutation({
    mutationFn: () => api.practiceAnswer(q!.id, sel, conf),
    onSuccess: (fb) => {
      setFeedback(fb);
      setResults((r) => ({ ...r, [idx]: fb.correct }));
      qc.invalidateQueries({ queryKey: ['dashboard'] });
    },
  });

  const next = useCallback(() => { setIdx((i) => i + 1); setSel([]); setConf(null); setFeedback(null); window.scrollTo({ top: 0 }); }, []);
  const toggle = useCallback((k: OptionKey) => {
    if (feedback) return;
    setSel((s) => (s.includes(k) ? s.filter((x) => x !== k) : [...s, k]).sort() as OptionKey[]);
  }, [feedback]);

  // One listener reading the latest render through a ref (no stale handlers on fast typing).
  const keys = useRef({ q, feedback, sel, answer, next, toggle });
  keys.current = { q, feedback, sel, answer, next, toggle };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const k = keys.current;
      if (!k.q || e.altKey || e.ctrlKey || e.metaKey || isTypingTarget(e.target)) return;
      if (e.key === 'Enter') {
        if (k.feedback) { e.preventDefault(); k.next(); } else if (k.sel.length && !k.answer.isPending) { e.preventDefault(); k.answer.mutate(); }
        return;
      }
      if (k.feedback) return;
      const c = CONFS.find((x) => x.key === e.key.toLowerCase());
      if (c) { e.preventDefault(); setConf((cur) => (cur === c.id ? null : c.id)); return; }
      const opt = keyToOption(k.q, e.key);
      if (opt) { e.preventDefault(); k.toggle(opt); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const setMode = (m: Mode) => setParams(m === 'chapter' ? { kapitel: chapter } : { modus: m });
  const pickChapter = (c: ChapterId) => setParams({ kapitel: c });
  const chapters = dash.data?.chapters ?? [];
  const current = chapters.find((c) => c.id === chapter);
  const title = mode === 'chapter' ? `${chapter} · ${current?.name ?? ''}` : mode === 'due' ? 'Fällige Wiederholungen' : 'Zuletzt falsch beantwortet';
  const right = Object.values(results).filter(Boolean).length;
  const answeredN = Object.keys(results).length;

  return (
    <>
      <header className="row wrap between gap-16" style={{ alignItems: 'flex-end' }}>
        <div className="stack gap-8">
          <span className="kicker">Üben · {MODES.find((m) => m.id === mode)?.label}</span>
          <h1 className="page-title" style={{ fontSize: 44 }}>{title}</h1>
        </div>
        <div className="segmented" role="group" aria-label="Übungsmodus">
          {MODES.map((m) => (
            <button key={m.id} type="button" aria-pressed={m.id === mode} onClick={() => setMode(m.id)}>
              {m.label}{m.id === 'due' && dash.data ? ` (${dash.data.totals.due})` : ''}
            </button>
          ))}
        </div>
      </header>

      <div className="split">
        {mode === 'chapter' && (
          <nav className="side card nav-panel" aria-label="Sachgebiete" style={{ flex: '1 1 290px', gap: 4 }}>
            <span className="kicker" style={{ padding: '4px 8px 8px' }}>Sachgebiet wählen</span>
            {CHAPTER_ORDER.map((id) => {
              const c = chapters.find((x) => x.id === id);
              return (
                <button key={id} type="button" className="chapter-item" aria-pressed={id === chapter} onClick={() => pickChapter(id)}>
                  <span className="chapter-badge">{id}</span>
                  <span className="stack gap-4" style={{ flex: 1, minWidth: 0 }}>
                    <span className="row between gap-8" style={{ fontWeight: 500 }}><span>{c?.name ?? id}</span><span className="mono small muted">{c && c.seen ? `${c.mastery} %` : ''}</span></span>
                    <span className="bar" aria-hidden="true"><span style={{ width: `${c?.mastery ?? 0}%` }} /></span>
                    <span className="tiny muted">{c ? `${c.families} Gruppen · ${c.seen} geübt${c.due ? ` · ${c.due} fällig` : ''}` : ''}</span>
                  </span>
                </button>
              );
            })}
          </nav>
        )}

        <section className="grow stack gap-16" aria-label="Übungsfrage">
          {session.isLoading && <p className="muted">Lade Fragen …</p>}
          {session.data && qs.length === 0 && (
            <div className="card empty">
              <h2 className="serif" style={{ fontSize: 28 }}>{mode === 'due' ? 'Heute ist nichts fällig.' : 'Keine falschen Fragen offen.'}</h2>
              <p className="muted">{mode === 'due' ? 'Neue Fragen lernst du am besten nach Sachgebiet.' : 'Falsch beantwortete Fragen aus Übung und Probeprüfung landen hier.'}</p>
              <button type="button" className="btn btn-primary" onClick={() => setMode('chapter')}>Nach Sachgebiet üben</button>
            </div>
          )}

          {qs.length > 0 && (
            <div className="row wrap between gap-12">
              <span className="small ink-2">
                Frage <strong style={{ color: 'var(--ink)' }}>{Math.min(idx + 1, qs.length)}</strong> von {qs.length} ·{' '}
                <span style={{ color: 'var(--ok)', fontWeight: 600 }}>{right} richtig</span> ·{' '}
                <span style={{ color: 'var(--bad-text)', fontWeight: 600 }}>{answeredN - right} falsch</span>
              </span>
              <span className="dots" aria-hidden="true">
                {qs.map((_, i) => <span key={i} className={results[i] === true ? 'ok' : results[i] === false ? 'bad' : i === idx ? 'cur' : ''} />)}
              </span>
            </div>
          )}

          {finished && (
            <article className="card pad stack gap-16" style={{ alignItems: 'flex-start' }}>
              <span className="kicker">Runde beendet</span>
              <h2 className="serif" style={{ fontSize: 40 }}>{right} von {answeredN} richtig{answeredN < qs.length ? ` · ${qs.length - answeredN} übersprungen` : ''}</h2>
              <p className="ink-2">Falsch beantwortete Fragen kommen morgen wieder, zusammen mit ähnlichen Fragen derselben Gruppe.</p>
              <div className="row wrap gap-12">
                <button type="button" className="btn btn-primary" onClick={() => setRound((r) => r + 1)}>Nächste Runde</button>
                {mode === 'chapter' && (
                  <button type="button" className="btn btn-secondary" onClick={() => pickChapter(CHAPTER_ORDER[(CHAPTER_ORDER.indexOf(chapter) + 1) % CHAPTER_ORDER.length])}>Nächstes Sachgebiet</button>
                )}
                <Link to="/" className="btn btn-secondary">Zur Übersicht</Link>
              </div>
            </article>
          )}

          {q && !finished && (
            <>
              <article className="card question-card">
                <div className="row wrap between gap-12 small muted">
                  <span><span className="mono ink-2">{q.id}</span> · Fragensammlung S. {q.page}</span>
                  <span className="row gap-8">Lernstufe
                    <span className="level-dots" aria-label={`Lernstufe ${q.level ?? 0} von 5`}>
                      {[1, 2, 3, 4, 5].map((n) => <span key={n} className={n <= (q.level ?? 0) ? 'on' : ''} />)}
                    </span>
                  </span>
                </div>
                <h2 className="question-text" style={{ fontSize: 28 }}>{q.question}</h2>
                <QuestionFigure q={q} />
                <MultiHint />
                <OptionList q={q} selected={sel} onToggle={toggle} correct={feedback?.correctKeys ?? null} />

                {!feedback && (
                  <div className="row wrap gap-12" role="group" aria-labelledby="conf-label" style={{ borderTop: '1px solid var(--line-soft)', paddingTop: 16 }}>
                    <span id="conf-label" className="small ink-2">Wie sicher bist du?</span>
                    {CONFS.map((c) => (
                      <button key={c.id} type="button" className="pill" aria-pressed={conf === c.id} onClick={() => setConf(conf === c.id ? null : c.id)}>{c.label}</button>
                    ))}
                  </div>
                )}

                {feedback && <Feedback fb={feedback} conf={conf} />}

                {feedback && (q.variants > 1 || q.siblings > 1) && (
                  <div className="group-info">
                    <span style={{ color: 'var(--accent)', flex: 'none' }}><IconGroup size={20} /></span>
                    <span>
                      {q.variants > 1 && `Diese Frage gibt es in ${q.variants} Formulierungen; im Prüfungsbogen kommt höchstens eine davon vor. `}
                      {q.siblings > 1 && `Sie gehört zu einer Gruppe von ${q.siblings} ähnlichen Fragen (gleiche Antworten, ein Detail anders) – die Gruppe wird gemeinsam wiederholt.`}
                    </span>
                  </div>
                )}
              </article>

              <div className="row wrap between gap-12">
                <p className="tiny muted">Tastatur: <span className="kbd">a</span>–<span className="kbd">d</span> ankreuzen · <span className="kbd">s</span>/<span className="kbd">u</span>/<span className="kbd">g</span> Sicherheit · <span className="kbd">Enter</span> prüfen / weiter</p>
                {feedback ? (
                  <button type="button" className="btn btn-primary btn-lg" onClick={next}>
                    {idx + 1 >= qs.length ? 'Runde abschließen' : 'Nächste Frage'} <IconNext />
                  </button>
                ) : (
                  <div className="row gap-12">
                    <button type="button" className="btn btn-secondary" onClick={next}>Überspringen</button>
                    <button type="button" className="btn btn-primary btn-lg" disabled={!sel.length || answer.isPending} onClick={() => answer.mutate()}>Antwort prüfen</button>
                  </div>
                )}
              </div>
              {answer.isError && <p role="alert" className="small" style={{ color: 'var(--bad-text)' }}>Konnte nicht gespeichert werden: {(answer.error as Error).message}</p>}
            </>
          )}
        </section>
      </div>
    </>
  );
}

function Feedback({ fb, conf }: { fb: PracticeFeedback; conf: Confidence | null }) {
  const parts: string[] = [];
  if (fb.extra.length) parts.push(`${fb.extra.length} ${fb.extra.length === 1 ? 'Antwort' : 'Antworten'} falsch angekreuzt`);
  if (fb.missing.length) parts.push(`${fb.missing.length} richtige ${fb.missing.length === 1 ? 'Antwort fehlt' : 'Antworten fehlen'}`);
  const title = fb.correct
    ? conf === 'sure' ? 'Richtig – alle vier Antworten stimmen.' : conf === 'guess' ? 'Richtig – aber geraten.' : 'Richtig.'
    : conf === 'sure' ? 'Falsch, obwohl du dir sicher warst.' : 'Nicht ganz.';
  const text = fb.correct
    ? conf === 'sure' ? 'Die Frage rückt eine Lernstufe weiter.' : 'Richtig, aber nicht sicher: Die Frage bleibt auf ihrer Lernstufe und kommt bald wieder.'
    : `${parts.join(' · ')}. In der Prüfung zählt die Frage damit als falsch.${conf === 'sure' ? ' Sicher geglaubte Fehler prägen sich beim Korrigieren besonders gut ein.' : ''}`;
  return (
    <div role="status" className={'feedback ' + (fb.correct ? 'ok' : 'bad')}>
      <strong style={{ fontSize: 16 }}>{title}</strong>
      <span style={{ fontSize: 15 }}>{text}</span>
      <span className="row gap-8 small ink-2" style={{ marginTop: 6 }}>
        <IconCalendar size={16} />
        Nächste Wiederholung {inDays(fb.dueInDays)} (Lernstufe {fb.levelAfter} von 5).
        {fb.siblingsPulled > 0 && ` ${fb.siblingsPulled} ähnliche ${fb.siblingsPulled === 1 ? 'Frage kommt' : 'Fragen kommen'} ebenfalls früher.`}
      </span>
    </div>
  );
}
