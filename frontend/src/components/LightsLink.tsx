import { Link } from 'react-router-dom';
import type { OptionKey, Question } from '../api';
import { UNIT_META, type UnitId } from '../lights/types';
import { IconLighthouse } from './icons';

// First match wins; seezeichen before kennungen because buoy questions often mention the light's Kennung.
const TOPICS: [UnitId, RegExp][] = [
  ['flaggen', /Signalflagge|abgebildeten? Flagge|Flagge „?[A-Z]“?(?![a-zäöü])|Flaggen [A-Z] |Gastlandflagge|Stander|Flaggenalphabet|November - Charlie/],
  ['schall', /Schallsignal|kurze[rn]? Ton|lange[rn]? Ton|Töne\b|Nebelsignal|Glocke|lang-(lang|kurz)|kurz-(kurz|lang)/],
  ['tagzeichen', /Tagzeichen|Signalkörper|Ankerball|Kegel mit (der )?Spitze|Stundenglas/],
  ['schiffe', /Topplicht|Seitenlicht|Hecklicht|Rundumlicht|Ankerlicht|Lichterführung|Dreifarbenlaterne|Zweifarbenlaterne|Lichter .*KVR|KVR .*Lichter/],
  ['seezeichen', /Seezeichen|\bTonnen?\b|Kardinal|Lateralsystem|Einzelgefahr|Mitte-?Fahrwasser|Sonderzeichen|Toppzeichen|(Nord|Ost|Süd|West)quadrant/],
  ['kennungen', /Leuchtfeuer|Sektorenfeuer|Leitfeuer|Leitsektor|Richtfeuer|Morsefeuer|Mischfeuer|Wechselfeuer|Festfeuer|Funkelfeuer/],
];

/** Topic from the question and its correct answers (wrong options mention unrelated things on purpose). */
export function lightsTopic(q: Question, correct: OptionKey[]): UnitId | null {
  const text = [q.question, ...q.options.filter((o) => correct.includes(o.key)).map((o) => o.text)].join(' ');
  return TOPICS.find(([, re]) => re.test(text))?.[0] ?? null;
}

/** "Lichter lernen →" for catalogue questions about lights, buoys, day shapes or sound signals. */
export function LightsLink({ q, correct }: { q: Question; correct: OptionKey[] }) {
  const unit = lightsTopic(q, correct);
  if (!unit) return null;
  return (
    <Link to={`/lichter/${unit}`} className="row gap-8 small" style={{ fontWeight: 600, textDecoration: 'none', alignSelf: 'flex-start' }}>
      <IconLighthouse size={16} /> {UNIT_META[unit].title} lernen →
    </Link>
  );
}
