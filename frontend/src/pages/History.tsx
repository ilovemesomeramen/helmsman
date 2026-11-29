import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { api } from '../api';
import { longDate, pct } from '../format';

export function History() {
  const exams = useQuery({ queryKey: ['exams'], queryFn: api.exams });
  return (
    <>
      <header className="stack gap-8">
        <span className="kicker">Probeprüfungen</span>
        <h1 className="page-title">Ergebnisse</h1>
      </header>
      <section className="card pad stack">
        {exams.data?.length === 0 && (
          <div className="empty">
            <p className="muted">Noch keine Probeprüfung abgegeben.</p>
            <Link to="/pruefung" className="btn btn-primary">Erste Probeprüfung starten</Link>
          </div>
        )}
        {exams.data?.map((e) => (
          <Link key={e.id} to={`/pruefung/${e.id}/ergebnis`} className="row wrap between gap-12"
            style={{ padding: '16px 0', borderTop: '1px solid var(--line-soft)', textDecoration: 'none', color: 'var(--ink)' }}>
            <span className="stack gap-4">
              <span style={{ fontWeight: 500 }}><span className="mono">{e.correct}/{e.total}</span> · {pct(e.ratio)} %</span>
              <span className="small muted">{longDate(e.submittedAt)}{e.failedChapters.length ? ` · unter 50 %: ${e.failedChapters.join(', ')}` : ''}</span>
            </span>
            <span className={'status-dot ' + (e.passed ? 'pass' : 'fail')}>{e.passed ? 'Bestanden' : 'Nicht bestanden'}</span>
          </Link>
        ))}
      </section>
    </>
  );
}
