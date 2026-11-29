import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { api, type ChapterProgress, type Dashboard as DashboardData, type Meta } from '../api';
import { IconNext } from '../components/icons';
import { Sparkline } from '../components/Sparkline';
import { pct, plural, shortDate } from '../format';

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
  const weakest = [...started].sort((a, b) => Number(failed.has(b.id)) - Number(failed.has(a.id)) || a.mastery - b.mastery)[0];
  const steps: Step[] = [];
  if (d.totals.due > 0) {
    steps.push({ title: plural(d.totals.due, 'Wiederholung', 'Wiederholungen'), text: 'Fragen, die laut Lernplan heute wieder dran sind', to: '/ueben?modus=due' });
  }
  if (weakest) {
    steps.push({
      title: `${weakest.id} ${weakest.name}`,
      text: failed.has(weakest.id)
        ? 'lag in der letzten Probeprüfung unter 50 % – das allein reicht zum Durchfallen'
        : `${weakest.mastery} % sicher – dein schwächstes Sachgebiet`,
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
  if (dash.isError || meta.isError) return <p role="alert">Die Daten konnten nicht geladen werden. Läuft der Server (uv run run.py)?</p>;
  if (!dash.data || !meta.data) return <p className="muted">Lade …</p>;
  return <DashboardView d={dash.data} meta={meta.data} />;
}

function DashboardView({ d, meta }: { d: DashboardData; meta: Meta }) {
  const profile = meta.profiles.find((p) => p.id === 'fb2_motor_segel') ?? meta.profiles[0];
  const rec = recommend(d);
  const mastery = d.totals.families ? Math.round((d.totals.sure / d.totals.families) * 100) : 0;
  const last = d.recentExams[0];
  const failedLast = new Set(last?.failedChapters ?? []);
  const history = [...d.recentExams].reverse().slice(-8);

  return (
    <>
      <header className="row wrap between gap-24" style={{ alignItems: 'flex-end' }}>
        <div className="stack gap-8">
          <span className="kicker">FB2 · {profile.name.replace('FB2 ', '')}</span>
          <h1 className="page-title">Übersicht</h1>
        </div>
        <Link to="/pruefung" className="btn btn-secondary">
          Probeprüfung <span className="muted" style={{ fontWeight: 400 }}>{profile.total} Fragen · {profile.durationMinutes} min</span>
        </Link>
      </header>

      <section className="card pad row wrap between gap-28" aria-labelledby="today-title">
        <div className="stack gap-12" style={{ flex: '999 1 460px', minWidth: 0 }}>
          <span className="kicker">{rec.kicker}</span>
          <h2 id="today-title" className="serif" style={{ fontSize: 32, lineHeight: 1.15 }}>{rec.title}</h2>
          {rec.steps.length > 0 && (
            <ol className="stack" style={{ listStyle: 'none', padding: 0, margin: 0 }}>
              {rec.steps.map((s, i) => (
                <li key={s.title} style={{ display: 'grid', gridTemplateColumns: '28px minmax(0,1fr) auto', gap: 12, alignItems: 'baseline', padding: '10px 0', borderTop: '1px solid var(--line-soft)', fontSize: 14 }}>
                  <span className="serif" style={{ fontSize: 19, color: 'var(--accent)' }}>{i + 1}</span>
                  <span><strong>{s.title}</strong> <span className="muted">– {s.text}</span></span>
                  <Link to={s.to} className="small" style={{ fontWeight: 600 }}>Los</Link>
                </li>
              ))}
            </ol>
          )}
        </div>
        <Link to={rec.to} className="btn btn-primary btn-lg">{rec.cta} <IconNext /></Link>
      </section>

      <section className="grid-auto" aria-label="Prüfungsteile">
        <article className="card pad stack gap-16">
          <div className="row between"><h2 className="serif" style={{ fontSize: 23 }}>Fragenkatalog</h2><span className="tiny muted">Teil 1 von 3</span></div>
          <div className="row gap-8" style={{ alignItems: 'baseline' }}>
            <span className="serif" style={{ fontSize: 54, fontWeight: 400, lineHeight: 1 }}>{d.totals.seen ? `${mastery} %` : '–'}</span>
            <span className="muted">{d.totals.seen ? 'sicher beherrscht' : 'noch nicht begonnen'}</span>
          </div>
          <div className="bar" aria-hidden="true"><span style={{ width: `${mastery}%` }} /></div>
          <div className="stack gap-4 small ink-2">
            <span>{d.totals.sure.toLocaleString('de-AT')} von {d.totals.families.toLocaleString('de-AT')} Fragengruppen sicher</span>
            <span className="muted">{last ? `Letzte Probeprüfung: ${pct(last.ratio)} % · ${last.passed ? 'bestanden' : 'nicht bestanden'}` : 'Noch keine Probeprüfung'}</span>
          </div>
        </article>
        {(['Kartenarbeit', 'Gezeitenarbeit'] as const).map((name, i) => (
          <article key={name} className="card-flat pad stack gap-16" style={{ background: 'transparent' }}>
            <div className="row between"><h2 className="serif" style={{ fontSize: 23 }}>{name}</h2><span className="tiny muted">Teil {i + 2} von 3</span></div>
            <span className="serif muted" style={{ fontSize: 54, fontWeight: 400, lineHeight: 1 }}>–</span>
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
            <span className="small muted">Sicher = mindestens zweimal in Folge sicher richtig</span>
          </div>
          <div className="scroll-x">
            <table className="table" style={{ minWidth: 640 }}>
              <thead>
                <tr>
                  <th scope="col">Sachgebiet</th>
                  <th scope="col">Gruppen</th>
                  <th scope="col" style={{ textAlign: 'right' }}>In Prüfung</th>
                  <th scope="col" style={{ width: '36%', paddingLeft: 28 }}>Sicher</th>
                  <th scope="col"><span className="sr-only">Aktion</span></th>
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
            <h2 id="le-title" className="serif" style={{ fontSize: 23, marginBottom: 8 }}>Letzte Probeprüfungen</h2>
            {history.length >= 2 && (
              <div style={{ marginBottom: 12 }}>
                <Sparkline values={history.map((e) => e.ratio)} labels={[shortDate(history[0].submittedAt), shortDate(history[history.length - 1].submittedAt)]} threshold={profile.passOverall} />
              </div>
            )}
            {d.recentExams.length === 0 && <p className="small muted" style={{ padding: '8px 0' }}>Noch keine Probeprüfung abgelegt. Die Ergebnisse erscheinen hier mit Verlauf.</p>}
            {d.recentExams.slice(0, 3).map((e) => (
              <Link key={e.id} to={`/pruefung/${e.id}/ergebnis`} className="row between gap-12" style={{ padding: '14px 0', borderTop: '1px solid var(--line-soft)', textDecoration: 'none', color: 'var(--ink)' }}>
                <span className="stack gap-4">
                  <span className="small" style={{ fontWeight: 500 }}><span className="mono">{e.correct}/{e.total}</span> · {pct(e.ratio)} %</span>
                  <span className="tiny muted">{shortDate(e.submittedAt)} · {e.passed ? 'alle Sachgebiete ≥ 50 %' : e.failedChapters.length ? `${e.failedChapters.join(', ')} unter 50 %` : 'gesamt unter 75 %'}</span>
                </span>
                <span className={'status-dot ' + (e.passed ? 'pass' : 'fail')}>{e.passed ? 'Bestanden' : 'Nicht bestanden'}</span>
              </Link>
            ))}
          </section>

          <section className="card-flat pad stack gap-12 small ink-2" style={{ background: 'transparent' }} aria-labelledby="rules-title">
            <h2 id="rules-title" className="serif" style={{ fontSize: 21, color: 'var(--ink)' }}>So wird bewertet</h2>
            {[
              <>Eine Frage zählt nur, wenn <strong>alle vier</strong> Antworten richtig angekreuzt bzw. freigelassen sind.</>,
              <>Mindestens <strong>{pct(profile.passOverall)} %</strong> aller Fragen richtig.</>,
              <>In <strong>jedem Sachgebiet</strong> mindestens {pct(profile.passPerChapter)} % richtig.</>,
            ].map((t, i) => (
              <div key={i} className="row gap-12" style={{ alignItems: 'flex-start' }}>
                <span className="serif" style={{ fontSize: 20, lineHeight: 1.1, color: 'var(--accent)' }}>{i + 1}</span>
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
          <span className="mono" style={{ width: 18, color: 'var(--accent)', fontWeight: 500 }}>{c.id}</span>
          <span style={{ fontWeight: 500 }}>{c.name}</span>
        </span>
      </td>
      <td className="ink-2">{c.families} <span className="muted tiny">· {c.seen} geübt</span></td>
      <td className="mono" style={{ textAlign: 'right' }}>{quota || '–'}</td>
      <td style={{ paddingLeft: 28 }}>
        {c.seen === 0 ? (
          <span className="small muted">noch nicht begonnen</span>
        ) : (
          <span className="row gap-12">
            <span className="bar" style={{ flex: 1 }} aria-hidden="true"><span style={{ width: `${c.mastery}%` }} /></span>
            <span className="mono small" style={{ width: 44, textAlign: 'right' }}>{c.mastery} %</span>
            <span style={{ width: 54 }}>{risk && <span className="tag-risk" title="In der letzten Probeprüfung unter 50 %">Risiko</span>}</span>
          </span>
        )}
      </td>
      <td style={{ textAlign: 'right' }}>
        <Link to={`/ueben?kapitel=${c.id}`} className="small" style={{ fontWeight: 600, textDecoration: 'none' }}>Üben →</Link>
      </td>
    </tr>
  );
}
