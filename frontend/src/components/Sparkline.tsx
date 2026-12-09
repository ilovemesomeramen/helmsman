/** Exam scores over time with the pass threshold as a dashed reference line. */
export function Sparkline({ values, labels, threshold }: { values: number[]; labels: [string, string]; threshold: number }) {
  const W = 300, H = 96, top = 8, bottom = 78, left = 12, right = 288;
  const lo = Math.min(0.5, ...values) - 0.02;
  const hi = 1;
  const y = (v: number) => bottom - ((v - lo) / (hi - lo)) * (bottom - top);
  const x = (i: number) => (values.length === 1 ? (left + right) / 2 : left + (i * (right - left)) / (values.length - 1));
  const pts = values.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(' ');
  const label = `Ergebnisse der letzten ${values.length} Probeprüfungen: ${values.map((v) => Math.round(v * 100)).join(', ')} Prozent. Bestehensgrenze ${Math.round(threshold * 100)} Prozent.`;
  return (
    <figure className="stack gap-8" style={{ margin: 0 }}>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} role="img" aria-label={label}>
        <line x1="0" y1={y(threshold)} x2={W} y2={y(threshold)} stroke="var(--bad)" strokeWidth="1" strokeDasharray="3 4" />
        <text x={W - 2} y={y(threshold) - 5} textAnchor="end" fontSize="11" fill="var(--bad-text)">{Math.round(threshold * 100)} %</text>
        <polyline points={pts} fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
        {values.map((v, i) => (
          <circle key={i} cx={x(i)} cy={y(v)} r="3.5" fill={v >= threshold ? 'var(--accent)' : 'var(--surface)'} stroke="var(--accent)" strokeWidth="1.5" />
        ))}
        <text x={x(0)} y={H - 4} textAnchor="middle" fontSize="10" fill="var(--muted)">{labels[0]}</text>
        <text x={x(values.length - 1)} y={H - 4} textAnchor="middle" fontSize="10" fill="var(--muted)">{labels[1]}</text>
      </svg>
      <figcaption className="tiny muted">Gesamtquote · gefüllte Punkte über der Bestehensgrenze</figcaption>
    </figure>
  );
}
