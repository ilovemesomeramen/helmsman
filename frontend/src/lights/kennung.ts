/** Light characteristics: parse chart notation ("Fl(2+1) R 10s", "Q(6)+LFl W 15s", "Al Bu Y 3s")
 *  into a light/dark timeline. Durations follow the definitions (Blitz < 2 s, Blink ≥ 2 s,
 *  Funkel ≈ 60/min, schnelles Funkel ≈ 120/min, ultraschnell ≈ 240/min); exact values are illustrative. */

export type LightColor = 'W' | 'R' | 'G' | 'Y' | 'Bu';
export interface Segment { c: LightColor | null; d: number }
export interface Timeline { segments: Segment[]; period: number }

type PhaseType = 'F' | 'Fl' | 'LFl' | 'Q' | 'VQ' | 'UQ' | 'IQ' | 'Oc' | 'Iso' | 'Mo';
interface Phase { type: PhaseType; groups: number[]; letter?: string }
export interface Spec { phases: Phase[]; colors: LightColor[]; period: number | null; alternating: boolean }

const PHASE_RE = /(LFl|Fl|VQ|UQ|IQ|Q|Oc|Iso|Mo|F)(?:\(([^)]*)\))?/g;
const COLOR_RE = /Bu|W|R|G|Y/g;

export function parse(notation: string): Spec {
  const s = notation.trim().replace(/(?<!\d)\.|\.(?!\d)/g, ' ').replace(/\s+/g, ' ');
  const periodMatch = s.match(/(\d+(?:\.\d+)?)s$/);
  const period = periodMatch ? Number(periodMatch[1]) : null;
  const body = periodMatch ? s.slice(0, periodMatch.index).trim() : s;
  if (body.startsWith('Al')) {
    return { phases: [], colors: (body.slice(2).match(COLOR_RE) ?? ['W']) as LightColor[], period, alternating: true };
  }
  const [charPart, colorPart = 'W'] = body.split(' ');
  const phases: Phase[] = [];
  for (const m of charPart.matchAll(PHASE_RE)) {
    const type = m[1] as PhaseType;
    if (type === 'Mo') phases.push({ type, groups: [1], letter: m[2] });
    else phases.push({ type, groups: m[2] ? m[2].split('+').map(Number) : [1] });
  }
  return { phases, colors: (colorPart.match(COLOR_RE) ?? ['W']) as LightColor[], period, alternating: false };
}

const CADENCE = { Q: [0.3, 0.7], VQ: [0.2, 0.3], UQ: [0.1, 0.15] } as const;
const MORSE: Record<string, string> = {
  A: '.-', B: '-...', C: '-.-.', D: '-..', E: '.', F: '..-.', G: '--.', H: '....', I: '..', J: '.---', K: '-.-', L: '.-..', M: '--',
  N: '-.', O: '---', P: '.--.', Q: '--.-', R: '.-.', S: '...', T: '-', U: '..-', V: '...-', W: '.--', X: '-..-', Y: '-.--', Z: '--..',
};

export function timeline(notation: string): Timeline {
  const spec = parse(notation);
  const c = spec.colors[0];
  if (spec.alternating) {
    const n = spec.colors.length;
    if (!spec.period) return { segments: spec.colors.map((col) => ({ c: col, d: 1.5 })), period: 1.5 * n };
    // An alternating light has no dark phase; only the wreck marking buoy (Bu/Y) has 0.5 s eclipses.
    const gap = spec.colors.includes('Bu') ? 0.5 : 0;
    const on = spec.period / n - gap;
    return { segments: spec.colors.flatMap((col) => (gap ? [{ c: col, d: on }, { c: null, d: gap }] : [{ c: col, d: on }])), period: spec.period };
  }
  const p0 = spec.phases[0];
  if (!p0) return { segments: [{ c, d: 1 }], period: 1 };
  if (p0.type === 'F' && spec.phases.length === 1) return { segments: [{ c, d: spec.period ?? 1 }], period: spec.period ?? 1 };
  if (p0.type === 'Iso') {
    const p = spec.period ?? 4;
    return { segments: [{ c, d: p / 2 }, { c: null, d: p / 2 }], period: p };
  }
  if (p0.type === 'Oc') {
    const p = spec.period ?? 4;
    const n = p0.groups.reduce((a, b) => a + b, 0);
    const ecl = n > 1 ? 0.75 : 1;
    const segs: Segment[] = [];
    for (let i = 0; i < n; i++) {
      segs.push({ c: null, d: ecl });
      if (i < n - 1) segs.push({ c, d: 1 });
    }
    segs.push({ c, d: Math.max(0.5, p - segs.reduce((a, x) => a + x.d, 0)) });
    return { segments: segs, period: p };
  }
  // Quick without group or period: continuous.
  if ((p0.type === 'Q' || p0.type === 'VQ' || p0.type === 'UQ') && spec.phases.length === 1 && p0.groups.length === 1 && p0.groups[0] === 1 && !spec.period) {
    const [on, off] = CADENCE[p0.type];
    return { segments: [{ c, d: on }, { c: null, d: off }], period: on + off };
  }

  const segs: Segment[] = [];
  const dark = (d: number) => { if (segs.length && segs[segs.length - 1].c === null) segs[segs.length - 1].d += d; else segs.push({ c: null, d }); };
  spec.phases.forEach((ph, pi) => {
    if (pi > 0) dark(ph.type === 'LFl' ? 0.7 : 1);
    if (ph.type === 'Mo') {
      const code = MORSE[(ph.letter ?? 'A').toUpperCase()] ?? '.-';
      [...code].forEach((sym, i) => { if (i) dark(0.5); segs.push({ c, d: sym === '-' ? 1.5 : 0.5 }); });
      return;
    }
    if (ph.type === 'IQ') {
      const n = Math.max(3, Math.floor(((spec.period ?? 10) * 0.6)));
      for (let i = 0; i < n; i++) { if (i) dark(CADENCE.Q[1]); segs.push({ c, d: CADENCE.Q[0] }); }
      return;
    }
    ph.groups.forEach((g, gi) => {
      if (gi) dark(2);
      for (let i = 0; i < g; i++) {
        if (ph.type === 'Q' || ph.type === 'VQ' || ph.type === 'UQ') {
          const [on, off] = CADENCE[ph.type];
          if (i) dark(off);
          segs.push({ c, d: on });
        } else {
          if (i) dark(ph.type === 'LFl' ? 1.5 : 1);
          segs.push({ c, d: ph.type === 'LFl' ? 2 : 0.5 });
        }
      }
    });
  });
  const used = segs.reduce((a, x) => a + x.d, 0);
  const period = spec.period ?? Math.ceil(used + 3);
  dark(Math.max(0.5, period - used));
  return { segments: segs, period: Math.max(period, used + 0.5) };
}

const DE_TYPE: Record<string, string> = { LFl: 'Blk', Fl: 'Blz', VQ: 'SFkl', UQ: 'UFkl', IQ: 'Fkl unt', Q: 'Fkl', Oc: 'Ubr', Iso: 'Glt', Mo: 'Mo', F: 'F', Al: 'Al' };
const DE_COLOR: Record<string, string> = { Bu: 'Bu', W: 'w', R: 'r', G: 'gn', Y: 'g' };

/** Older German chart notation, e.g. "Q(6)+LFl W 15s" → "Fkl(6)+Blk w 15s". */
export function toGerman(notation: string): string {
  const [first, ...rest] = notation.trim().split(/\s+/);
  const head = first.replace(/LFl|Fl|VQ|UQ|IQ|Q|Oc|Iso|Mo|Al|F/g, (t) => DE_TYPE[t] ?? t);
  const tail = rest.map((tok) => (/^(Bu|W|R|G|Y)+$/.test(tok) ? tok.replace(/Bu|W|R|G|Y/g, (c) => DE_COLOR[c]) : tok));
  return [head, ...tail].join(' ');
}

const COLOR_NAME: Record<LightColor, string> = { W: 'weiß', R: 'rot', G: 'grün', Y: 'gelb', Bu: 'blau' };
export const colorName = (c: LightColor) => COLOR_NAME[c];
export const LIGHT_CSS: Record<LightColor, string> = { W: '#FFF6DA', R: '#FF4A3D', G: '#3DF08A', Y: '#FFC93D', Bu: '#5A9BFF' };
