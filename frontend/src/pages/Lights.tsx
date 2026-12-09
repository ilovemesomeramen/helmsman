import { useState } from 'react';
import { Link, Navigate, useParams, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { api } from '../api';
import { PageHeader } from '../components/PageHeader';
import { ProgressBar } from '../components/Progress';
import { Learn } from '../lights/Learn';
import { Quiz } from '../lights/Quiz';
import { buildRound } from '../lights/quiz';
import { UNIT_META, UNIT_ORDER, unitCounts, type LightsData, type UnitId } from '../lights/types';

function useLights() {
  return useQuery({ queryKey: ['lights'], queryFn: api.lights, staleTime: 30_000 });
}

function Loading({ q }: { q: ReturnType<typeof useLights> }) {
  if (q.isError) return <p role="alert" className="banner warn">Lichter nicht verfügbar. Server neu starten: uv run run.py</p>;
  return <p className="muted">Lade …</p>;
}

export function LightsOverview() {
  const q = useLights();
  if (!q.data) return <Loading q={q} />;
  const all = unitCounts(q.data, UNIT_ORDER);
  return (
    <>
      <PageHeader title="Lichter & Signale"
        actions={<Link to="/lichter/ueben" className="btn btn-primary">Alles üben{all.due ? ` · ${all.due} fällig` : ''}</Link>} />
      <div className="grid-auto">
        {UNIT_ORDER.map((u) => {
          const c = unitCounts(q.data, [u]);
          return (
            <article key={u} className="card pad stack gap-12">
              <div className="stack gap-4">
                <h2 className="serif" style={{ fontSize: 23 }}>{UNIT_META[u].title}</h2>
                <span className="small muted">{UNIT_META[u].short}</span>
              </div>
              <ProgressBar c={c} />
              <span className="small ink-2">{c.seen} von {c.families} geübt{c.due ? ` · ${c.due} fällig` : ''}</span>
              <div className="row gap-8">
                <Link to={`/lichter/${u}`} className="btn btn-secondary btn-sm">Lernen</Link>
                <Link to={`/lichter/${u}?tab=ueben`} className="btn btn-ghost">Üben</Link>
              </div>
            </article>
          );
        })}
      </div>
    </>
  );
}

export function LightsUnit() {
  const { unit = '' } = useParams();
  const [params, setParams] = useSearchParams();
  const q = useLights();
  const all = unit === 'ueben';
  if (!all && !(UNIT_ORDER as string[]).includes(unit)) return <Navigate to="/lichter" replace />;
  if (!q.data) return <Loading q={q} />;
  const u = unit as UnitId;
  const tab = all || params.get('tab') === 'ueben' ? 'ueben' : 'lernen';
  return (
    <>
      <PageHeader kicker={<Link to="/lichter" style={{ color: 'inherit' }}>Lichter & Signale</Link>}
        title={all ? 'Alles üben' : UNIT_META[u].title} size={44}
        actions={!all && (
          <div className="segmented" role="group" aria-label="Ansicht">
            <button type="button" aria-pressed={tab === 'lernen'} onClick={() => setParams({})}>Lernen</button>
            <button type="button" aria-pressed={tab === 'ueben'} onClick={() => setParams({ tab: 'ueben' })}>Üben</button>
          </div>
        )} />
      {tab === 'lernen' ? <Learn key={unit} units={q.data.units} unit={u} /> : <Practice key={unit} data={q.data} units={all ? UNIT_ORDER : [u]} />}
    </>
  );
}

function Practice({ data, units }: { data: LightsData; units: UnitId[] }) {
  const [round, setRound] = useState(() => buildRound(data.units, units, data.progress));
  const [key, setKey] = useState(0);
  return (
    <div style={{ maxWidth: 860, width: '100%' }}>
      <Quiz key={key} units={data.units} items={round}
        onNewRound={() => { setRound(buildRound(data.units, units, data.progress)); setKey((k) => k + 1); }} />
    </div>
  );
}
