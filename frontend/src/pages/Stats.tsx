import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { api, CHAPTER_ORDER, type Dashboard, type ExamSummary, type Stats as StatsData } from '../api';
import { longDate, pct, shortDate } from '../format';
import { PageHeader } from '../components/PageHeader';
import { ProgressBar, ProgressLegend, split } from '../components/Progress';
import { ActivityChart } from '../components/ActivityChart';
import { Calibration } from '../components/Calibration';
import { Sparkline } from '../components/Sparkline';
import { UNIT_META, UNIT_ORDER, unitCounts } from '../lights/types';

const fmt = (n: number) => n.toLocaleString('de-AT');

export function Stats() {
  const stats = useQuery({ queryKey: ['stats'], queryFn: api.stats, staleTime: 0, refetchOnMount: 'always' });
  const dash = useQuery({ queryKey: ['dashboard'], queryFn: api.dashboard, refetchOnMount: 'always' });
  const exams = useQuery({ queryKey: ['exams'], queryFn: api.exams });

  return (
    <>
      <PageHeader title="Statistik" actions={<Link to="/pruefung" className="btn btn-secondary">Neue Probeprüfung</Link>} />
      {stats.isError && (
        <p role="alert" className="banner warn">Statistik nicht verfügbar. Server neu starten: uv run run.py</p>
      )}
      {stats.data && dash.data && <StatsView s={stats.data} d={dash.data} />}
      <LightsProgress />
      <ExamList exams={exams.data} />
    </>
  );
}

function StatsView({ s, d }: { s: StatsData; d: Dashboard }) {
  const t = s.totals;
  const tot = split(d.totals);
  const byId = Object.fromEntries(s.chapters.map((c) => [c.id, c]));

  if (t.answers === 0) {
    return (
      <section className="card pad empty">
        <p className="muted">Noch keine Antworten.</p>
        <Link to="/ueben" className="btn btn-primary">Jetzt üben</Link>
      </section>
    );
  }

  return (
    <>
      <section className="kpi-grid" aria-label="Kennzahlen">
        <div className="card kpi">
          <span className="label">Antworten</span>
          <span className="value">{fmt(t.answers)}</span>
          {t.exam > 0 && <span className="sub">{fmt(t.practice)} Üben · {fmt(t.exam)} Probeprüfung</span>}
        </div>
        <div className="card kpi">
          <span className="label">Trefferquote</span>
          <span className="value">{pct(t.correct / t.answers)}<span className="unit">%</span></span>
          <span className="sub">{fmt(t.correct)} von {fmt(t.answers)} · Ziel 75 %</span>
        </div>
        <div className="card kpi">
          <span className="label">Bearbeitet</span>
          <span className="value">{tot.coverage}<span className="unit">%</span></span>
          <span className="sub">{fmt(d.totals.seen)} von {fmt(d.totals.families)} Fragengruppen</span>
        </div>
        <div className="card kpi">
          <span className="label">Lernserie</span>
          <span className="value">{t.streak}<span className="unit">{t.streak === 1 ? 'Tag' : 'Tage'}</span></span>
          <span className="sub">heute {fmt(t.todayAnswers)} Antworten</span>
        </div>
      </section>

      <section className="card pad stack gap-16" aria-labelledby="act">
        <div className="row wrap between gap-12">
          <h2 id="act" className="section-title">Aktivität</h2>
          <span className="plegend">
            <span><span className="sw pbar-right" aria-hidden="true" />richtig</span>
            <span><span className="sw pbar-wrong" aria-hidden="true" />falsch</span>
          </span>
        </div>
        <ActivityChart daily={s.daily} />
      </section>

      <section className="card pad stack gap-12" aria-labelledby="sg">
        <div className="row wrap between gap-12">
          <h2 id="sg" className="section-title">Sachgebiete</h2>
          <ProgressLegend />
        </div>
        <div className="scroll-x">
          <table className="table" style={{ minWidth: 640 }}>
            <thead>
              <tr>
                <th scope="col">Sachgebiet</th>
                <th scope="col" style={{ width: '32%' }}>Fragengruppen</th>
                <th scope="col" style={{ textAlign: 'right' }}>Bearbeitet</th>
                <th scope="col" style={{ textAlign: 'right' }} title="Alle Antworten in diesem Sachgebiet">Antworten</th>
                <th scope="col" style={{ textAlign: 'right' }} title="Anteil richtiger Antworten über alle Antworten">Trefferquote</th>
                <th scope="col" style={{ textAlign: 'right' }}>Sicher</th>
                <th scope="col" style={{ textAlign: 'right' }}>Fällig</th>
              </tr>
            </thead>
            <tbody>
              {CHAPTER_ORDER.map((id) => {
                const c = d.chapters.find((x) => x.id === id);
                const a = byId[id];
                if (!c) return null;
                return (
                  <tr key={id}>
                    <td><span className="row gap-12"><span className="mono" style={{ width: 14, color: 'var(--accent)', fontWeight: 500 }}>{id}</span><span style={{ fontWeight: 500 }}>{c.name}</span></span></td>
                    <td><ProgressBar c={c} /></td>
                    <td className="mono small" style={{ textAlign: 'right' }}>{c.seen}/{c.families}</td>
                    <td className="mono small" style={{ textAlign: 'right' }}>{a?.answers || '–'}</td>
                    <td className="mono small" style={{ textAlign: 'right' }}>{a?.answers ? `${pct(a.correct / a.answers)} %` : '–'}</td>
                    <td className="mono small" style={{ textAlign: 'right' }}>{c.sure || '–'}</td>
                    <td className="mono small" style={{ textAlign: 'right' }}>{c.due || '–'}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="tiny muted">
          Richtig/falsch: letzte Antwort. Sicher: zweimal in Folge richtig und „sicher“, mit Tagen Abstand.
        </p>
      </section>

      <section className="card pad stack gap-16" aria-labelledby="conf">
        <h2 id="conf" className="section-title">Selbsteinschätzung</h2>
        <Calibration cal={s.calibration} confidence={s.confidence} />
      </section>
    </>
  );
}

function LightsProgress() {
  const q = useQuery({ queryKey: ['lights'], queryFn: api.lights, staleTime: 30_000 });
  if (!q.data) return null;
  return (
    <section className="card pad stack gap-12" aria-labelledby="li">
      <div className="row wrap between gap-12">
        <h2 id="li" className="section-title">Lichter & Signale</h2>
        <ProgressLegend />
      </div>
      <div className="scroll-x">
        <table className="table" style={{ minWidth: 520 }}>
          <tbody>
            {UNIT_ORDER.map((u) => {
              const c = unitCounts(q.data, [u]);
              const due = c.due;
              return (
                <tr key={u}>
                  <td style={{ fontWeight: 500, width: 160 }}><Link to={`/lichter/${u}`} style={{ color: 'inherit', textDecoration: 'none' }}>{UNIT_META[u].title}</Link></td>
                  <td><ProgressBar c={c} /></td>
                  <td className="mono small" style={{ textAlign: 'right', width: 70 }}>{c.seen}/{c.families}</td>
                  <td className="small muted" style={{ textAlign: 'right', width: 80 }}>{due ? `${due} fällig` : ''}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function ExamList({ exams }: { exams: ExamSummary[] | undefined }) {
  if (!exams) return null;
  const history = [...exams].reverse();
  return (
    <section className="card pad stack gap-12" aria-labelledby="ex">
      <h2 id="ex" className="section-title">Probeprüfungen</h2>
      {exams.length === 0 ? (
        <p className="small muted">Noch keine abgegeben.</p>
      ) : (
        <>
          {history.length >= 2 && (
            <div style={{ maxWidth: 520 }}>
              <Sparkline values={history.map((e) => e.ratio)} labels={[shortDate(history[0].submittedAt), shortDate(history[history.length - 1].submittedAt)]} threshold={0.75} />
            </div>
          )}
          <div className="stack">
            {exams.map((e) => (
              <Link key={e.id} to={`/pruefung/${e.id}/ergebnis`} className="exam-line">
                <span style={{ fontWeight: 500 }}><span className="mono">{e.correct}/{e.total}</span> · {pct(e.ratio)} %</span>
                <span className={'status-dot ' + (e.passed ? 'pass' : 'fail')}>{e.passed ? 'Bestanden' : 'Nicht bestanden'}</span>
                <span className="detail">{longDate(e.submittedAt)}{e.failedChapters.length ? ` · unter 50 %: ${e.failedChapters.join(', ')}` : ''}</span>
              </Link>
            ))}
          </div>
        </>
      )}
    </section>
  );
}
