import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api, CHAPTER_ORDER } from '../api';
import { pct } from '../format';

export function ExamIntro() {
  const meta = useQuery({ queryKey: ['meta'], queryFn: api.meta, staleTime: Infinity });
  const dash = useQuery({ queryKey: ['dashboard'], queryFn: api.dashboard });
  const [profileId, setProfileId] = useState('fb2_motor_segel');
  const nav = useNavigate();
  const qc = useQueryClient();
  const start = useMutation({
    mutationFn: () => api.createExam(profileId),
    onSuccess: (exam) => {
      qc.invalidateQueries({ queryKey: ['dashboard'] });
      qc.setQueryData(['exam', exam.id], exam);
      nav(`/pruefung/${exam.id}`);
    },
  });

  if (!meta.data) return <p className="muted">Lade …</p>;
  const profile = meta.data.profiles.find((p) => p.id === profileId) ?? meta.data.profiles[0];
  const needed = Math.ceil(profile.total * profile.passOverall);
  const active = dash.data?.activeExam;
  const rules = [
    ['Mehrfachauswahl.', `Mindestens eine Antwort ist richtig, mehrere oder alle können richtig sein. Eine Frage zählt nur, wenn alle vier Antworten stimmen.`],
    ['Markieren.', 'Unsichere Fragen markieren und später über die Fragenübersicht wiederfinden.'],
    ['Freie Reihenfolge.', 'Du kannst jederzeit zu jeder Frage springen und Antworten ändern.'],
    ['Automatisch gespeichert.', 'Jede Antwort wird sofort gespeichert – auch ein Neuladen der Seite ist kein Problem. Vor der Abgabe siehst du offene und markierte Fragen noch einmal.'],
    ['Bewertung.', `Bestanden mit mindestens ${pct(profile.passOverall)} % gesamt und mindestens ${pct(profile.passPerChapter)} % in jedem Sachgebiet.`],
    ['Tastatur.', 'a–d kreuzt an, ← → blättert, f markiert.'],
  ];

  return (
    <div className="stack gap-28" style={{ maxWidth: 920 }}>
      <div className="stack gap-12">
        <span className="kicker">Probeprüfung · Prüfungsteil Fragenkatalog</span>
        <h1 className="page-title">Bereit für {profile.total} Fragen?</h1>
        <p className="ink-2" style={{ fontSize: 17, maxWidth: 640 }}>
          Die Probeprüfung ist wie die echte aufgebaut: gleiche Sachgebiete, gleiche Anzahl Fragen, gleiche Bewertung. Die Zeit läuft erst, wenn du startest.
        </p>
      </div>

      {active && (
        <div className="banner info" role="status">
          <span>Du hast eine laufende Probeprüfung. Eine neue zu starten beendet die alte ohne Wertung.</span>
          <Link to={`/pruefung/${active.id}`} className="btn btn-primary">Laufende fortsetzen</Link>
        </div>
      )}

      <fieldset className="stack gap-8" style={{ border: 'none', padding: 0, margin: 0 }}>
        <legend className="kicker" style={{ marginBottom: 8 }}>Prüfungsumfang</legend>
        <div className="segmented" style={{ maxWidth: 640 }}>
          {meta.data.profiles.map((p) => (
            <button key={p.id} type="button" aria-pressed={p.id === profileId} onClick={() => setProfileId(p.id)}>
              {p.id === 'fb2_motor_segel' ? 'Motor + Segel' : p.id === 'fb2_motor' ? 'Nur Motor' : 'Nur Modul Segeln'}
            </button>
          ))}
        </div>
        <span className="small muted">{profile.description}</span>
      </fieldset>

      <div className="grid-auto" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 16 }}>
        {[
          [String(profile.total), `Fragen aus ${Object.keys(profile.quotas).length} Sachgebieten`],
          [`${profile.durationMinutes} min`, 'Richtwert der echten Prüfung'],
          [String(needed), `richtige Antworten zum Bestehen (${pct(profile.passOverall)} %)`],
        ].map(([big, label]) => (
          <div key={label} className="card-flat pad-sm stack gap-4">
            <span className="serif" style={{ fontSize: 34, lineHeight: 1 }}>{big}</span>
            <span className="small muted">{label}</span>
          </div>
        ))}
      </div>

      <section className="card pad stack gap-12" aria-labelledby="howto">
        <h2 id="howto" className="serif" style={{ fontSize: 24 }}>So funktioniert es</h2>
        {rules.map(([title, text], i) => (
          <div key={title} style={{ display: 'grid', gridTemplateColumns: '28px minmax(0,1fr)', gap: 12, fontSize: 15 }} className="ink-2">
            <span className="serif" style={{ fontSize: 20, color: 'var(--accent)' }}>{i + 1}</span>
            <span><strong style={{ color: 'var(--ink)' }}>{title}</strong> {text}</span>
          </div>
        ))}
        <div className="small muted" style={{ borderTop: '1px solid var(--line-soft)', paddingTop: 12 }}>
          Aufteilung: {CHAPTER_ORDER.filter((c) => profile.quotas[c]).map((c) => `${c} ${profile.quotas[c]}`).join(' · ')} (JachtVO Anlage 10)
        </div>
      </section>

      <div className="row wrap gap-16">
        <button type="button" className="btn btn-primary btn-lg" onClick={() => start.mutate()} disabled={start.isPending}>
          {start.isPending ? 'Wird erstellt …' : 'Prüfung starten'}
        </button>
        <Link to="/" style={{ fontWeight: 600 }}>Zurück zur Übersicht</Link>
        {start.isError && <span role="alert" className="small" style={{ color: 'var(--bad-text)' }}>Start fehlgeschlagen: {(start.error as Error).message}</span>}
      </div>
    </div>
  );
}
