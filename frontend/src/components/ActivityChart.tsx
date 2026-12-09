import { useState } from 'react';
import type { Stats } from '../api';

/** Answers per day as stacked columns (richtig at the base, falsch on top), with hover tooltip. */
export function ActivityChart({ daily }: { daily: Stats['daily'] }) {
  const [hover, setHover] = useState<number | null>(null);
  const W = 760, H = 200, left = 34, right = 8, top = 12, bottom = 26;
  const plotW = W - left - right, plotH = H - top - bottom;
  const max = Math.max(...daily.map((d) => d.answers), 0);
  const step = niceStep(max);
  const yMax = Math.max(step * Math.ceil(max / step), step);
  const ticks = Array.from({ length: Math.round(yMax / step) + 1 }, (_, i) => i * step);
  const slot = plotW / daily.length;
  const barW = Math.max(4, Math.min(18, slot - 4));
  const y = (v: number) => top + plotH - (v / yMax) * plotH;
  const day = (iso: string) => new Date(iso + 'T12:00:00').toLocaleDateString('de-AT', { day: 'numeric', month: 'numeric' });
  const weekday = (iso: string) => new Date(iso + 'T12:00:00').toLocaleDateString('de-AT', { weekday: 'short', day: 'numeric', month: 'numeric' });
  const h = hover !== null ? daily[hover] : null;

  return (
    <div className="activity">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img"
        aria-label={`Antworten pro Tag, letzte ${daily.length} Tage. Insgesamt ${daily.reduce((a, d) => a + d.answers, 0)} Antworten.`}
        onMouseLeave={() => setHover(null)}>
        {ticks.map((t) => (
          <g key={t}>
            <line className={t === 0 ? 'base' : 'grid'} x1={left} x2={W - right} y1={y(t)} y2={y(t)} />
            <text className="axis" x={left - 8} y={y(t) + 4} textAnchor="end">{t}</text>
          </g>
        ))}
        {daily.map((d, i) => {
          const cx = left + slot * i + slot / 2;
          const wrong = d.answers - d.correct;
          const hRight = (d.correct / yMax) * plotH;
          const hWrong = (wrong / yMax) * plotH;
          const gap = d.correct > 0 && wrong > 0 ? 2 : 0;
          const label = i === daily.length - 1 ? 'heute' : (daily.length - 1 - i) % 7 === 0 ? day(d.date) : '';
          return (
            <g key={d.date} className="col" opacity={hover === null || hover === i ? 1 : 0.55}>
              {d.correct > 0 && <rect x={cx - barW / 2} y={y(0) - hRight} width={barW} height={hRight} rx={Math.min(3, hRight / 2)} fill="var(--st-right)" />}
              {wrong > 0 && <rect x={cx - barW / 2} y={y(0) - hRight - gap - hWrong} width={barW} height={hWrong} rx={Math.min(3, hWrong / 2)} fill="var(--st-wrong)" />}
              {label && <text className="axis" x={cx} y={H - 6} textAnchor="middle">{label}</text>}
              <rect className="hit" x={left + slot * i} y={top} width={slot} height={plotH} onMouseEnter={() => setHover(i)} />
            </g>
          );
        })}
      </svg>
      {h && hover !== null && (
        <div className="tooltip" style={{
          left: `${((left + slot * hover + slot / 2) / W) * 100}%`, top: `${(y(h.answers) / H) * 100}%`,
          // keep the box inside the chart near the edges
          transform: `translate(${hover > daily.length - 5 ? '-100%' : hover < 4 ? '0%' : '-50%'}, calc(-100% - 10px))`,
        }}>
          <strong>{weekday(h.date)}</strong><br />
          {h.answers === 0 ? 'keine Antworten' : <>{h.answers} Antworten · {h.correct} richtig · {h.answers - h.correct} falsch</>}
        </div>
      )}
      <table className="sr-only">
        <caption>Antworten pro Tag</caption>
        <thead><tr><th>Datum</th><th>Antworten</th><th>richtig</th></tr></thead>
        <tbody>{daily.filter((d) => d.answers).map((d) => <tr key={d.date}><td>{d.date}</td><td>{d.answers}</td><td>{d.correct}</td></tr>)}</tbody>
      </table>
    </div>
  );
}

function niceStep(max: number): number {
  if (max <= 4) return 1;
  const raw = max / 4;
  const mag = 10 ** Math.floor(Math.log10(raw));
  return [1, 2, 5, 10].map((m) => m * mag).find((s) => s >= raw) ?? 10 * mag;
}
