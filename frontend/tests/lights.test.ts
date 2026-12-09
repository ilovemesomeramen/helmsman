// Domain logic of the "Lichter & Signale" module: notation parser, Rule 21 arcs, quiz generation.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { timeline } from '../src/lights/kennung';
import { signature, sideName, visible } from '../src/lights/geometry';
import { makeQuestion } from '../src/lights/quiz';
import { unitItems, UNIT_ORDER, type LightsUnits } from '../src/lights/types';

const load = (f: string) => JSON.parse(readFileSync(new URL(`../../data/lights/${f}`, import.meta.url), 'utf8'));
const units: LightsUnits = {
  kennungen: load('characteristics.json'), seezeichen: load('marks.json'), schiffe: load('vessels.json'),
  tagzeichen: load('dayshapes.json'), schall: load('sounds.json'), flaggen: load('flags.json'),
};
const lit = (n: string) => timeline(n).segments.filter((s) => s.c).length;
const dark = (n: string) => timeline(n).segments.filter((s) => !s.c).length;

test('every notation in the data yields a timeline that fills its period', () => {
  const all = [...units.kennungen.items.map((c) => c.example), ...units.seezeichen.items.flatMap((m) => m.lights)];
  for (const n of all) {
    const t = timeline(n);
    const sum = t.segments.reduce((a, s) => a + s.d, 0);
    assert.ok(Math.abs(sum - t.period) < 1e-9, `${n}: ${sum} vs ${t.period}`);
    assert.ok(t.segments.every((s) => s.d > 0), n);
  }
});

test('flash counts match the notation', () => {
  assert.equal(lit('Fl(2+1) R 10s'), 3);
  assert.equal(lit('Q(9) W 15s'), 9);
  assert.equal(lit('VQ(6)+LFl W 10s'), 7);
  assert.equal(lit('Q(3) W 10s'), 3);
  assert.equal(lit('Mo(K) W 10s'), 3);
  assert.equal(timeline('LFl W 10s').segments[0].d, 2);           // Blink ≥ 2 s
  assert.ok(timeline('Fl G 5s').segments[0].d < 2);                // Blitz < 2 s
});

test('alternating lights: dark gaps only for the wreck buoy; decimal periods kept', () => {
  assert.equal(dark('Al WR 4s'), 0);
  assert.equal(dark('Al Oc Bu Y 3s'), 2);
  assert.equal(timeline('Fl W 2.5s').period, 2.5);
});

test('Rule 21 arcs with 2° sidelight overlap', () => {
  const l = (kind: string, color = 'white') => ({ kind, color, x: 0, z: 0 }) as any;
  assert.ok(visible(l('masthead'), 112.5) && !visible(l('masthead'), 113));
  assert.ok(visible(l('side', 'green'), -2) && !visible(l('side', 'green'), -3));
  assert.ok(visible(l('side', 'red'), 2) && !visible(l('side', 'red'), 3));
  assert.ok(visible(l('stern'), 112.5) && !visible(l('stern'), 112));
  assert.equal(sideName(0), 'vorn');
  assert.equal(sideName(20), 'steuerbord');
  assert.equal(sideName(-90), 'backbord');
  assert.equal(sideName(170), 'achtern');
});

test('quiz: no wrong option is also a true answer (property test)', () => {
  const vessels = new Map(units.schiffe.items.map((v) => [v.name, v]));
  const marks = new Map(units.seezeichen.items.map((m) => [m.name, m]));
  const shapes = new Map(units.tagzeichen.items.map((s) => [s.name, s]));
  const overlaps = (a: any, b: any) => a.alsoTrue?.includes(b.id) || b.alsoTrue?.includes(a.id);
  const items = UNIT_ORDER.flatMap((u) => unitItems(units, u));
  for (let round = 0; round < 40; round++) {
    for (const item of items) {
      const q = makeQuestion(units, item);
      assert.equal(q.options.length, new Set(q.options).size, `${item}: duplicate options`);
      assert.ok(q.answer >= 0 && q.answer < q.options.length, `${item}: answer missing`);
      const wrong = q.options.filter((_, i) => i !== q.answer);
      const [kind, id] = item.split(':');
      if (kind === 'schiffe' && q.visual.kind === 'vessel') {
        const v = units.schiffe.items.find((x) => x.id === id)!;
        for (const w of wrong) {
          const d = vessels.get(w)!;
          assert.notEqual(signature(d, q.visual.aspect), signature(v, q.visual.aspect), `${item}: ${w} looks identical`);
          assert.ok(!overlaps(v, d), `${item}: ${w} is also true`);
        }
      }
      if (kind === 'schiffe-seite' && q.visual.kind === 'vessel') {
        const expected = { vorn: 0, steuerbord: 1, backbord: 2, achtern: 3 }[sideName(q.visual.aspect)];
        assert.equal(q.answer, expected, `${item} at ${q.visual.aspect}°`);
        const v = units.schiffe.items.find((x) => x.id === id)!;
        if (sideName(q.visual.aspect) === 'vorn' && v.lights.some((l) => l.kind === 'side')) {
          const shown = v.lights.filter((l) => l.kind === 'side' && visible(l, q.visual.aspect)).map((l) => l.color).sort();
          assert.deepEqual(shown, ['green', 'red'], `${item}: from ahead both sidelights must show`);
        }
      }
      if (kind === 'seezeichen') {
        const m = units.seezeichen.items.find((x) => x.id === id)!;
        for (const w of wrong) {
          const d = marks.get(w)!;
          assert.ok(!overlaps(m, d), `${item}: ${w} is also true`);
          if (q.notation) assert.ok(!d.lights.includes(q.notation), `${item}: ${w} shows the same light`);
        }
      }
      if (kind === 'tagzeichen') {
        const s = units.tagzeichen.items.find((x) => x.id === id)!;
        for (const w of wrong) assert.ok(!overlaps(s, shapes.get(w)!), `${item}: ${w} is also true`);
      }
    }
  }
});

test('quiz asks the Kennung as text and the older German abbreviations, like the exam', () => {
  let markText = 0, markGerman = 0, germanAbbr = 0;
  for (let i = 0; i < 400; i++) {
    const m = makeQuestion(units, 'seezeichen:west');
    if (m.visual.kind === 'text') {
      markText++;
      if (m.visual.text.includes('SFkl') || m.visual.text.includes('Fkl')) markGerman++;
      assert.equal(m.options[m.answer], 'Westzeichen');
    }
    const k = makeQuestion(units, 'kennungen:VQ');
    if (k.visual.kind === 'text' && k.visual.text === 'SFkl') {
      germanAbbr++;
      assert.equal(k.options[k.answer], 'Schnelles Funkelfeuer');
    }
  }
  assert.ok(markText > 60 && markGerman > 10 && germanAbbr > 20, `${markText} ${markGerman} ${germanAbbr}`);
});

test('flag quiz: right answers, R never asked for a meaning, translations explained', () => {
  for (let i = 0; i < 300; i++) {
    const a = makeQuestion(units, 'flaggen:A');
    if (a.prompt === 'Welche Flagge ist das?') assert.equal(a.options[a.answer], 'A – Alfa');
    if (a.prompt === 'Was bedeutet diese Signalflagge?') assert.match(a.options[a.answer], /Taucher/);
    const r = makeQuestion(units, 'flaggen:R');
    assert.equal(r.prompt, 'Welche Flagge ist das?');
    assert.ok(!r.options.some((o) => o.startsWith('Keine eigene Bedeutung')));
    const e = makeQuestion(units, 'flaggen:E');
    assert.ok(e.explain.lines.some((l) => l.includes('I am altering my course to starboard')));
    const g = makeQuestion(units, 'flaggen:pos-gast');
    assert.equal(g.options[g.answer], 'Unter der Steuerbordsaling');
    const nc = makeQuestion(units, 'flaggen:NC');
    assert.deepEqual(nc.visual, { kind: 'hoist', ids: ['N', 'C'] });
    assert.match(nc.options[nc.answer], /Seenot/);
  }
});
