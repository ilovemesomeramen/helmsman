import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { api, type Dashboard } from '../api';
import { countdownText } from '../countdownText';
import { ProgressBar } from './Progress';

/** Days to the exam, catalogue coverage and today's target of new question groups. */
export function ExamCountdown({ d }: { d: Dashboard }) {
  const qc = useQueryClient();
  const cd = d.countdown ?? null;
  const [editing, setEditing] = useState(false);
  const save = useMutation({
    mutationFn: (date: string | null) => api.setExamDate(date),
    onSuccess: () => { setEditing(false); qc.invalidateQueries({ queryKey: ['dashboard'] }); },
  });

  if (!cd || editing) {
    return (
      <section className="card pad row wrap between gap-16" aria-labelledby="cd-title" style={{ alignItems: 'center' }}>
        <div className="stack gap-4">
          <h2 id="cd-title" className="serif" style={{ fontSize: 23 }}>Prüfungstermin</h2>
          <span className="small muted">Mit Termin zeigt die Übersicht, wie viele neue Fragen du pro Tag schaffen musst.</span>
        </div>
        <form className="row gap-8" onSubmit={(e) => {
          e.preventDefault();
          const v = new FormData(e.currentTarget).get('examDate');
          save.mutate(typeof v === 'string' && v ? v : null);
        }}>
          <label className="sr-only" htmlFor="exam-date">Prüfungsdatum</label>
          <input id="exam-date" name="examDate" type="date" defaultValue={cd?.examDate ?? ''} min={d.today} className="input" required />
          <button type="submit" className="btn btn-primary" disabled={save.isPending}>Speichern</button>
          {cd && <button type="button" className="btn btn-secondary" onClick={() => setEditing(false)}>Abbrechen</button>}
        </form>
        {save.isError && <p role="alert" className="small">Der Termin konnte nicht gespeichert werden.</p>}
      </section>
    );
  }

  const t = countdownText(cd);
  return (
    <section className="card pad stack gap-12" aria-labelledby="cd-title">
      <div className="row wrap between gap-12" style={{ alignItems: 'baseline' }}>
        <h2 id="cd-title" className="serif" style={{ fontSize: 23 }}>{t.headline}</h2>
        <button type="button" className="btn btn-secondary btn-sm" onClick={() => setEditing(true)}>Termin ändern</button>
      </div>
      <ProgressBar c={d.totals} height={10} />
      <span className="small muted">
        {d.totals.seen.toLocaleString('de-AT')} von {d.totals.families.toLocaleString('de-AT')} Fragengruppen gesehen
      </span>
      {t.target && (
        <div className="stack gap-8">
          <span className="small" style={{ fontWeight: 500 }}>{t.target}{t.done ? ' ✓' : ''}</span>
          <div className="bar thick" role="progressbar" aria-label="Tagesziel neue Fragengruppen"
            aria-valuemin={0} aria-valuemax={cd.dailyTarget ?? 0} aria-valuenow={Math.min(cd.newToday, cd.dailyTarget ?? 0)}>
            <span style={{ width: `${Math.round(t.share * 100)}%`, background: t.done ? 'var(--st-sure, var(--accent))' : 'var(--accent)' }} />
          </div>
        </div>
      )}
    </section>
  );
}
