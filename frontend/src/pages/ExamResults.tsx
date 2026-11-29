import { useState } from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { api, CHAPTER_ORDER, type ChapterId, type Exam, type ExamResult } from '../api';
import { errorSummary, OptionList, QuestionFigure } from '../components/Question';
import { IconBack } from '../components/icons';
import { longDate, mmss, pct } from '../format';

export function ExamResults() {
  const { id = '' } = useParams();
  const exam = useQuery({ queryKey: ['exam', id], queryFn: () => api.exam(id) });
  if (exam.isError) return <div className="page"><p role="alert">Prüfung nicht gefunden. <Link to="/">Zur Übersicht</Link></p></div>;
  if (!exam.data) return <div className="page muted">Lade Auswertung …</div>;
  if (exam.data.status === 'running') return <Navigate to={`/pruefung/${id}`} replace />;
  if (!exam.data.result) return <div className="page"><p>Diese Prüfung wurde ohne Wertung beendet. <Link to="/">Zur Übersicht</Link></p></div>;
  return <Results exam={exam.data} result={exam.data.result} />;
}

function verdictReason(r: ExamResult, exam: Exam, names: Record<string, string>): string {
  const needed = Math.ceil(exam.profile.total * exam.profile.passOverall);
  const failed = CHAPTER_ORDER.filter((c) => r.chapters[c] && !r.chapters[c].passed);
  const chapterText = failed.map((c) => `${c} ${names[c]} (${r.chapters[c].correct}/${r.chapters[c].total})`).join(', ');
  if (r.passed) return `Mindestens ${pct(exam.profile.passOverall)} % aller Fragen und in jedem Sachgebiet mindestens ${pct(exam.profile.passPerChapter)} % richtig.`;
  if (r.correct < needed) return `Gesamt unter ${pct(exam.profile.passOverall)} %: ${r.correct} richtig, nötig sind ${needed}.` + (failed.length ? ` Außerdem unter ${pct(exam.profile.passPerChapter)} %: ${chapterText}.` : '');
  return `Trotz ${pct(r.ratio)} % gesamt: ${chapterText} unter der ${pct(exam.profile.passPerChapter)} %-Grenze je Sachgebiet.`;
}

function Results({ exam, result }: { exam: Exam; result: ExamResult }) {
  const [filter, setFilter] = useState<'wrong' | 'all'>('wrong');
  const [limit, setLimit] = useState(10);
  const names = Object.fromEntries(exam.questions.map((q) => [q.chapter, q.chapterName])) as Record<string, string>;
  const graded = Object.fromEntries(result.questions.map((g) => [g.id, g]));
  const chapters = CHAPTER_ORDER.filter((c) => result.chapters[c]);
  const wrong = result.questions.filter((g) => !g.correct);
  const wrongAnswered = wrong.filter((g) => g.given.length > 0);
  const weakest = [...chapters]
    .filter((c) => result.chapters[c].correct < result.chapters[c].total)
    .sort((a, b) => result.chapters[a].ratio - result.chapters[b].ratio)
    .slice(0, 2);
  const shown = exam.questions.filter((q) => filter === 'all' || !graded[q.id].correct);

  return (
    <div style={{ minHeight: '100vh' }}>
      <header className="topbar">
        <div className="row wrap gap-16">
          <Link to="/" className="row gap-8" style={{ minHeight: 44, fontWeight: 600, textDecoration: 'none' }}><IconBack /> Übersicht</Link>
          <span className="vsep" aria-hidden="true" />
          <span className="stack">
            <span className="topbar-title">Auswertung Probeprüfung</span>
            <span className="small muted">{exam.profile.name} · abgegeben {exam.submittedAt ? longDate(exam.submittedAt) : ''}</span>
          </span>
        </div>
      </header>

      <div className="page stack gap-24" style={{ maxWidth: 1240 }}>
        <section className={'card verdict ' + (result.passed ? 'pass' : 'fail')} aria-label="Ergebnis">
          <div className="stack gap-12" style={{ flex: '999 1 420px', minWidth: 0 }}>
            <span className="kicker" style={{ color: result.passed ? 'var(--ok)' : 'var(--bad-text)' }}>Prüfungsteil Fragenkatalog</span>
            <h1 className="verdict-title">{result.passed ? 'Bestanden' : 'Nicht bestanden'}</h1>
            <p className="ink-2" style={{ fontSize: 16 }}>{verdictReason(result, exam, names)}</p>
          </div>
          <div className="row wrap gap-28" style={{ flex: '1 1 320px', justifyContent: 'flex-end' }}>
            <div className="stack">
              <span className="small muted">Richtig</span>
              <span className="big-number">{result.correct}<span className="muted" style={{ fontSize: 20 }}>/{result.total}</span></span>
              <span className="small muted">nötig: {Math.ceil(exam.profile.total * exam.profile.passOverall)} ({pct(exam.profile.passOverall)} %)</span>
            </div>
            <div className="stack">
              <span className="small muted">Quote</span>
              <span className="big-number">{pct(result.ratio)} %</span>
              <span className="small muted">Zeit: {mmss(exam.usedSeconds ?? 0)} min</span>
            </div>
          </div>
        </section>

        <section className="card pad stack gap-12" aria-labelledby="next">
          <h2 id="next" className="section-title">Als Nächstes</h2>
          <div className="grid-auto" style={{ gap: 12 }}>
            {weakest.map((c) => (
              <Link key={c} to={`/ueben?kapitel=${c}`} className="step-card">
                <span className="kicker" style={{ fontSize: 11, color: result.chapters[c].passed ? undefined : 'var(--bad-text)' }}>
                  {result.chapters[c].passed ? 'Schwächstes Sachgebiet' : `Unter der ${pct(exam.profile.passPerChapter)} %-Grenze`}
                </span>
                <span style={{ fontWeight: 600, fontSize: 16 }}>{c} · {names[c]}</span>
                <span className="small muted">{result.chapters[c].correct} von {result.chapters[c].total} richtig in dieser Probeprüfung.</span>
                <span className="small" style={{ fontWeight: 600, color: 'var(--accent)', marginTop: 4 }}>Sachgebiet üben →</span>
              </Link>
            ))}
            {wrongAnswered.length > 0 && (
              <Link to="/ueben?modus=wrong" className="step-card">
                <span className="kicker" style={{ fontSize: 11 }}>Wiederholung</span>
                <span style={{ fontWeight: 600, fontSize: 16 }}>{wrongAnswered.length} falsch beantwortete Fragen</span>
                <span className="small muted">Sind samt ähnlichen Fragen in deiner Wiederholung und morgen wieder dran. Unbeantwortete Fragen bleiben neu.</span>
                <span className="small" style={{ fontWeight: 600, color: 'var(--accent)', marginTop: 4 }}>Jetzt wiederholen →</span>
              </Link>
            )}
            <Link to="/pruefung" className="step-card">
              <span className="kicker" style={{ fontSize: 11 }}>Nochmal</span>
              <span style={{ fontWeight: 600, fontSize: 16 }}>Neue Probeprüfung</span>
              <span className="small muted">Mit neu gezogenen Fragen derselben Aufteilung.</span>
              <span className="small" style={{ fontWeight: 600, color: 'var(--accent)', marginTop: 4 }}>Starten →</span>
            </Link>
          </div>
        </section>

        <section className="card pad stack gap-4" aria-labelledby="sg">
          <div className="row wrap between gap-12" style={{ alignItems: 'baseline', marginBottom: 8 }}>
            <h2 id="sg" className="section-title">Sachgebiete</h2>
            <span className="small muted">Strich = {pct(exam.profile.passPerChapter)} %-Grenze je Sachgebiet</span>
          </div>
          {chapters.map((c: ChapterId) => {
            const ch = result.chapters[c];
            const p = pct(ch.ratio);
            return (
              <div key={c} className="chapter-row">
                <span style={{ fontWeight: 500 }}><span className="mono" style={{ color: 'var(--accent)', fontWeight: 600, marginRight: 8 }}>{c}</span>{names[c]}</span>
                <span className="bar thick" aria-hidden="true">
                  <span style={{ width: `${p}%`, background: ch.passed ? 'var(--ok)' : 'var(--bad)' }} />
                  <span className="marker" style={{ left: `${pct(exam.profile.passPerChapter)}%` }} />
                </span>
                <span className="mono" style={{ fontWeight: 600, textAlign: 'right' }}>{ch.correct}/{ch.total}</span>
                <span className="status small" style={{ fontWeight: 600, textAlign: 'right', color: ch.passed ? 'var(--ok)' : 'var(--bad-text)' }}>
                  {p} % · {ch.passed ? 'ok' : `unter ${pct(exam.profile.passPerChapter)} %`}
                </span>
              </div>
            );
          })}
        </section>

        <section className="card pad stack gap-16" aria-labelledby="rv">
          <div className="row wrap between gap-12">
            <h2 id="rv" className="section-title">Fragen durchsehen</h2>
            <div className="segmented" role="group" aria-label="Filter" style={{ minWidth: 260 }}>
              <button type="button" aria-pressed={filter === 'wrong'} onClick={() => { setFilter('wrong'); setLimit(10); }}>Falsch ({wrong.length})</button>
              <button type="button" aria-pressed={filter === 'all'} onClick={() => { setFilter('all'); setLimit(10); }}>Alle ({result.total})</button>
            </div>
          </div>
          <div className="row wrap gap-16 small ink-2">
            <span className="row gap-8"><span className="swatch" style={{ background: 'var(--ok-tint)', border: '1.5px solid var(--ok)' }} />richtig angekreuzt</span>
            <span className="row gap-8"><span className="swatch" style={{ background: 'var(--bad-tint)', border: '1.5px solid var(--bad)' }} />falsch angekreuzt</span>
            <span className="row gap-8"><span className="swatch" style={{ border: '1.5px dashed var(--ok)' }} />richtige Antwort fehlt</span>
          </div>
          {shown.length === 0 && <p className="muted">Keine falschen Antworten – stark!</p>}
          {shown.slice(0, limit).map((q) => {
            const g = graded[q.id];
            return (
              <article key={q.id} className="review-item">
                <div className="row wrap between gap-12">
                  <span className="small muted">Frage {(q.index ?? 0) + 1} · {q.chapter} {q.chapterName} · <span className="mono">{q.id}</span> · S. {q.page}</span>
                  <span className={'result-chip ' + (g.correct ? 'ok' : 'bad')}>{g.correct ? 'Richtig' : errorSummary(g.given, g.expected)}</span>
                </div>
                <h3 style={{ fontSize: 17, fontWeight: 600, lineHeight: 1.45 }}>{q.question}</h3>
                <QuestionFigure q={q} />
                <div className="review-options"><OptionList q={q} selected={g.given} correct={g.expected} /></div>
              </article>
            );
          })}
          {shown.length > limit && (
            <button type="button" className="btn btn-secondary" style={{ alignSelf: 'center' }} onClick={() => setLimit(limit + 10)}>
              Weitere {Math.min(10, shown.length - limit)} anzeigen <span className="muted" style={{ fontWeight: 400 }}>({shown.length - limit} übrig)</span>
            </button>
          )}
        </section>
      </div>
    </div>
  );
}
