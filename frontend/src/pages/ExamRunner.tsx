import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api, ApiError, CHAPTER_ORDER, type Exam, type OptionKey } from '../api';
import { isTypingTarget, keyToOption, MultiHint, OptionList, QuestionFigure } from '../components/Question';
import { IconBack, IconCheck, IconClock, IconFlag, IconNext, IconMoon, IconSun } from '../components/icons';
import { setThemeChoice, useTheme } from '../theme';
import { mmss } from '../format';

type SaveState = 'idle' | 'saving' | 'saved' | 'error';
type NavFilter = 'all' | 'open' | 'flagged';

export function ExamRunner() {
  const { id = '' } = useParams();
  // Always start from the server state (answers, flags, remaining time) – never
  // from a cached copy, which would be older than the saved answers.
  const exam = useQuery({ queryKey: ['exam', id], queryFn: () => api.exam(id), staleTime: 0, refetchOnMount: 'always', refetchOnWindowFocus: false });
  if (exam.isError) return <div className="page"><p role="alert">Prüfung nicht gefunden. <Link to="/">Zur Übersicht</Link></p></div>;
  if (!exam.data || !exam.isFetchedAfterMount) return <div className="page muted">Lade Prüfung …</div>;
  if (exam.data.status !== 'running') return <Navigate to={`/pruefung/${id}/ergebnis`} replace />;
  return <Runner exam={exam.data} />;
}

function Runner({ exam }: { exam: Exam }) {
  const nav = useNavigate();
  const qc = useQueryClient();
  const qs = exam.questions;
  const firstOpen = qs.findIndex((q) => !(exam.answers[q.id]?.length));
  const [cur, setCur] = useState(firstOpen >= 0 ? firstOpen : 0);
  const [answers, setAnswers] = useState<Record<string, OptionKey[]>>(exam.answers);
  const [flagged, setFlagged] = useState<Set<string>>(new Set(exam.flagged));
  const [view, setView] = useState<'exam' | 'review'>('exam');
  const [navFilter, setNavFilter] = useState<NavFilter>('all');
  const [big, setBig] = useState(() => localStorage.getItem('fb2.bigText') === '1');
  const { theme } = useTheme();
  const [hideTimer, setHideTimer] = useState(false);
  const [warn, setWarn] = useState('');
  const [save, setSave] = useState<SaveState>('idle');
  const [submitting, setSubmitting] = useState(false);
  const failed = useRef<Set<string>>(new Set());
  const chain = useRef<Promise<void>>(Promise.resolve());
  const deadline = useRef(Date.now() + (exam.remainingSeconds ?? 0) * 1000);
  const [now, setNow] = useState(Date.now());
  const warned = useRef<Set<number>>(new Set());
  const autoSubmitted = useRef(false);

  const remaining = Math.max(0, Math.round((deadline.current - now) / 1000));
  const q = qs[cur];

  const finish = useCallback(async () => {
    if (submitting) return;
    setSubmitting(true);
    try {
      await chain.current;                 // pending answers first
      if (failed.current.size) {           // one more attempt for answers that did not save
        for (const qid of [...failed.current]) persist(qid, live.current.answers[qid] ?? [], live.current.flagged.has(qid));
        await chain.current;
      }
      if (failed.current.size) {
        setSubmitting(false);
        setWarn('Einige Antworten konnten nicht gespeichert werden. Bitte Verbindung zum Server prüfen und erneut abgeben.');
        return;
      }
      const done = await api.submitExam(exam.id);
      qc.setQueryData(['exam', exam.id], done);
      qc.invalidateQueries({ queryKey: ['dashboard'] });
      nav(`/pruefung/${exam.id}/ergebnis`, { replace: true });
    } catch (e) {
      setSubmitting(false);
      setWarn(`Abgabe fehlgeschlagen: ${(e as Error).message}`);
    }
  }, [exam.id, nav, qc, submitting]);   // persist / live are declared below; both are stable

  // ---- clock
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  useEffect(() => {
    for (const [limit, text] of [[600, 'Noch 10 Minuten. Offene Fragen findest du über den Filter „Offen“.'], [300, 'Noch 5 Minuten. Nicht beantwortete Fragen zählen als falsch.']] as const) {
      if (remaining <= limit && remaining > 0 && !warned.current.has(limit)) {
        warned.current.add(limit);
        setWarn(text);
      }
    }
    if (remaining === 0 && !submitting && !autoSubmitted.current) {
      autoSubmitted.current = true;        // a single automatic attempt; afterwards the button
      void finish();
    }
  }, [remaining, finish, submitting]);

  // ---- saving
  // Saves are serialized (see `chain`) so a quick series of clicks reaches the server in order.
  const persist = useCallback((qid: string, selected: OptionKey[], flag: boolean) => {
    setSave('saving');
    chain.current = chain.current.then(async () => {
      try {
        await api.saveAnswer(exam.id, qid, selected, flag);
        failed.current.delete(qid);
        setSave(failed.current.size ? 'error' : 'saved');
      } catch (e) {
        if (e instanceof ApiError && e.status === 409) {
          await qc.invalidateQueries({ queryKey: ['exam', exam.id] });
          nav(`/pruefung/${exam.id}/ergebnis`, { replace: true });
          return;
        }
        failed.current.add(qid);
        setSave('error');
      }
    });
  }, [exam.id, nav, qc]);

  const retry = () => {
    for (const qid of [...failed.current]) persist(qid, answers[qid] ?? [], flagged.has(qid));
  };

  // Position, answers and flags live in refs that are updated synchronously;
  // React state mirrors them for rendering. Fast clicks or key presses that
  // arrive before the next render therefore never act on stale values.
  const live = useRef({ cur, answers, flagged, view });

  const toggle = useCallback((key: OptionKey) => {
    const L = live.current;
    const qid = qs[L.cur].id;
    const sel = L.answers[qid] ?? [];
    const next = (sel.includes(key) ? sel.filter((k) => k !== key) : [...sel, key]).sort() as OptionKey[];
    L.answers = { ...L.answers, [qid]: next };
    setAnswers(L.answers);
    persist(qid, next, L.flagged.has(qid));
  }, [qs, persist]);

  const toggleFlag = useCallback(() => {
    const L = live.current;
    const qid = qs[L.cur].id;
    const next = new Set(L.flagged);
    if (next.has(qid)) next.delete(qid); else next.add(qid);
    L.flagged = next;
    setFlagged(next);
    persist(qid, L.answers[qid] ?? [], next.has(qid));
  }, [qs, persist]);

  const showView = useCallback((v: 'exam' | 'review') => {
    live.current.view = v;
    setView(v);
  }, []);

  const go = useCallback((i: number) => {
    const c = Math.max(0, Math.min(qs.length - 1, i));
    live.current.cur = c;
    setCur(c);
    showView('exam');
    window.scrollTo({ top: 0 });
  }, [qs.length, showView]);

  // ---- keyboard
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const L = live.current;
      if (L.view !== 'exam' || e.altKey || e.ctrlKey || e.metaKey || isTypingTarget(e.target)) return;
      if (e.key === 'ArrowRight') { e.preventDefault(); if (L.cur < qs.length - 1) go(L.cur + 1); else showView('review'); return; }
      if (e.key === 'ArrowLeft') { e.preventDefault(); go(L.cur - 1); return; }
      if (e.key.toLowerCase() === 'f') { e.preventDefault(); toggleFlag(); return; }
      const opt = keyToOption(qs[L.cur], e.key);
      if (opt) { e.preventDefault(); toggle(opt); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [qs, go, showView, toggle, toggleFlag]);

  useEffect(() => { localStorage.setItem('fb2.bigText', big ? '1' : '0'); }, [big]);

  // ---- derived
  const isDone = (qid: string) => (answers[qid]?.length ?? 0) > 0;
  const openIdx = qs.map((_, i) => i).filter((i) => !isDone(qs[i].id));
  const flaggedIdx = qs.map((_, i) => i).filter((i) => flagged.has(qs[i].id));
  const answeredCount = qs.length - openIdx.length;
  const nextOpen = openIdx.find((i) => i > cur) ?? openIdx[0];
  const showTimer = !hideTimer || remaining <= 600;
  const groups = useMemo(() => CHAPTER_ORDER.map((ch) => ({
    ch,
    name: qs.find((x) => x.chapter === ch)?.chapterName ?? ch,
    idx: qs.map((x, i) => (x.chapter === ch ? i : -1)).filter((i) => i >= 0),
  })).filter((g) => g.idx.length), [qs]);
  const visible = (i: number) => navFilter === 'all' || (navFilter === 'open' && !isDone(qs[i].id)) || (navFilter === 'flagged' && flagged.has(qs[i].id));

  return (
    <div className={big ? 'big' : ''} style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      <header className="topbar">
        <div className="topbar-inner">
        <div className="row wrap gap-16">
          <Link to="/" className="row gap-8" style={{ minHeight: 44, fontWeight: 600, textDecoration: 'none' }}><IconBack /> Übersicht</Link>
          <span className="vsep" aria-hidden="true" />
          <span className="stack">
            <span className="topbar-title">Probeprüfung Fragenkatalog</span>
            <span className="small muted">{exam.profile.name} · {qs.length} Fragen</span>
          </span>
        </div>
        <div className="row wrap gap-12">
          <SaveIndicator state={save} onRetry={retry} />
          <span className="vsep" aria-hidden="true" />
          <button type="button" className="btn btn-ghost" aria-pressed={big} aria-label="Größere Schrift" onClick={() => setBig(!big)} style={{ width: 44, padding: 0 }}><span style={{ lineHeight: 1 }}><span style={{ fontSize: 12 }}>A</span><span style={{ fontSize: 17, marginLeft: 1 }}>A</span></span></button>
          <button type="button" className="btn btn-ghost" style={{ width: 44, padding: 0 }} onClick={() => setThemeChoice(theme === 'dark' ? 'light' : 'dark')}
            aria-label={theme === 'dark' ? 'Helles Farbschema' : 'Dunkles Farbschema'} title={theme === 'dark' ? 'Helles Farbschema' : 'Dunkles Farbschema'}>
            {theme === 'dark' ? <IconSun size={17} /> : <IconMoon size={17} />}
          </button>
          <button type="button" className="btn btn-ghost" aria-pressed={hideTimer} onClick={() => setHideTimer(!hideTimer)}>{hideTimer ? 'Zeit zeigen' : 'Zeit ausblenden'}</button>
          {showTimer && (
            <span role="timer" aria-label="Verbleibende Zeit" className={'timer' + (remaining <= 600 ? ' low' : '')}><IconClock /> {mmss(remaining)}</span>
          )}
          <span className="small ink-2"><strong style={{ color: 'var(--ink)' }}>{answeredCount}</strong> / {qs.length} beantwortet</span>
          <button type="button" className="btn btn-primary btn-sm" onClick={() => showView('review')}>Abgabe prüfen</button>
        </div>
        </div>
      </header>
      <div className="progress-line" aria-hidden="true"><span style={{ width: `${(answeredCount / qs.length) * 100}%` }} /></div>

      {view === 'exam' ? (
        <div className="page split">
          <section className="grow stack gap-16" aria-label="Aktuelle Frage">
            <div role="status" aria-live="polite">
              {warn && (
                <div className="banner warn">
                  <span className="row gap-8"><IconClock /> {warn}</span>
                  <button type="button" className="btn btn-ghost" onClick={() => setWarn('')}>Verstanden</button>
                </div>
              )}
            </div>
            <article className="card question-card">
              <div className="row wrap between gap-12">
                <span className="row wrap gap-12">
                  <span className="chip">{q.chapter} · {q.chapterName}</span>
                  <span className="small muted">Frage <strong style={{ color: 'var(--ink)' }}>{cur + 1}</strong> von {qs.length}</span>
                </span>
                <span className="row gap-12">
                  {flagged.has(q.id) && <span className="row gap-4 small" style={{ color: 'var(--bad-text)', fontWeight: 600 }}><IconFlag filled size={14} /> Markiert</span>}
                  <span className="mono small muted">{q.id}</span>
                </span>
              </div>
              <h2 className="question-text">{q.question}</h2>
              <QuestionFigure q={q} />
              <MultiHint />
              <OptionList q={q} selected={answers[q.id] ?? []} onToggle={toggle} />
            </article>
            <div className="row wrap between gap-12">
              <button type="button" className="btn btn-secondary" onClick={() => go(live.current.cur - 1)} disabled={cur === 0}><IconBack /> Zurück</button>
              <div className="row wrap gap-12">
                <button type="button" className="btn btn-secondary" aria-pressed={flagged.has(q.id)} onClick={toggleFlag}
                  style={flagged.has(q.id) ? { background: 'var(--bad-tint)', color: 'var(--bad-text)', borderColor: 'var(--bad)' } : undefined}>
                  <IconFlag size={16} /> {flagged.has(q.id) ? 'Markierung entfernen' : 'Markieren'}
                </button>
                <button type="button" className="btn btn-primary" onClick={() => (live.current.cur < qs.length - 1 ? go(live.current.cur + 1) : showView('review'))}>
                  {cur < qs.length - 1 ? 'Weiter' : 'Zur Abgabe'} <IconNext />
                </button>
              </div>
            </div>
            <p className="tiny muted">Tastatur: <span className="kbd">a</span>–<span className="kbd">d</span> ankreuzen · <span className="kbd">←</span> <span className="kbd">→</span> blättern · <span className="kbd">f</span> markieren</p>
          </section>

          <aside className="side card nav-panel" aria-label="Fragenübersicht">
            <div className="row between" style={{ alignItems: 'baseline' }}>
              <h2 className="serif" style={{ fontSize: 22 }}>Fragenübersicht</h2>
              <span className="small muted">{answeredCount} von {qs.length}</span>
            </div>
            <div className="segmented" role="group" aria-label="Fragen filtern">
              {([['all', 'Alle'], ['open', `Offen (${openIdx.length})`], ['flagged', `Markiert (${flaggedIdx.length})`]] as const).map(([k, label]) => (
                <button key={k} type="button" aria-pressed={navFilter === k} onClick={() => setNavFilter(k)}>{label}</button>
              ))}
            </div>
            {openIdx.length > 0 && (
              <button type="button" className="btn btn-secondary" style={{ justifyContent: 'space-between' }} onClick={() => go(nextOpen)}>
                Nächste offene Frage: {nextOpen + 1} <IconNext size={16} />
              </button>
            )}
            {groups.map((g) => {
              const cells = g.idx.filter(visible);
              if (!cells.length) return null;
              return (
                <div key={g.ch} className="stack gap-8">
                  <div className="row between small"><span style={{ fontWeight: 600 }} className="ink-2">{g.ch} · {g.name}</span><span className="muted">{g.idx.filter((i) => isDone(qs[i].id)).length}/{g.idx.length}</span></div>
                  <div className="nav-grid">
                    {cells.map((i) => {
                      const done = isDone(qs[i].id);
                      const fl = flagged.has(qs[i].id);
                      return (
                        <button key={i} type="button" onClick={() => go(i)} aria-current={i === cur ? 'step' : undefined}
                          aria-label={`Frage ${i + 1}, ${done ? 'beantwortet' : 'offen'}${fl ? ', markiert' : ''}`}
                          className={'nav-cell' + (i === cur ? ' current' : done ? ' done' : '')}>
                          {i + 1}
                          {fl && <span className="flag" style={{ color: 'var(--bad)' }}><IconFlag filled size={11} /></span>}
                          {done && <span className="check"><IconCheck size={10} /></span>}
                        </button>
                      );
                    })}
                  </div>
                </div>
              );
            })}
            {groups.every((g) => !g.idx.some(visible)) && <p className="small muted">{navFilter === 'open' ? 'Alle Fragen sind beantwortet.' : 'Keine Fragen markiert.'}</p>}
            <div className="legend">
              <span><span className="swatch" style={{ background: 'var(--accent)' }} />aktuell</span>
              <span><span className="swatch" style={{ background: 'var(--accent-tint)', border: '1px solid var(--accent-line)' }}><IconCheck size={9} /></span>beantwortet</span>
              <span><span className="swatch" style={{ border: '1px dashed var(--dashed)' }} />offen</span>
              <span style={{ color: 'var(--bad)' }}><IconFlag filled size={12} /><span className="muted">markiert</span></span>
            </div>
          </aside>
        </div>
      ) : (
        <div className="page narrow stack gap-24">
          <div className="stack gap-8">
            <span className="kicker">Vor der Abgabe</span>
            <h1 className="verdict-title" style={{ fontSize: 46 }}>
              {openIdx.length ? `${openIdx.length} ${openIdx.length === 1 ? 'Frage ist' : 'Fragen sind'} noch offen` : 'Alle Fragen beantwortet'}
            </h1>
            <p className="ink-2">Offene Fragen werden als falsch gewertet. Nach der Abgabe kannst du nichts mehr ändern.</p>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: 14 }}>
            {[[answeredCount, 'beantwortet'], [openIdx.length, 'offen'], [flaggedIdx.length, 'markiert'], [mmss(remaining), 'Restzeit']].map(([v, l]) => (
              <div key={String(l)} className="card-flat pad-sm stack gap-4">
                <span className="mono" style={{ fontSize: 26, color: l === 'offen' && openIdx.length ? 'var(--bad-text)' : undefined }}>{v}</span>
                <span className="small muted">{l}</span>
              </div>
            ))}
          </div>
          <ReviewList title="Offene Fragen" idx={openIdx} exam={exam} action="Beantworten" go={go} />
          <ReviewList title="Zur Überprüfung markiert" idx={flaggedIdx} exam={exam} action="Ansehen" go={go} />
          <div className="row wrap between gap-12">
            <button type="button" className="btn btn-secondary" onClick={() => showView('exam')}>Zurück zur Prüfung</button>
            <button type="button" className="btn btn-primary btn-lg" onClick={finish} disabled={submitting || save === 'saving'}>
              {submitting ? 'Wird ausgewertet …' : 'Endgültig abgeben'}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function ReviewList({ title, idx, exam, action, go }: { title: string; idx: number[]; exam: Exam; action: string; go: (i: number) => void }) {
  const [all, setAll] = useState(false);
  if (!idx.length) return null;
  const LIMIT = 8;
  const shown = all ? idx : idx.slice(0, LIMIT);
  return (
    <section className="card pad stack" aria-label={title}>
      <h2 className="serif" style={{ fontSize: 23, marginBottom: 8 }}>{title} <span className="muted" style={{ fontSize: 18 }}>({idx.length})</span></h2>
      {shown.map((i) => {
        const q = exam.questions[i];
        return (
          <button key={i} type="button" onClick={() => go(i)}
            style={{ display: 'grid', gridTemplateColumns: '64px 32px minmax(0,1fr) auto', alignItems: 'center', gap: 12, minHeight: 48, padding: '0 4px', border: 'none', borderTop: '1px solid var(--line-soft)', background: 'transparent', textAlign: 'left', fontSize: 14, cursor: 'pointer' }}>
            <span className="mono muted">Nr. {i + 1}</span>
            <span className="mono" style={{ color: 'var(--accent)' }}>{q.chapter}</span>
            <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{q.question}</span>
            <span style={{ fontWeight: 600, color: 'var(--accent)' }}>{action} →</span>
          </button>
        );
      })}
      {idx.length > LIMIT && (
        <button type="button" className="btn btn-ghost" style={{ alignSelf: 'flex-start', marginTop: 12 }} onClick={() => setAll(!all)}>
          {all ? 'Weniger anzeigen' : `Alle ${idx.length} anzeigen`}
        </button>
      )}
    </section>
  );
}

function SaveIndicator({ state, onRetry }: { state: SaveState; onRetry: () => void }) {
  if (state === 'error') {
    return (
      <span className="saved error" role="alert">
        Nicht gespeichert <button type="button" className="link-btn" onClick={onRetry}>Erneut versuchen</button>
      </span>
    );
  }
  return (
    <span className="saved" aria-live="polite">
      {state === 'saving' ? 'Speichert …' : <><span style={{ color: 'var(--ok)' }}><IconCheck size={15} /></span> Antworten gespeichert</>}
    </span>
  );
}
