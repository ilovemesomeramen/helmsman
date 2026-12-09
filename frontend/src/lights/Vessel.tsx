import { norm, visible } from './geometry';
import type { Vessel, VesselLight } from './types';

export { norm, signature, sideName, visible } from './geometry';

export const VESSEL_CSS: Record<VesselLight['color'], string> = { white: '#FFF6DA', red: '#FF4A3D', green: '#3DF08A', yellow: '#FFC93D' };

const W = 360, H = 210, BASE = 182, L = 120, Z = 150, K = 0.35;

/** Minimum screen spread for port/starboard lights in px per unit of y: without it, lights on both sides
 *  coincide when seen exactly abeam and the one drawn last hides the other. */
const MIN_SPREAD = 10;

function project(x: number, y: number, z: number, aspect: number) {
  const a = (norm(aspect) * Math.PI) / 180;
  const c = Math.cos(a);
  return { sx: W / 2 + L * x * Math.sin(a) - (L * K * c + MIN_SPREAD * (c >= 0 ? 1 : -1)) * y, sy: BASE - z * Z };
}

/** The vessel at night from the observer's position: only its lights (optionally a faint outline). */
export function NightView({ vessel, aspect, outline = false, height = 210 }: { vessel: Vessel; aspect: number; outline?: boolean; height?: number }) {
  const shown = vessel.lights.filter((l) => visible(l, aspect));
  const hull = [[1, 0], [0.3, 0.3], [-1, 0.3], [-1, -0.3], [0.3, -0.3]].map(([x, y]) => project(x, y, 0.1, aspect).sx);
  const x0 = Math.min(...hull), x1 = Math.max(...hull);
  const mast = project(0.1, 0, 0, aspect).sx;
  return (
    <svg className="night-view" viewBox={`0 0 ${W} ${H}`} height={height} role="img"
      aria-label={`Lichter: ${shown.map((l) => colorDe(l.color)).join(', ') || 'keine'}`}>
      <rect width={W} height={H} className="night-sky" />
      <line x1="0" x2={W} y1={BASE + 6} y2={BASE + 6} className="night-horizon" />
      {outline && (
        <g className="night-outline">
          <path d={`M${x0} ${BASE - 0.12 * Z} L${x1} ${BASE - 0.12 * Z} L${x1 - 6} ${BASE + 4} L${x0 + 6} ${BASE + 4} Z`} />
          <line x1={mast} x2={mast} y1={BASE - 0.12 * Z} y2={BASE - 1.0 * Z} />
        </g>
      )}
      {shown.map((l, i) => {
        const p = project(l.x, l.y ?? 0, l.z, aspect);
        const c = VESSEL_CSS[l.color];
        return (
          <g key={i} className={l.flash ? 'night-flash' : undefined}>
            <circle cx={p.sx} cy={p.sy} r="11" fill={c} opacity="0.16" />
            <circle cx={p.sx} cy={p.sy} r="5.5" fill={c} opacity="0.45" />
            <circle cx={p.sx} cy={p.sy} r="3.2" fill={c} />
          </g>
        );
      })}
    </svg>
  );
}

function colorDe(c: VesselLight['color']) {
  return { white: 'weiß', red: 'rot', green: 'grün', yellow: 'gelb' }[c];
}

const C = 95, R = 80;
function polar(deg: number, r: number) {
  const a = ((deg - 90) * Math.PI) / 180;
  return [C + r * Math.cos(a), C + r * Math.sin(a)];
}
function wedge(from: number, to: number, r: number) {
  const [x0, y0] = polar(from, r), [x1, y1] = polar(to, r);
  return `M${C} ${C} L${x0} ${y0} A${r} ${r} 0 ${to - from > 180 ? 1 : 0} 1 ${x1} ${y1} Z`;
}

/** Top view: light sectors around the vessel and the observer's position. Click to move the observer. */
export function TopView({ vessel, aspect, onAspect }: { vessel: Vessel; aspect: number; onAspect?: (a: number) => void }) {
  const has = (k: VesselLight['kind']) => vessel.lights.some((l) => l.kind === k);
  const [ox, oy] = polar(aspect, R);
  const click = (e: React.MouseEvent<SVGSVGElement>) => {
    if (!onAspect) return;
    const r = e.currentTarget.getBoundingClientRect();
    const x = ((e.clientX - r.left) / r.width) * 190 - C, y = ((e.clientY - r.top) / r.height) * 190 - C;
    onAspect(Math.round(((Math.atan2(y, x) * 180) / Math.PI + 90 + 360) % 360));
  };
  return (
    <svg className="top-view" viewBox="0 0 190 190" width="190" height="190" onClick={click} role="img"
      aria-label={`Draufsicht. Beobachter ${Math.round(((aspect % 360) + 360) % 360)} Grad vom Bug.`} style={{ cursor: onAspect ? 'pointer' : undefined }}>
      <circle cx={C} cy={C} r={R} className="top-ring" />
      {has('masthead') && <path d={wedge(-112.5, 112.5, 66)} fill="var(--top-white)" />}
      {has('side') && <path d={wedge(0, 112.5, 52)} fill={VESSEL_CSS.green} opacity="0.35" />}
      {has('side') && <path d={wedge(-112.5, 0, 52)} fill={VESSEL_CSS.red} opacity="0.35" />}
      {has('stern') && <path d={wedge(112.5, 247.5, 44)} fill="var(--top-white)" />}
      {has('towing') && <path d={wedge(112.5, 247.5, 34)} fill={VESSEL_CSS.yellow} opacity="0.4" />}
      {has('allround') && <circle cx={C} cy={C} r="24" className="top-allround" />}
      <path d={`M${C} ${C - 22} Q ${C + 9} ${C - 6} ${C + 7} ${C + 18} L ${C - 7} ${C + 18} Q ${C - 9} ${C - 6} ${C} ${C - 22} Z`} className="top-hull" />
      <line x1={C} y1={C} x2={ox} y2={oy} className="top-sight" />
      <circle cx={ox} cy={oy} r="7" className="top-observer" />
      <text x={C} y="9" textAnchor="middle" className="top-label">voraus</text>
    </svg>
  );
}
