import type { Mark, Topmark } from './types';

/** Describing texts for marks and sound patterns (no JSX, testable with plain Node). */

export const COLOR_DE: Record<string, string> = { red: 'rot', green: 'grün', yellow: 'gelb', black: 'schwarz', white: 'weiß', blue: 'blau' };
const TOPMARK_DE: Record<Topmark, string> = {
  cylinder: 'Zylinder', 'cone-up': 'Kegel, Spitze oben', 'cones-up': 'zwei Kegel, Spitzen oben', 'cones-down': 'zwei Kegel, Spitzen unten',
  'cones-base': 'zwei Kegel, Spitzen voneinander', 'cones-point': 'zwei Kegel, Spitzen zueinander', 'balls-2': 'zwei Bälle', ball: 'ein Ball',
  x: 'liegendes Kreuz', cross: 'stehendes Kreuz',
};
export function describeColors(m: Mark): string {
  const c = m.colors.values.map((x) => COLOR_DE[x]);
  const body = m.colors.type === 'stripes' ? `${c.join('-')} senkrecht gestreift` : m.colors.type === 'bands' ? `${c.join(' – ')} waagrecht` : c[0];
  return `${body}; Toppzeichen ${TOPMARK_DE[m.topmark]} (${COLOR_DE[m.topmarkColor]})`;
}

export type Tok = 's' | 'l' | 'bell' | 'gong' | 'strike' | 'continuous';
export const tokens = (p: string) => p.split(' ').filter(Boolean) as Tok[];

export function describePattern(p: string): string {
  const de: Record<Tok, string> = { s: 'kurz', l: 'lang', bell: 'Glocke rasch läuten', gong: 'Gong', strike: 'Glockenschlag', continuous: 'anhaltend' };
  return tokens(p).map((t) => de[t]).join(' – ');
}
