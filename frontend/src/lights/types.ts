import type { FlagDesign, FlagShape } from './Flag';

export interface Source { name: string; url: string | null }
/** Item-level backing: rule or section, link to the official text, short verbatim quote. */
export interface ItemSource { ref: string; url?: string; quote?: string }

export interface Characteristic { id: string; abbr: string; abbrDe: string; name: string; example: string; definition: string; source?: ItemSource; source2?: ItemSource }
export interface MarkColors { type: 'solid' | 'bands' | 'stripes'; values: string[] }
export type Topmark = 'cylinder' | 'cone-up' | 'cones-up' | 'cones-down' | 'cones-base' | 'cones-point' | 'balls-2' | 'ball' | 'x' | 'cross';
export interface Mark {
  id: string; group: string; name: string; meaning: string; colors: MarkColors; alsoTrue?: string[]; source?: ItemSource; source2?: ItemSource;
  shape: 'pillar' | 'spar' | 'can' | 'cone' | 'sphere'; topmark: Topmark; topmarkColor: string; light: string; lights: string[];
}
export type LightKind = 'masthead' | 'side' | 'stern' | 'towing' | 'allround';
export interface VesselLight { kind: LightKind; color: 'white' | 'red' | 'green' | 'yellow'; x: number; y?: number; z: number; flash?: boolean }
/** `short` labels the vessel inside its group (the group already says what kind of vessel it is). */
export interface Vessel { id: string; group: string; name: string; short?: string; rule: string; hint: string; lights: VesselLight[]; alsoTrue?: string[]; source?: ItemSource; source2?: ItemSource }
export type Shape = 'ball' | 'cone-up' | 'cone-down' | 'cylinder' | 'diamond' | 'hourglass' | '';
export interface DayShape { id: string; name: string; rule: string; columns: Shape[][]; hint: string; where?: string; alsoTrue?: string[]; source?: ItemSource; source2?: ItemSource }
export interface SoundSignal { id: string; group: string; pattern: string; meaning: string; rule: string; interval?: string; who?: string; source?: ItemSource; source2?: ItemSource }

export interface LightsUnits {
  kennungen: { about: string; sources: Source[]; items: Characteristic[]; terms: { term: string; text: string; source?: ItemSource; source2?: ItemSource }[];
    chartExample: { notation: string; parts: [string, string][] } };
  seezeichen: { about: string; sources: Source[]; notes: string[]; notesSource?: ItemSource; items: Mark[] };
  schiffe: { about: string; sources: Source[]; arcs: { kind: LightKind; name: string; color: string; arc: number; text: string }[]; items: Vessel[] };
  tagzeichen: { about: string; sources: Source[]; shapes: { shape: Shape; name: string }[]; items: DayShape[] };
  schall: { about: string; sources: Source[]; items: SoundSignal[]; distressOther: string[]; distressSource?: ItemSource; toneSource?: ItemSource };
  flaggen: {
    about: string; sources: Source[]; translationNote: string; items: FlagItem[];
    rules: { title: string; text: string; source: ItemSource }[];
    numerals: FlagSymbol[]; substitutes: FlagSymbol[]; answering: FlagSymbol & { text: string; source: ItemSource };
    setSource: ItemSource; substituteSource: ItemSource;
  };
}
export type UnitId = keyof LightsUnits;

export interface ItemProgress { state: 'sure' | 'right' | 'wrong'; level: number; due: string | null; isDue: boolean; seen: number }
export interface LightsData { today: string; units: LightsUnits; progress: Record<string, ItemProgress> }

export interface FlagSymbol { id?: string; design: FlagDesign; shape: FlagShape }
export interface FlagItem {
  id: string; kind: 'letter' | 'multi' | 'position'; name: string; meaning: string; meaningEn?: string;
  letter?: string; phonetic?: string; design?: FlagDesign; shape?: FlagShape; flags?: string[]; position?: string;
  note?: string; translated?: boolean; source?: ItemSource; source2?: ItemSource; source3?: ItemSource;
}

export const UNIT_META: Record<UnitId, { title: string; short: string }> = {
  kennungen: { title: 'Leuchtfeuer', short: 'Kennungen von Leuchtfeuern' },
  seezeichen: { title: 'Seezeichen', short: 'Tonnen nach IALA Region A' },
  schiffe: { title: 'Schiffslichter', short: 'Lichterführung nach KVR' },
  tagzeichen: { title: 'Tagzeichen', short: 'Signalkörper nach KVR' },
  schall: { title: 'Schallsignale', short: 'Manöver, Nebel, Not' },
  flaggen: { title: 'Flaggen', short: 'Signalbuch und Flaggenführung' },
};
export const UNIT_ORDER: UnitId[] = ['kennungen', 'seezeichen', 'schiffe', 'tagzeichen', 'schall', 'flaggen'];

/** Progress counts over the given units, in the shape the progress bar expects. */
export function unitCounts(data: LightsData, units: UnitId[]) {
  const ids = units.flatMap((u) => unitItems(data.units, u));
  const st = ids.map((i) => data.progress[i]?.state);
  return {
    families: ids.length,
    seen: st.filter(Boolean).length,
    sure: st.filter((s) => s === 'sure').length,
    right: st.filter((s) => s === 'right').length,
    wrong: st.filter((s) => s === 'wrong').length,
    due: ids.filter((i) => data.progress[i]?.isDue).length,
  };
}

/** All quiz item ids of a unit (mirrors backend lights.item_ids). */
export function unitItems(units: LightsUnits, unit: UnitId): string[] {
  const ids = units[unit].items.map((it) => `${unit}:${it.id}`);
  if (unit === 'schiffe') {
    ids.push(...units.schiffe.items.filter((v) => v.lights.some((l) => l.kind !== 'allround')).map((v) => `schiffe-seite:${v.id}`));
  }
  return ids;
}
