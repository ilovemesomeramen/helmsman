import { useId } from 'react';
import { describeColors } from './text';
import type { Mark, Topmark } from './types';

export { describeColors } from './text';

export const MARK_CSS: Record<string, string> = {
  red: '#C8352B', green: '#2E8B57', yellow: '#F0BE2C', black: '#1D1F23', white: '#F4F4F1', blue: '#2A63C9',
};

// Body outlines in a 100 × 160 box; water line at y = 140.
const BODY: Record<Mark['shape'], { path: string; top: number; y0: number; y1: number; x0: number; x1: number }> = {
  pillar: { path: 'M30 140 L70 140 L62 96 L58 62 L42 62 L38 96 Z', top: 62, y0: 62, y1: 140, x0: 30, x1: 70 },
  spar: { path: 'M45 140 L55 140 L53 40 L47 40 Z', top: 40, y0: 40, y1: 140, x0: 45, x1: 55 },
  can: { path: 'M30 140 L70 140 L70 92 L30 92 Z', top: 92, y0: 92, y1: 140, x0: 30, x1: 70 },
  cone: { path: 'M28 140 L72 140 L50 84 Z', top: 84, y0: 84, y1: 140, x0: 28, x1: 72 },
  sphere: { path: 'M24 128 A26 26 0 1 1 76 128 L76 140 L24 140 Z', top: 90, y0: 88, y1: 140, x0: 24, x1: 76 },
};

/** IALA mark as seen by day: shape, colour bands or stripes, topmark. */
export function Buoy({ mark, size = 110 }: { mark: Mark; size?: number }) {
  const clip = useId();
  const b = BODY[mark.shape];
  const v = mark.colors.values;
  const fills: React.ReactNode[] = [];
  if (mark.colors.type === 'stripes') {
    const n = 6, w = (b.x1 - b.x0) / n;
    for (let i = 0; i < n; i++) fills.push(<rect key={i} x={b.x0 + i * w} y={b.y0} width={w + 0.3} height={b.y1 - b.y0} fill={MARK_CSS[v[i % v.length]]} />);
  } else {
    const h = (b.y1 - b.y0) / v.length;
    v.forEach((col, i) => fills.push(<rect key={i} x={b.x0} y={b.y0 + i * h} width={b.x1 - b.x0} height={h + 0.3} fill={MARK_CSS[col]} />));
  }
  const pole = mark.shape === 'spar' ? b.top : b.top - 14;
  return (
    <svg viewBox="0 0 100 160" width={size} height={size * 1.6} role="img" aria-label={`${mark.name}: ${describeColors(mark)}`}>
      <defs><clipPath id={clip}><path d={b.path} /></clipPath></defs>
      <rect width="100" height="160" rx="10" className="day-bg" />
      {mark.shape !== 'spar' && <line x1="50" x2="50" y1={b.top} y2={pole} className="buoy-line" />}
      <TopmarkShape kind={mark.topmark} color={MARK_CSS[mark.topmarkColor]} bottom={pole} />
      <g clipPath={`url(#${clip})`}>{fills}</g>
      <path d={b.path} fill="none" className="buoy-line" />
      <path d="M8 141 Q 20 137 32 141 T 56 141 T 80 141 T 96 141" className="buoy-water" fill="none" />
    </svg>
  );
}

function TopmarkShape({ kind, color, bottom }: { kind: Topmark; color: string; bottom: number }) {
  const y = bottom; // topmark sits above this y
  const cone = (base: number, up: boolean, key: string) => (
    <path key={key} d={up ? `M40 ${base} L60 ${base} L50 ${base - 15} Z` : `M40 ${base - 15} L60 ${base - 15} L50 ${base} Z`} fill={color} className="buoy-line" />
  );
  switch (kind) {
    case 'cylinder': return <rect x="42" y={y - 18} width="16" height="18" fill={color} className="buoy-line" />;
    case 'cone-up': return cone(y, true, 'c');
    case 'cones-up': return <>{cone(y, true, 'a')}{cone(y - 18, true, 'b')}</>;
    case 'cones-down': return <>{cone(y, false, 'a')}{cone(y - 18, false, 'b')}</>;
    case 'cones-base': return <>{cone(y, false, 'a')}{cone(y - 16, true, 'b')}</>;
    case 'cones-point': return <>{cone(y, true, 'a')}{cone(y - 17, false, 'b')}</>;
    case 'balls-2': return <><circle cx="50" cy={y - 7} r="7" fill={color} className="buoy-line" /><circle cx="50" cy={y - 23} r="7" fill={color} className="buoy-line" /></>;
    case 'ball': return <circle cx="50" cy={y - 8} r="8" fill={color} className="buoy-line" />;
    case 'x': return <g stroke={color} strokeWidth="4.5" strokeLinecap="round"><line x1="42" y1={y - 18} x2="58" y2={y - 2} /><line x1="58" y1={y - 18} x2="42" y2={y - 2} /></g>;
    case 'cross': return <g stroke={color} strokeWidth="4.5" strokeLinecap="round"><line x1="50" y1={y - 20} x2="50" y2={y} /><line x1="41" y1={y - 11} x2="59" y2={y - 11} /></g>;
  }
}
