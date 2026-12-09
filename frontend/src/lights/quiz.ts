import { norm, sideName, signature } from './geometry';
import { toGerman } from './kennung';
import { describeColors, describePattern } from './text';
import type { ItemProgress, ItemSource, LightsUnits, UnitId } from './types';
import { unitItems } from './types';

export type Visual =
  | { kind: 'lamp'; notation: string }
  | { kind: 'buoy'; id: string }
  | { kind: 'vessel'; id: string; aspect: number }
  | { kind: 'shapes'; id: string }
  | { kind: 'sound'; pattern: string }
  | { kind: 'text'; text: string }
  | { kind: 'flag'; id: string }
  | { kind: 'hoist'; ids: string[] }
  | { kind: 'none' };

export interface Question {
  item: string;
  unit: UnitId;
  prompt: string;
  visual: Visual;
  options: string[];
  answer: number;
  /** International notation of the light shown or named (lamp and text questions about marks). */
  notation?: string;
  explain: { title: string; lines: string[]; rule?: string; source?: ItemSource; source2?: ItemSource; source3?: ItemSource };
}

/** Items whose name is also a true answer for the other (e.g. a dredger is also manövrierbehindert) are never distractors. */
const overlaps = (a: { id: string; alsoTrue?: string[] }, b: { id: string; alsoTrue?: string[] }) =>
  !!(a.alsoTrue?.includes(b.id) || b.alsoTrue?.includes(a.id));

const pickN = <T,>(xs: T[], n: number) => [...xs].sort(() => Math.random() - 0.5).slice(0, n);
const one = <T,>(xs: T[]) => xs[Math.floor(Math.random() * xs.length)];

function withOptions(correct: string, distractors: string[], preferred: string[] = []): { options: string[]; answer: number } {
  const pool = [...new Set(distractors.filter((d) => d !== correct))];
  const pref = pickN(pool.filter((d) => preferred.includes(d)), 2);
  const rest = pickN(pool.filter((d) => !pref.includes(d)), 3 - pref.length);
  const options = pickN([correct, ...pref, ...rest], 4);
  return { options, answer: options.indexOf(correct) };
}

// Characteristics that are easy to confuse are offered together.
const CONFUSE = [['Fl', 'LFl', 'Fl2', 'Fl21'], ['Q', 'VQ', 'UQ', 'IQ', 'Q3'], ['Oc', 'Iso', 'Oc2'], ['Mo', 'Al', 'F']];
const SIDE_LABEL = {
  vorn: 'Von vorn – es kommt auf dich zu', steuerbord: 'Seine Steuerbordseite', backbord: 'Seine Backbordseite', achtern: 'Von achtern – es fährt von dir weg',
} as const;
const RULE_21: ItemSource = { ref: 'KVR Regel 21', url: 'https://www.gesetze-im-internet.de/seestro_1972/regel_21.html' };
const ASPECTS = [0, 20, 45, 70, 90, 110, 135, 160, 180, 200, 225, 250, 270, 290, 315, 340];
const SIDE_ASPECTS = { vorn: [-1, 0, 1], steuerbord: [45, 70, 95], achtern: [160, 180, 200], backbord: [-95, -70, -45] };

export function makeQuestion(units: LightsUnits, item: string): Question {
  const [kind, id] = item.split(':');

  if (kind === 'kennungen') {
    const items = units.kennungen.items;
    const c = items.find((x) => x.id === id)!;
    const group = CONFUSE.find((g) => g.includes(c.id)) ?? [];
    const explain = { title: `${c.abbr} – ${c.name}`, lines: [c.definition, ...(c.abbrDe && c.abbrDe !== c.abbr ? [`Ältere deutsche Schreibweise: ${c.abbrDe}`] : []), `Beispiel: ${c.example}`], source: c.source, source2: c.source2 };
    const r = Math.random();
    if (r < 0.5) {
      const prefer = items.filter((x) => group.includes(x.id)).map((x) => x.abbr);
      return { item, unit: 'kennungen', prompt: 'Welche Kennung siehst du?', visual: { kind: 'lamp', notation: c.example },
        ...withOptions(c.abbr, items.map((x) => x.abbr), prefer), explain };
    }
    const prefer = items.filter((x) => group.includes(x.id)).map((x) => x.name);
    // The exam uses the international abbreviations, once the older German one (SFkl, C090403).
    const german = !!c.abbrDe && c.abbrDe !== c.abbr && r > 0.8;
    const shown = german ? c.abbrDe : c.abbr;
    return { item, unit: 'kennungen', prompt: `Was bedeutet „${shown}“ in der Kennung eines Leuchtfeuers?`, visual: { kind: 'text', text: shown },
      ...withOptions(c.name, items.map((x) => x.name), prefer), explain };
  }

  if (kind === 'seezeichen') {
    const marks = units.seezeichen.items;
    const m = marks.find((x) => x.id === id)!;
    const explain = { title: m.name, lines: [m.meaning, describeColors(m), `Feuer: ${m.lights.join(', ')}`], source: m.source, source2: m.source2 };
    const candidates = marks.filter((x) => !overlaps(m, x));
    const prefer = candidates.filter((x) => x.group === m.group).map((x) => x.name);
    const r = Math.random();
    if (r < 0.34) {
      return { item, unit: 'seezeichen', prompt: 'Welches Seezeichen ist das?', visual: { kind: 'buoy', id: m.id },
        ...withOptions(m.name, candidates.map((x) => x.name), prefer), explain };
    }
    const notation = one(m.lights);
    const others = candidates.filter((x) => !x.lights.includes(notation)).map((x) => x.name);
    if (r < 0.67) {
      return { item, unit: 'seezeichen', prompt: 'Nachts siehst du dieses Feuer auf einer Tonne. Welches Seezeichen ist es?',
        visual: { kind: 'lamp', notation }, notation, ...withOptions(m.name, others, prefer), explain };
    }
    // As in the exam (C090405–C090408): the Kennung as text; sometimes in the older German form (C090403).
    const shown = Math.random() < 0.3 ? toGerman(notation) : notation;
    return { item, unit: 'seezeichen', prompt: `Welches Seezeichen hat die Kennung „${shown}“?`,
      visual: { kind: 'text', text: shown }, notation, ...withOptions(m.name, others, prefer), explain };
  }

  if (kind === 'schiffe' || kind === 'schiffe-seite') {
    const vessels = units.schiffe.items;
    const v = vessels.find((x) => x.id === id)!;
    if (kind === 'schiffe-seite') {
      const side = one(Object.keys(SIDE_ASPECTS) as (keyof typeof SIDE_ASPECTS)[]);
      const aspect = one(SIDE_ASPECTS[side]);
      const options = Object.values(SIDE_LABEL);
      return { item, unit: 'schiffe', prompt: `${v.name}. Von wo siehst du es?`, visual: { kind: 'vessel', id: v.id, aspect },
        options, answer: options.indexOf(SIDE_LABEL[side]),
        explain: { title: SIDE_LABEL[side], lines: [explainSide(norm(aspect))], source: RULE_21 } };
    }
    // Prefer views where the fewest other configurations look identical (a lone white light fits many).
    const clash = (a: number) => vessels.filter((x) => x.id !== v.id && signature(x, a) === signature(v, a)).length;
    const least = Math.min(...ASPECTS.map(clash));
    const aspect = one(ASPECTS.filter((a) => clash(a) === least));
    const sig = signature(v, aspect);
    const usable = vessels.filter((x) => signature(x, aspect) !== sig && !overlaps(v, x));
    const distinct = usable.map((x) => x.name);
    const prefer = usable.filter((x) => x.group === v.group).map((x) => x.name);
    return { item, unit: 'schiffe', prompt: 'Welches Fahrzeug zeigt diese Lichter?', visual: { kind: 'vessel', id: v.id, aspect },
      ...withOptions(v.name, distinct, prefer),
      explain: { title: v.name, lines: [v.hint, `Du siehst es ${sideText(sideName(aspect))}.`], rule: `KVR Regel ${v.rule}`, source: v.source } };
  }

  if (kind === 'tagzeichen') {
    const items = units.tagzeichen.items;
    const s = items.find((x) => x.id === id)!;
    return { item, unit: 'tagzeichen', prompt: 'Was zeigt dieses Tagzeichen an?', visual: { kind: 'shapes', id: s.id },
      ...withOptions(s.name, items.filter((x) => !overlaps(s, x)).map((x) => x.name)), explain: { title: s.name, lines: [s.hint], rule: `KVR Regel ${s.rule}`, source: s.source } };
  }

  if (kind === 'flaggen') return flagQuestion(units, item, id);

  const items = units.schall.items;
  const s = items.find((x) => x.id === id)!;
  const sameContext = items.filter((x) => x.group === s.group).map((x) => x.meaning);
  const others = items.filter((x) => x.pattern !== s.pattern).map((x) => x.meaning);
  const context = s.group === 'Verminderte Sicht' ? 'Bei verminderter Sicht hörst du' : s.group === 'Notsignal' ? 'Du hörst' : 'Ein Fahrzeug in Sicht gibt';
  return { item, unit: 'schall', prompt: `${context} dieses Signal. Was bedeutet es?`, visual: { kind: 'sound', pattern: s.pattern },
    ...withOptions(s.meaning, others, sameContext),
    explain: { title: describePattern(s.pattern), lines: [s.meaning, ...(s.who ? [`Gilt für: ${s.who}`] : []), ...(s.interval ? [`Wiederholung: ${s.interval}`] : [])], rule: `KVR Regel ${s.rule}`, source: s.source } };
}

function sideText(s: ReturnType<typeof sideName>) {
  return { vorn: 'von vorn', steuerbord: 'von seiner Steuerbordseite', backbord: 'von seiner Backbordseite', achtern: 'von achtern' }[s];
}

function explainSide(t: number): string {
  if (Math.abs(t) <= 2) return 'Rot und Grün zugleich: Es kommt genau auf dich zu. Grün links, Rot rechts.';
  if (Math.abs(t) >= 112.5) return 'Kein Seitenlicht, nur die Lichter nach achtern (Hecklicht, ggf. Schlepplicht): Du siehst es von achtern.';
  return t > 0 ? 'Grünes Seitenlicht: Du siehst seine Steuerbordseite, es fährt von links nach rechts.'
    : 'Rotes Seitenlicht: Du siehst seine Backbordseite, es fährt von rechts nach links.';
}

/** A practice round: due items first, then new ones, then the least known. */
export function buildRound(units: LightsUnits, unitsToUse: UnitId[], progress: Record<string, ItemProgress>, size = 10): string[] {
  const all = unitsToUse.flatMap((u) => unitItems(units, u));
  const due = pickN(all.filter((i) => progress[i]?.isDue), size);
  const fresh = pickN(all.filter((i) => !progress[i]), size);
  const known = all.filter((i) => progress[i] && !progress[i].isDue)
    .sort((a, b) => progress[a].level - progress[b].level || Math.random() - 0.5);
  return [...due, ...fresh, ...known].slice(0, size).sort(() => Math.random() - 0.5);
}

const POSITION_PROMPT: Record<string, string> = {
  'pos-gast': 'Wo wird die Gastlandflagge gesetzt?', 'pos-signal': 'Wo werden Signalflaggen gesetzt?',
  'pos-q': 'Wo wird die Flagge Q gesetzt?', 'pos-stander': 'Wo wird der Clubstander gesetzt?',
};
const POSITIONS = ['Im Masttopp', 'Unter der Steuerbordsaling', 'Unter der Backbordsaling', 'Am Heck'];

function flagQuestion(units: LightsUnits, item: string, id: string): Question {
  const all = units.flaggen.items;
  const f = all.find((x) => x.id === id)!;
  const explain = {
    title: f.kind === 'position' ? `${f.name}: ${f.position}` : `${f.name}`,
    lines: [
      ...(f.kind === 'position' ? [] : [f.meaning]),
      ...(f.translated && f.meaningEn ? [`Original: „${f.meaningEn}“`] : []),
      ...(f.note ? [f.note] : []),
    ],
    source: f.source, source2: f.source2, source3: f.source3,
  };
  if (f.kind === 'position') {
    return { item, unit: 'flaggen', prompt: POSITION_PROMPT[f.id] ?? `Wo wird ${f.name} gesetzt?`,
      visual: f.name === 'Flagge Q' ? { kind: 'flag', id: 'Q' } : { kind: 'none' },
      ...withOptions(f.position!, POSITIONS), explain };
  }
  if (f.kind === 'multi') {
    const others = all.filter((x) => x.kind === 'multi').map((x) => x.meaning);
    return { item, unit: 'flaggen', prompt: 'Was bedeutet dieses Flaggensignal?', visual: { kind: 'hoist', ids: f.flags! },
      ...withOptions(f.meaning, others), explain };
  }
  const letters = all.filter((x) => x.kind === 'letter');
  const withMeaning = letters.filter((x) => x.id !== 'R');
  const r = Math.random();
  if (f.id === 'R' || r < 0.3) {
    return { item, unit: 'flaggen', prompt: 'Welche Flagge ist das?', visual: { kind: 'flag', id: f.id },
      ...withOptions(f.name, letters.map((x) => x.name)), explain };
  }
  if (r < 0.7) {
    return { item, unit: 'flaggen', prompt: 'Was bedeutet diese Signalflagge?', visual: { kind: 'flag', id: f.id },
      ...withOptions(f.meaning, withMeaning.map((x) => x.meaning)), explain };
  }
  return { item, unit: 'flaggen', prompt: `Welche Flagge bedeutet „${f.meaning}“?`, visual: { kind: 'text', text: '?' },
    ...withOptions(f.name, withMeaning.map((x) => x.name)), explain };
}
