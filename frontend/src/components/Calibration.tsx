import { useState } from 'react';
import type { Stats } from '../api';
import { pct } from '../format';

type Cal = Stats['calibration'];
const CONF_LABEL = { sure: 'Sicher', unsure: 'Unsicher', guess: 'Geraten' } as const;
const MIN_DAY = 10; // fewer rated answers on a day are too noisy to plot

/** Self-assessment vs. outcome: headline, 2×2 grid, hit rate per rating and daily trend. */
export function Calibration({ cal, confidence }: { cal: Cal; confidence: Stats['confidence'] }) {
  if (!cal || cal.answers === 0 || cal.match === null) {
    return <p className="small muted">Noch keine Einschätzungen. Beim Üben: s / u / g.</p>;
  }
  const over = cal.overconfidence;
  const overBad = over !== null && over > 0.05;
  const rated = confidence.filter((c) => c.answers > 0);
  const gammaText = cal.gamma === null ? '' : `Zusammenhang zwischen Einschätzung und Ergebnis (Goodman-Kruskal-Gamma): ${cal.gamma.toFixed(2).replace('.', ',')} auf einer Skala von −1 bis +1; 0 hieße, die Einschätzung sagt nichts über das Ergebnis.`;

  return (
    <div className="calib">
      <div className="stack gap-16">
        <div className="calib-figures">
          <div className="stack gap-4" title={gammaText}>
            <span className="label">Einschätzung trifft zu</span>
            <span className="value">{pct(cal.match)}<span className="unit">%</span></span>
            <span className="sub">{cal.answers} Antworten</span>
          </div>
          <div className="stack gap-4">
            <span className="label">Überschätzt</span>
            <span className="value" style={{ color: overBad ? 'var(--bad-text)' : undefined }}>{over === null ? '–' : pct(over)}<span className="unit">%</span></span>
            <span className="sub">„sicher“, aber falsch · Ziel unter 5 %</span>
          </div>
          <div className="stack gap-4">
            <span className="label">Unterschätzt</span>
            <span className="value">{cal.underconfidence === null ? '–' : pct(cal.underconfidence)}<span className="unit">%</span></span>
            <span className="sub">nicht sicher, aber richtig</span>
          </div>
        </div>

        <table className="calib-grid" aria-label="Einschätzung und Ergebnis">
          <colgroup><col style={{ width: 96 }} /><col /><col /></colgroup>
          <thead>
            <tr><th className="corner" aria-hidden="true" /><th scope="col">richtig</th><th scope="col">falsch</th></tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">sicher</th>
              <td className="hit"><strong>{cal.sureRight}</strong><span>passt</span></td>
              <td className="over"><strong>{cal.sureWrong}</strong><span>überschätzt</span></td>
            </tr>
            <tr>
              <th scope="row">nicht sicher</th>
              <td className="under"><strong>{cal.notSureRight}</strong><span>unterschätzt</span></td>
              <td className="hit"><strong>{cal.notSureWrong}</strong><span>passt</span></td>
            </tr>
          </tbody>
        </table>
      </div>

      <div className="stack gap-16">
        <div className="stack">
          <span className="label">Trefferquote je Einschätzung</span>
          {rated.map((c) => (
            <div key={c.key} className="meter-row" style={{ gridTemplateColumns: '72px minmax(0, 1fr) 96px' }}>
              <span style={{ fontWeight: 500 }}>{CONF_LABEL[c.key]}</span>
              <span className="meter" role="img" aria-label={`${pct(c.correct / c.answers)} Prozent richtig`}><span style={{ width: `${pct(c.correct / c.answers)}%` }} /></span>
              <span className="small" style={{ textAlign: 'right' }}><span className="mono">{pct(c.correct / c.answers)} %</span> <span className="muted tiny">({c.correct}/{c.answers})</span></span>
            </div>
          ))}
        </div>
        <div className="stack gap-8">
          <div className="row wrap between gap-8">
            <span className="label">Verlauf pro Tag (14 Tage)</span>
            <span className="plegend">
              <span><span className="sw" style={{ background: 'var(--accent)' }} aria-hidden="true" />trifft zu</span>
              <span><span className="sw pbar-wrong" aria-hidden="true" />überschätzt</span>
            </span>
          </div>
          <TrendChart daily={cal.daily} />
        </div>
        <p className="small muted">{advice(cal)}</p>
      </div>
    </div>
  );
}

function advice(cal: NonNullable<Cal>): string {
  if (cal.answers < 20) return 'Noch zu wenige Antworten für eine Aussage.';
  const over = cal.overconfidence ?? 0;
  if (over > 0.1) return `Jede ${Math.max(2, Math.round(1 / over))}. „sicher“-Antwort ist falsch. Lies auch bei leichten Fragen alle vier Antworten.`;
  if ((cal.underconfidence ?? 0) > 0.5) return 'Mehr als die Hälfte deiner unsicheren Antworten ist richtig.';
  return 'Wenn du sicher bist, stimmt es fast immer.';
}

function TrendChart({ daily }: { daily: NonNullable<Cal>['daily'] }) {
  const [hover, setHover] = useState<number | null>(null);
  const W = 420, H = 150, left = 34, right = 10, top = 10, bottom = 24;
  const plotW = W - left - right, plotH = H - top - bottom;
  const x = (i: number) => left + (daily.length === 1 ? plotW / 2 : (i * plotW) / (daily.length - 1));
  const y = (v: number) => top + plotH - v * plotH;
  const ok = (w: (typeof daily)[number]) => w.answers >= MIN_DAY;
  const shown = daily.map((w, i) => ({ ...w, i })).filter(ok);
  const path = (key: 'match' | 'overconfidence') =>
    shown.filter((w) => w[key] !== null).map((w, j) => `${j ? 'L' : 'M'}${x(w.i).toFixed(1)},${y(w[key] as number).toFixed(1)}`).join(' ');
  const label = (iso: string) => new Date(iso + 'T12:00:00').toLocaleDateString('de-AT', { day: 'numeric', month: 'numeric' });
  const h = hover !== null ? daily[hover] : null;

  if (shown.length === 0) return <p className="small muted">Verlauf ab {MIN_DAY} bewerteten Antworten pro Tag.</p>;
  return (
    <div className="activity">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" onMouseLeave={() => setHover(null)}
        aria-label={`Verlauf pro Tag: ${shown.map((w) => `${label(w.date)} trifft zu ${pct(w.match ?? 0)} Prozent, überschätzt ${w.overconfidence === null ? 'keine Angabe' : pct(w.overconfidence) + ' Prozent'}`).join('; ')}`}>
        {[0, 0.5, 1].map((t) => (
          <g key={t}>
            <line className={t === 0 ? 'base' : 'grid'} x1={left} x2={W - right} y1={y(t)} y2={y(t)} />
            <text className="axis" x={left - 8} y={y(t) + 4} textAnchor="end">{t * 100} %</text>
          </g>
        ))}
        {daily.map((w, i) => (i % 2 === (daily.length - 1) % 2 ? <text key={w.date} className="axis" x={x(i)} y={H - 6} textAnchor="middle">{label(w.date)}</text> : null))}
        <path d={path('match')} fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinejoin="round" />
        <path d={path('overconfidence')} fill="none" stroke="var(--st-wrong)" strokeWidth="2" strokeLinejoin="round" />
        {shown.map((w) => (
          <g key={w.date}>
            {w.match !== null && <circle cx={x(w.i)} cy={y(w.match)} r={hover === w.i ? 5 : 4} fill="var(--accent)" stroke="var(--surface)" strokeWidth="2" />}
            {w.overconfidence !== null && <circle cx={x(w.i)} cy={y(w.overconfidence)} r={hover === w.i ? 5 : 4} fill="var(--st-wrong)" stroke="var(--surface)" strokeWidth="2" />}
          </g>
        ))}
        {daily.map((w, i) => (
          <rect key={w.date} className="hit" x={x(i) - plotW / daily.length / 2} y={top} width={plotW / daily.length} height={plotH} onMouseEnter={() => setHover(i)} />
        ))}
      </svg>
      {h && hover !== null && (
        <div className="tooltip" style={{
          left: `${(x(hover) / W) * 100}%`, top: `${(top / H) * 100}%`,
          transform: `translate(${hover > daily.length - 3 ? '-100%' : hover < 2 ? '0%' : '-50%'}, calc(-100% - 6px))`,
        }}>
          <strong>{label(h.date)}</strong><br />
          {ok(h)
            ? <>trifft zu {pct(h.match ?? 0)} % · überschätzt {h.overconfidence === null ? '–' : `${pct(h.overconfidence)} %`} · {h.answers} Antworten</>
            : h.answers ? `nur ${h.answers} Antworten` : 'keine Antworten'}
        </div>
      )}
    </div>
  );
}
