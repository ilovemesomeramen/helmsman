import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { api, type ChapterProgress, type Dashboard as DashboardData, type Meta } from '../api';
import { IconNext } from '../components/icons';
import { LoadError } from '../components/LoadError';
import { ExamCountdown } from '../components/ExamCountdown';
import { PageHeader } from '../components/PageHeader';
import { Sparkline } from '../components/Sparkline';
import { ProgressBar, ProgressLegend, split } from '../components/Progress';
import { num, pct, plural, shortDate } from '../format';

interface Step { title: string; text: string; to: string }

function recommend(d: DashboardData): { kicker: string; title: string; steps: Step[]; cta: string; to: string } {
  if (d.activeExam) {
    return {
      kicker: 'Laufende Probeprüfung',
      title: 'Deine Probeprüfung läuft noch.',
      steps: [{ title: 'Probeprüfung fortsetzen', text: 'Antworten sind gespeichert, die Zeit läuft weiter.', to: `/pruefung/${d.activeExam.id}` }],
      cta: 'Fortsetzen',
      to: `/pruefung/${d.activeExam.id}`,
    };
  }
  const failed = new Set(d.recentExams[0]?.failedChapters ?? []);
  const started = d.chapters.filter((c) => c.seen > 0);
  // Weakest = lowest share of right latest answers (chapters with a few answers only count once they have 5).
  const acc = (c: ChapterProgress) => (c.seen >= 5 ? split(c).accuracy ?? 100 : 100);
  const weakest = [...started].sort((a, b) => Number(failed.has(b.id)) - Number(failed.has(a.id)) || acc(a) - acc(b) || a.seen - b.seen)[0];
  const steps: Step[] = [];
  if (d.totals.due > 0) {
    steps.push({ title: plural(d.totals.due, 'Wiederholung', 'Wiederholungen'), text: 'Fragen, die laut Lernplan heute wieder dran sind', to: '/ueben?modus=due' });
  }
  if (weakest) {
    steps.push({
      title: `${weakest.id} ${weakest.name}`,
      text: failed.has(weakest.id)
        ? 'lag in der letzten Probeprüfung unter 50 % – das allein reicht zum Durchfallen'
        : weakest.seen >= 5 && split(weakest).accuracy !== null
          ? `${split(weakest).accuracy} % zuletzt richtig – dein schwächstes Sachgebiet`
          : `erst ${weakest.seen} von ${weakest.families} Fragengruppen bearbeitet`,
      to: `/ueben?kapitel=${weakest.id}`,
    });
  }
  if (!started.length) {
    steps.push({ title: 'Mit einem Sachgebiet beginnen', text: 'z. B. A Jachtbedienung – zehn Fragen pro Runde', to: '/ueben?kapitel=A' });
    steps.push({ title: 'Erste Probeprüfung', text: 'als Standortbestimmung: Wo stehst du schon?', to: '/pruefung' });
    return { kicker: 'Willkommen an Bord', title: 'Lege los: erst üben, dann eine Probeprüfung.', steps, cta: 'Üben starten', to: steps[0].to };
  }
  const title = d.totals.due > 0 && weakest
    ? `Erst die fälligen Wiederholungen, dann ${weakest.name}.`
    : weakest ? `Weiter mit ${weakest.name}.` : 'Heute ist nichts fällig.';
  return { kicker: 'Heute empfohlen', title, steps, cta: 'Lernen starten', to: steps[0]?.to ?? '/ueben' };
}

export function Dashboard() {
  const dash = useQuery({ queryKey: ['dashboard'], queryFn: api.dashboard });
  const meta = useQuery({ queryKey: ['meta'], queryFn: api.meta, staleTime: Infinity });
  if (dash.isError || meta.isError) return <LoadError what="Übersicht" />;
  if (!dash.data || !meta.data) return <p className="muted">Lade …</p>;
  return <DashboardView d={dash.data} meta={meta.data} />;
}

function DashboardView({ d, meta }: { d: DashboardData; meta: Meta }) {
  const profile = meta.profiles.find((p) => p.id === 'fb2_motor_segel') ?? meta.profiles[0];
  const rec = recommend(d);
  const tot = split(d.totals);
  const last = d.recentExams[0];
  const failedLast = new Set(last?.failedChapters ?? []);
  const history = [...d.recentExams].reverse().slice(-8);

  return (
    <>
      <PageHeader
        kicker={`FB2 · ${profile.name.replace('FB2 ', '')}`}
        title="Übersicht"
        actions={
          <Link to="/pruefung" className="btn btn-secondary">
            Probeprüfung <span className="muted" style={{ fontWeight: 400 }}>{profile.total} Fragen · {profile.durationMinutes} min</span>
          </Link>
        }
      />

      <ExamCountdown d={d} />

      <section className="card pad row wrap between gap-28" aria-labelledby="today-title">
        <div className="stack gap-12" style={{ flex: '999 1 460px', minWidth: 0 }}>
          <span className="kicker">{rec.kicker}</span>
          <h2 id="today-title" className="headline">{rec.title}</h2>
          {rec.steps.length === 1 && (
            <p className="ink-2 measure"><strong style={{ color: 'var(--ink)' }}>{rec.steps[0].title}</strong> – {rec.steps[0].text}</p>
          )}
          {rec.steps.length > 1 && (
            <ol className="step-list">
              {rec.steps.map((s, i) => (
                <li key={s.title}>
                  <Link to={s.to} className="step-row">
                    <span className="step-num">{i + 1}</span>
                    <span><strong>{s.title}</strong> <span className="muted">– {s.text}</span></span>
                    <span className="chev"><IconNext size={16} /></span>
                  </Link>
                </li>
              ))}
            </ol>
          )}
        </div>
        <Link to={rec.to} className="btn btn-primary btn-lg">{rec.cta} <IconNext /></Link>
      </section>

      <section className="grid-auto" aria-label="Prüfungsteile">
        <article className="card pad stack gap-16">
          <div className="row between"><h2 className="section-title">Fragenkatalog</h2><span className="tiny muted">Teil 1 von 3</span></div>
          <div className="part-value">
            <span className="big">{d.totals.seen ? num(d.totals.seen) : '–'}</span>
            <span className="muted">{d.totals.seen ? `von ${num(d.totals.families)} Fragengruppen bearbeitet` : 'noch nicht begonnen'}</span>
          </div>
          <ProgressBar c={d.totals} height={10} />
          <div className="stack gap-8 small ink-2">
            {d.totals.seen > 0 && <ProgressLegend c={d.totals} showNew={false} />}
            <span className="muted">
              {tot.accuracy !== null && <>{tot.accuracy} % zuletzt richtig · </>}
              {last ? `Letzte Probeprüfung: ${pct(last.ratio)} % · ${last.passed ? 'bestanden' : 'nicht bestanden'}` : 'Noch keine Probeprüfung'}
            </span>
          </div>
        </article>
        {(['Kartenarbeit', 'Gezeitenarbeit'] as const).map((name, i) => (
          <article key={name} className="card-flat pad stack gap-16" style={{ background: 'transparent' }}>
            <div className="row between"><h2 className="section-title">{name}</h2><span className="tiny muted">Teil {i + 2} von 3</span></div>
            <div className="part-value muted"><span className="big">–</span></div>
            <div className="bar" aria-hidden="true"><span style={{ width: 0 }} /></div>
            <div className="stack gap-4 small muted">
              <span>Folgt in der nächsten Version der App.</span>
              <span>{name === 'Kartenarbeit' ? 'Karte MK 16 · 16 + 4 Aufgaben · bestanden ab 75 %' : '4 Aufgaben · bestanden ab 75 %'}</span>
            </div>
          </article>
        ))}
      </section>

      <div className="split">
        <section className="card pad grow" aria-labelledby="sg-title">
          <div className="row wrap between gap-12" style={{ alignItems: 'baseline', marginBottom: 8 }}>
            <h2 id="sg-title" className="section-title">Sachgebiete</h2>
            <ProgressLegend />
          </div>
          <div className="scroll-x">
            <table className="table chapter-table">
              <thead>
                <tr>
                  <th scope="col">Sachgebiet</th>
                  <th scope="col" className="num wide-only" title="Bearbeitete von allen Fragengruppen">Bearbeitet</th>
                  <th scope="col" className="num wide-only" title="Fragen aus diesem Sachgebiet in der Probeprüfung">In Prüfung</th>
                  <th scope="col" className="progress-col">Fortschritt</th>
                  <th scope="col" className="num" title="Anteil der bearbeiteten Fragengruppen, deren letzte Antwort richtig war">Richtig</th>
                  <th scope="col" aria-label="Aktion" />
                </tr>
              </thead>
              <tbody>
                {d.chapters.map((c) => (
                  <ChapterRow key={c.id} c={c} quota={profile.quotas[c.id] ?? 0} risk={failedLast.has(c.id)} />
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <div className="side stack gap-24">
          <section className="card pad stack" aria-labelledby="le-title">
            <h2 id="le-title" className="section-title" style={{ marginBottom: 8 }}>Letzte Probeprüfungen</h2>
            {history.length >= 2 && (
              <div style={{ marginBottom: 12 }}>
                <Sparkline values={history.map((e) => e.ratio)} labels={[shortDate(history[0].submittedAt), shortDate(history[history.length - 1].submittedAt)]} threshold={profile.passOverall} />
              </div>
            )}
            {d.recentExams.length === 0 && <p className="small muted" style={{ padding: '8px 0' }}>Noch keine Probeprüfung abgelegt. Die Ergebnisse erscheinen hier mit Verlauf.</p>}
            {d.recentExams.slice(0, 3).map((e) => (
              <Link key={e.id} to={`/pruefung/${e.id}/ergebnis`} className="exam-line">
                <span className="small" style={{ fontWeight: 500 }}><span className="mono">{e.correct}/{e.total}</span> · {pct(e.ratio)} %</span>
                <span className={'status-dot ' + (e.passed ? 'pass' : 'fail')}>{e.passed ? 'Bestanden' : 'Nicht bestanden'}</span>
                <span className="detail">{shortDate(e.submittedAt)} · {e.passed ? 'alle Sachgebiete ≥ 50 %' : e.failedChapters.length ? `${e.failedChapters.join(', ')} unter 50 %` : 'gesamt unter 75 %'}</span>
              </Link>
            ))}
          </section>

          <section className="card-flat pad stack gap-12 small ink-2" style={{ background: 'transparent' }} aria-labelledby="rules-title">
            <h2 id="rules-title" className="section-title" style={{ color: 'var(--ink)' }}>So wird bewertet</h2>
            {[
              <>Eine Frage zählt nur, wenn <strong>alle vier</strong> Antworten richtig angekreuzt bzw. freigelassen sind.</>,
              <>Mindestens <strong>{pct(profile.passOverall)} %</strong> aller Fragen richtig.</>,
              <>In <strong>jedem Sachgebiet</strong> mindestens {pct(profile.passPerChapter)} % richtig.</>,
            ].map((t, i) => (
              <div key={i} className="row gap-12" style={{ alignItems: 'flex-start' }}>
                <span className="step-num">{i + 1}</span>
                <span>{t}</span>
              </div>
            ))}
            <span className="tiny muted">JachtVO Anlage 10, BGBl. II Nr. 365/2020</span>
          </section>
        </div>
      </div>
    </>
  );
}

function ChapterRow({ c, quota, risk }: { c: ChapterProgress; quota: number; risk: boolean }) {
  return (
    <tr>
      <td>
        <span className="row gap-12">
          <span className="mono chapter-id">{c.id}</span>
          <span style={{ fontWeight: 500 }}>{c.name}</span>
          {risk && <span className="tag-risk" title="In der letzten Probeprüfung unter 50 %">Risiko</span>}
        </span>
      </td>
      <td className="mono small num wide-only">{c.seen}/{c.families}</td>
      <td className="mono small num wide-only">{quota || '–'}</td>
      <td className="progress-col">
        {c.seen === 0 ? <span className="small muted">noch nicht begonnen</span> : <ProgressBar c={c} />}
      </td>
      <td className="mono small num">{c.seen && split(c).accuracy !== null ? `${split(c).accuracy} %` : '–'}</td>
      <td className="num">
        <Link to={`/ueben?kapitel=${c.id}`} className="small table-action">Üben</Link>
      </td>
    </tr>
  );
}
