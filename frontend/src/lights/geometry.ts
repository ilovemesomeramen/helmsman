import type { Vessel, VesselLight } from './types';

/** Pure light geometry (no JSX) so it can be tested with plain Node. */

/** Observer bearing relative to the bow in degrees: 0 = right ahead, 90 = starboard beam, 180 = astern, 270 = port beam. */
export function norm(a: number): number {
  const x = ((a % 360) + 360) % 360;
  return x > 180 ? x - 360 : x;
}

/** The same bearing on the compass scale 0..359 (for sliders and labels). */
export function compass(a: number): number {
  return ((a % 360) + 360) % 360;
}

/** Sidelights reach 1–3° across the bow (KVR Anlage I 9 a i); modelled as 2°, so both show from right ahead. */
const SIDE_OVERLAP = 2;

/** Rule 21 arcs: is this light visible for an observer at relative bearing `aspect`? */
export function visible(l: VesselLight, aspect: number): boolean {
  const t = norm(aspect);
  switch (l.kind) {
    case 'allround': return true;
    case 'masthead': return Math.abs(t) <= 112.5;
    case 'side': return l.color === 'green' ? t >= -SIDE_OVERLAP && t <= 112.5 : t <= SIDE_OVERLAP && t >= -112.5;
    case 'stern':
    case 'towing': return Math.abs(t) >= 112.5;
  }
}

/** What an observer sees: colours of the visible lights (for telling configurations apart). */
export function signature(v: Vessel, aspect: number): string {
  return v.lights.filter((l) => visible(l, aspect)).map((l) => l.color + (l.flash ? '*' : '')).sort().join(',');
}

export function sideName(aspect: number): 'vorn' | 'steuerbord' | 'achtern' | 'backbord' {
  const t = norm(aspect);
  if (Math.abs(t) <= SIDE_OVERLAP) return 'vorn';
  if (Math.abs(t) >= 112.5) return 'achtern';
  return t > 0 ? 'steuerbord' : 'backbord';
}
