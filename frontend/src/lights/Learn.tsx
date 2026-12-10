import { useState } from 'react';
import { Buoy } from './Buoy';
import { Flag, FlagHoist } from './Flag';
import { compass, visible } from './geometry';
import { toGerman } from './kennung';
import { Lamp } from './Lamp';
import { DayShapes, PlayButton, SoundPattern } from './Signals';
import { SharedSource, sharedRef, SourceRef, SourceRefs } from './SourceRef';
import { COLOR_DE, describeColors } from './text';
import type { FlagItem, LightsUnits, Source, UnitId } from './types';
import { NightView, TopView, VESSEL_CSS } from './Vessel';

export function Learn({ units, unit }: { units: LightsUnits; unit: UnitId }) {
  const view = {
    kennungen: <Kennungen u={units.kennungen} />,
    seezeichen: <Seezeichen u={units.seezeichen} />,
    schiffe: <Schiffe u={units.schiffe} />,
    tagzeichen: <Tagzeichen u={units.tagzeichen} />,
    schall: <Schall u={units.schall} />,
    flaggen: <Flaggen u={units.flaggen} />,
  }[unit];
  return <>{view}<Sources sources={units[unit].sources} /></>;
}

function Sources({ sources }: { sources: Source[] }) {
  return (
    <p className="tiny muted">
      Quellen: {sources.map((s, i) => (
        <span key={s.name}>{i ? ' · ' : ''}{s.url ? <a href={s.url} target="_blank" rel="noreferrer">{s.name}</a> : s.name}</span>
      ))}
    </p>
  );
}

// ------------------------------------------------------------------ Leuchtfeuer

function Kennungen({ u }: { u: LightsUnits['kennungen'] }) {
  const shared = sharedRef(u.items);
  return (
    <>
      <SharedSource shared={shared} />
      <div className="learn-grid">
        {u.items.map((c) => (
          <article key={c.id} className="card learn-card">
            <Lamp notation={c.example} size={56} />
            <div className="stack gap-4">
              <span className="row wrap" style={{ alignItems: 'baseline', columnGap: 8 }}>
                <strong className="abbr">{c.abbr}</strong>
                {c.abbrDe && c.abbrDe !== c.abbr && <span className="mono small muted">{c.abbrDe}</span>}
              </span>
              <span className="card-name">{c.name}</span>
              <span className="small ink-2">{c.definition}</span>
              <span className="tiny muted mono">{c.example} · {toGerman(c.example)}</span>
              <SourceRefs item={c} shared={shared} />
            </div>
          </article>
        ))}
      </div>

      <div className="split">
        <section className="card pad stack gap-12 grow">
          <h2 className="section-title">Seekarte lesen</h2>
          <p className="abbr" style={{ fontSize: 20 }}>{u.chartExample.notation}</p>
          <dl className="term-list">
            {u.chartExample.parts.map(([k, v]) => <div key={k}><dt className="mono">{k}</dt><dd>{v}</dd></div>)}
          </dl>
          <h2 className="section-title" style={{ marginTop: 12 }}>Begriffe</h2>
          <dl className="term-list">
            {u.terms.map((t) => <div key={t.term}><dt>{t.term}</dt><dd>{t.text} <SourceRefs item={t} /></dd></div>)}
          </dl>
        </section>
        <section className="card pad stack gap-12 side">
          <h2 className="section-title">Leitfeuer</h2>
          <LeadingLight />
          <p className="small ink-2 measure">Einlaufend (Region A): Rot an Backbord, Grün an Steuerbord. Im roten Sektor nach Steuerbord korrigieren, im grünen nach Backbord.</p>
        </section>
      </div>
    </>
  );
}

function LeadingLight() {
  const sector = (a0: number, a1: number, color: string) => {
    const p = (a: number) => [150 + 260 * Math.sin((a * Math.PI) / 180), 20 + 260 * Math.cos((a * Math.PI) / 180)];
    const [x0, y0] = p(a0), [x1, y1] = p(a1);
    return <path d={`M150 20 L${x0} ${y0} A260 260 0 0 0 ${x1} ${y1} Z`} fill={color} opacity="0.85" />;
  };
  return (
    <svg viewBox="0 0 300 240" className="night-view" role="img" aria-label="Leitfeuer: links rot, Mitte weiß, rechts grün, von See gesehen">
      <rect width="300" height="240" className="night-sky" />
      {sector(30, 4, VESSEL_CSS.green)}
      {sector(4, -4, VESSEL_CSS.white)}
      {sector(-4, -30, VESSEL_CSS.red)}
      <circle cx="150" cy="20" r="6" fill="#fff" />
      <path d="M150 226 L143 212 L150 216 L157 212 Z" fill="#cfd6df" />
      <text x="62" y="214" className="night-label">Rot</text><text x="150" y="196" textAnchor="middle" className="night-label">Weiß</text>
      <text x="238" y="214" textAnchor="end" className="night-label">Grün</text>
    </svg>
  );
}

// ------------------------------------------------------------------ Seezeichen

function Seezeichen({ u }: { u: LightsUnits['seezeichen'] }) {
  const groups = [...new Set(u.items.map((m) => m.group))];
  const shared = sharedRef(u.items);
  return (
    <>
      <div className="stack gap-12">
        <ul className="note-list measure">{u.notes.map((n, i) => <li key={n}>{n}{i === 0 && <> <SourceRef source={u.notesSource} /></>}</li>)}</ul>
        <SharedSource shared={shared} />
      </div>
      {groups.map((g) => (
        <section key={g} className="stack gap-12">
          <h2 className="section-title">{g === 'Sonstige' ? 'Weitere Zeichen' : `${g}zeichen`}</h2>
          <div className="learn-grid">
            {u.items.filter((m) => m.group === g).map((m) => (
              <article key={m.id} className="card learn-card">
                <Buoy mark={m} size={70} />
                <div className="stack gap-8">
                  <span className="card-name">{m.name}</span>
                  <span className="small ink-2">{m.meaning}</span>
                  <span className="tiny muted">{describeColors(m)}</span>
                  <span className="row gap-12" style={{ alignItems: 'center' }}>
                    <Lamp notation={m.light} size={30} strip={false} />
                    <span className="tiny mono">{m.lights.join(' · ')}</span>
                  </span>
                  <SourceRefs item={m} shared={shared} />
                </div>
              </article>
            ))}
          </div>
        </section>
      ))}
    </>
  );
}

// ------------------------------------------------------------------ Schiffslichter

const ASPECT_BUTTONS: [string, number][] = [['Von vorn', 0], ['Steuerbord', 90], ['Von achtern', 180], ['Backbord', 270]];
const KIND_DE = { masthead: 'Topplicht', side: 'Seitenlicht', stern: 'Hecklicht', towing: 'Schlepplicht', allround: 'Rundumlicht' } as const;

/** Pick a kind of vessel, then one of its few configurations; the viewer shows its lights from any side. */
function Schiffe({ u }: { u: LightsUnits['schiffe'] }) {
  const [id, setId] = useState(u.items[0].id);
  const [aspect, setAspect] = useState(30);
  const [outline, setOutline] = useState(true);
  const v = u.items.find((x) => x.id === id)!;
  const groups = [...new Set(u.items.map((x) => x.group))];
  const shown = v.lights.filter((l) => visible(l, aspect));
  const bearing = compass(aspect);
  return (
    <>
      <section className="card pad stack gap-20" aria-label="Lichterführung">
        <div className="stack gap-12">
          <div className="chapter-chips" role="group" aria-label="Art des Fahrzeugs">
            {groups.map((g) => (
              <button key={g} type="button" className="pill" aria-pressed={g === v.group}
                onClick={() => { if (g !== v.group) setId(u.items.find((x) => x.group === g)!.id); }}>{g}</button>
            ))}
          </div>
          <div className="vessel-chips" role="group" aria-label={v.group}>
            {u.items.filter((x) => x.group === v.group).map((x) => (
              <button key={x.id} type="button" className="vessel-item" aria-pressed={x.id === id} title={x.name} onClick={() => setId(x.id)}>{x.short ?? x.name}</button>
            ))}
          </div>
        </div>

        <div className="vessel-detail">
          <div className="stack gap-8">
            <div className="row between wrap gap-12" style={{ alignItems: 'baseline' }}>
              <h2 className="section-title">{v.name}</h2>
              <SourceRef source={v.source} fallback={`KVR Regel ${v.rule}`} />
            </div>
            <p className="ink-2 measure">{v.hint}</p>
          </div>
          <div className="vessel-stage">
            <NightView vessel={v} aspect={aspect} outline={outline} width={560} />
            <div className="vessel-aside">
              <TopView vessel={v} aspect={aspect} onAspect={setAspect} />
              <div className="stack gap-8">
                <span className="small" style={{ fontWeight: 600 }}>Von hier sichtbar</span>
                <ul className="light-list">
                  {shown.map((l, i) => (
                    <li key={i}><span className="sw" style={{ background: VESSEL_CSS[l.color] }} />{KIND_DE[l.kind]} {COLOR_DE[l.color]}{l.flash ? ', Funkellicht' : ''}</li>
                  ))}
                  {shown.length === 0 && <li className="muted">kein Licht</li>}
                </ul>
                <span className="tiny muted">Klick in die Draufsicht versetzt den Beobachter.</span>
              </div>
            </div>
          </div>
          <div className="row wrap gap-12">
            <div className="segmented" role="group" aria-label="Blickrichtung">
              {ASPECT_BUTTONS.map(([label, a]) => (
                <button key={label} type="button" aria-pressed={bearing === a} onClick={() => setAspect(a)}>{label}</button>
              ))}
            </div>
            <input type="range" min="0" max="359" value={bearing} onChange={(e) => setAspect(Number(e.target.value))}
              aria-label="Blickrichtung in Grad" style={{ flex: '1 1 160px', maxWidth: 320 }} />
            <label className="row gap-8 small"><input type="checkbox" checked={outline} onChange={(e) => setOutline(e.target.checked)} /> Umriss</label>
          </div>
        </div>
      </section>
      <section className="card pad stack gap-12">
        <h2 className="section-title">Sichtbereiche (Regel 21)</h2>
        <dl className="term-list">
          {u.arcs.map((a) => <div key={a.kind}><dt>{a.name} {a.arc.toLocaleString('de-AT')}°</dt><dd>{a.text}</dd></div>)}
        </dl>
      </section>
    </>
  );
}

// ------------------------------------------------------------------ Tagzeichen & Schall

function Tagzeichen({ u }: { u: LightsUnits['tagzeichen'] }) {
  return (
    <div className="learn-grid">
      {u.items.map((s) => (
        <article key={s.id} className="card learn-card">
          <DayShapes item={s} size={90} />
          <div className="stack gap-4">
            <span className="card-name">{s.name}</span>
            <span className="small ink-2">{s.hint}</span>
            <SourceRef source={s.source} fallback={`KVR Regel ${s.rule}`} />
          </div>
        </article>
      ))}
    </div>
  );
}

function Schall({ u }: { u: LightsUnits['schall'] }) {
  const groups = [...new Set(u.items.map((s) => s.group))];
  return (
    <>
      <p className="small ink-2">Kurzer Ton etwa 1 s, langer Ton 4–6 s. <SourceRef source={u.toneSource} /></p>
      {groups.map((g) => (
        <section key={g} className="card pad stack gap-4">
          <h2 className="section-title" style={{ marginBottom: 8 }}>{g}</h2>
          {u.items.filter((s) => s.group === g).map((s) => (
            <div key={s.id} className="sound-row">
              <SoundPattern pattern={s.pattern} />
              <PlayButton pattern={s.pattern} />
              <span className="stack gap-4">
                <span>{s.meaning}</span>
                <span className="tiny muted">{s.who ? `${s.who} · ` : ''}{s.interval ? `${s.interval} · ` : ''}<SourceRef source={s.source} fallback={`KVR Regel ${s.rule}`} /></span>
              </span>
            </div>
          ))}
          {g === 'Notsignal' && (
            <>
              <ul className="note-list" style={{ marginTop: 8 }}>{u.distressOther.map((d) => <li key={d}>{d}</li>)}</ul>
              <SourceRef source={u.distressSource} />
            </>
          )}
        </section>
      ))}
    </>
  );
}

// ------------------------------------------------------------------ Flaggen

function Flaggen({ u }: { u: LightsUnits['flaggen'] }) {
  const letters = u.items.filter((x) => x.kind === 'letter');
  const multi = u.items.filter((x) => x.kind === 'multi');
  const positions = u.items.filter((x) => x.kind === 'position');
  const byId = (fid: string) => u.items.find((x) => x.id === fid)!;
  const sharedLetters = sharedRef(letters);
  const sharedMulti = sharedRef(multi);
  return (
    <>
      <div className="stack gap-4">
        <p className="small muted measure">{u.translationNote}</p>
        <SharedSource shared={sharedLetters} />
      </div>
      <div className="learn-grid">
        {letters.map((f) => (
          <article key={f.id} className="card learn-card">
            <Flag design={f.design!} shape={f.shape} width={84} label={f.name} />
            <div className="stack gap-4">
              <span className="row wrap" style={{ alignItems: 'baseline', columnGap: 8 }}>
                <strong className="abbr">{f.letter}</strong>
                <span className="small muted">{f.phonetic}</span>
              </span>
              <span className="small">{f.meaning}</span>
              {f.note && <span className="tiny muted">{f.note}</span>}
              {f.translated && <span className="tiny muted">Übersetzung, Original: „{f.meaningEn}“</span>}
              <SourceRefs item={f} shared={sharedLetters} />
            </div>
          </article>
        ))}
      </div>

      <section className="stack gap-12">
        <div className="stack gap-4">
          <h2 className="section-title">Flaggensignale</h2>
          <SharedSource shared={sharedMulti} />
        </div>
        <div className="learn-grid">
          {multi.map((f) => (
            <article key={f.id} className="card learn-card">
              <FlagHoist flags={f.flags!.map(byId)} width={56} />
              <div className="stack gap-4">
                <strong className="mono">{f.flags!.join(' über ')}</strong>
                <span className="small">{f.meaning}</span>
                {f.translated && <span className="tiny muted">Übersetzung, Original: „{f.meaningEn}“</span>}
                <SourceRefs item={f} shared={sharedMulti} />
              </div>
            </article>
          ))}
        </div>
      </section>

      <div className="split">
        <section className="card pad stack gap-12 side">
          <h2 className="section-title">Flaggenführung</h2>
          <YachtFlags q={byId('Q')} />
          <ul className="note-list">
            {positions.map((p) => <li key={p.id}><strong>{p.name}:</strong> {p.position} <SourceRefs item={p} /></li>)}
          </ul>
        </section>
        <section className="card pad stack gap-12 grow">
          <h2 className="section-title">Regeln</h2>
          <dl className="term-list">
            {u.rules.map((r) => <div key={r.title}><dt>{r.title}</dt><dd>{r.text} <SourceRef source={r.source} /></dd></div>)}
          </dl>
          <h2 className="section-title" style={{ marginTop: 12 }}>Zahlenwimpel, Hilfsstander, Antwortwimpel</h2>
          <div className="row wrap gap-12" style={{ alignItems: 'flex-end' }}>
            {u.numerals.map((n) => (
              <span key={n.id} className="stack gap-4" style={{ alignItems: 'center' }}>
                <Flag design={n.design} shape={n.shape} width={60} label={`Zahlenwimpel ${n.id}`} /><span className="tiny mono">{n.id}</span>
              </span>
            ))}
          </div>
          <div className="row wrap gap-16" style={{ alignItems: 'flex-end' }}>
            {u.substitutes.map((n) => (
              <span key={n.id} className="stack gap-4" style={{ alignItems: 'center' }}>
                <Flag design={n.design} shape={n.shape} width={60} label={n.id!} /><span className="tiny">{n.id}</span>
              </span>
            ))}
            <span className="stack gap-4" style={{ alignItems: 'center' }}>
              <Flag design={u.answering.design} shape={u.answering.shape} width={60} label="Antwortwimpel" /><span className="tiny">Antwortwimpel</span>
            </span>
          </div>
          <p className="small ink-2 measure">
            Ein Flaggensatz: 26 Buchstabenflaggen, 10 Zahlenwimpel, 3 Hilfsstander und der Antwortwimpel. <SourceRef source={u.setSource} /><br />
            Hilfsstander wiederholen eine Flagge derselben Gruppe, wenn nur ein Satz an Bord ist. <SourceRef source={u.substituteSource} /><br />
            {u.answering.text} <SourceRef source={u.answering.source} />
          </p>
        </section>
      </div>
    </>
  );
}

/** Yacht seen from astern: starboard on the right. Burgee at the masthead, courtesy flag under the
 *  starboard spreader, signal flags (e.g. Q) under the port spreader. */
function YachtFlags({ q }: { q: FlagItem }) {
  return (
    <svg viewBox="0 0 260 230" width="100%" style={{ maxWidth: 320 }} role="img"
      aria-label="Jacht von achtern: Clubstander im Masttopp, Gastlandflagge unter der Steuerbordsaling, Signalflaggen unter der Backbordsaling">
      <rect width="260" height="230" rx="10" className="day-bg" />
      <line x1="130" y1="22" x2="130" y2="190" className="yacht-line" />
      <line x1="90" y1="95" x2="170" y2="95" className="yacht-line" />
      <line x1="130" y1="22" x2="60" y2="190" className="yacht-stay" /><line x1="130" y1="22" x2="200" y2="190" className="yacht-stay" />
      <path d="M78 190 Q130 226 182 190 Z" className="yacht-hull" />
      <path d="M130 22 L152 27 L130 32 Z" fill="#1F4E9C" />
      <line x1="170" y1="95" x2="170" y2="104" className="yacht-line" />
      <rect x="170" y="104" width="30" height="20" className="courtesy" />
      <line x1="90" y1="95" x2="90" y2="104" className="yacht-line" />
      <g transform="translate(62 104) scale(0.19)"><Flag design={q.design!} shape="rect" width={150} label="Flagge Q" /></g>
      <text x="158" y="22" className="yacht-label">Clubstander</text>
      <text x="204" y="118" className="yacht-label">Gastland</text>
      <text x="10" y="140" className="yacht-label">Signalflaggen, Q</text>
      <text x="22" y="90" className="yacht-label">Backbord</text>
      <text x="196" y="90" className="yacht-label">Steuerbord</text>
    </svg>
  );
}
