import { useEffect, useRef, useState } from 'react';
import { describePattern, tokens } from './text';
import type { DayShape, Shape } from './types';

export { describePattern } from './text';

/** Day shapes (black signal bodies), columns from port to starboard, shapes top to bottom. */
export function DayShapes({ item, size = 150 }: { item: DayShape; size?: number }) {
  const cols = item.columns;
  const rows = Math.max(...cols.map((c) => c.length));
  const w = Math.max(80, cols.length * 46 + 20), h = rows * 38 + 26;
  const x0 = w / 2 - ((cols.length - 1) * 46) / 2;
  return (
    <svg viewBox={`0 0 ${w} ${h}`} width={size} height={(size * h) / w} role="img" aria-label={item.name}>
      <rect width={w} height={h} rx="8" className="day-bg" />
      <line x1={w / 2} x2={w / 2} y1="2" y2={h - 2} className="shape-mast" />
      {cols.length > 1 && <line x1={x0 - 14} x2={x0 + (cols.length - 1) * 46 + 14} y1="8" y2="8" className="shape-mast" />}
      {cols.map((col, ci) => col.map((s, ri) => s && <ShapeGlyph key={`${ci}-${ri}`} shape={s} cx={x0 + ci * 46} cy={26 + ri * 38} />))}
    </svg>
  );
}

function ShapeGlyph({ shape, cx, cy }: { shape: Shape; cx: number; cy: number }) {
  const r = 13;
  switch (shape) {
    case 'ball': return <circle cx={cx} cy={cy} r={r} className="shape-body" />;
    case 'cone-up': return <path d={`M${cx - r} ${cy + r} L${cx + r} ${cy + r} L${cx} ${cy - r} Z`} className="shape-body" />;
    case 'cone-down': return <path d={`M${cx - r} ${cy - r} L${cx + r} ${cy - r} L${cx} ${cy + r} Z`} className="shape-body" />;
    case 'cylinder': return <rect x={cx - 9} y={cy - 16} width="18" height="32" className="shape-body" />;
    case 'diamond': return <path d={`M${cx} ${cy - 16} L${cx + r} ${cy} L${cx} ${cy + 16} L${cx - r} ${cy} Z`} className="shape-body" />;
    case 'hourglass': return <path d={`M${cx - r} ${cy - 16} L${cx + r} ${cy - 16} L${cx - r} ${cy + 16} L${cx + r} ${cy + 16} Z`} className="shape-body" />;
    default: return null;
  }
}

// ------------------------------------------------------------------ sound


/** Pattern as symbols: short and long blasts as bars, bells as text. */
export function SoundPattern({ pattern }: { pattern: string }) {
  return (
    <span className="sound-pattern" aria-label={describePattern(pattern)}>
      {tokens(pattern).map((t, i) =>
        t === 's' ? <span key={i} className="blast short" /> :
        t === 'l' ? <span key={i} className="blast long" /> :
        t === 'continuous' ? <span key={i} className="blast cont" /> :
        <span key={i} className="sound-word">{t === 'bell' ? 'Glocke 5 s' : t === 'gong' ? 'Gong 5 s' : '♦'}</span>)}
    </span>
  );
}


let ctx: AudioContext | null = null;

/** Plays a pattern: short blast 1 s, long 4 s, 1 s pause; bell as rapid strikes. */
export function PlayButton({ pattern }: { pattern: string }) {
  const [playing, setPlaying] = useState(false);
  const stop = useRef<() => void>(() => {});
  useEffect(() => () => stop.current(), []);

  const play = () => {
    if (playing) { stop.current(); return; }
    ctx ??= new AudioContext();
    const ac = ctx;
    const out = ac.createGain();
    out.gain.value = 0.18;
    out.connect(ac.destination);
    let t = ac.currentTime + 0.05;
    const nodes: AudioScheduledSourceNode[] = [];
    const horn = (d: number) => {
      for (const f of [180, 270]) {
        const o = ac.createOscillator(), g = ac.createGain();
        o.type = 'sawtooth'; o.frequency.value = f;
        g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(0.5, t + 0.05);
        g.gain.setValueAtTime(0.5, t + d - 0.08); g.gain.linearRampToValueAtTime(0, t + d);
        const lp = ac.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 900;
        o.connect(lp).connect(g).connect(out); o.start(t); o.stop(t + d); nodes.push(o);
      }
      t += d + 1;
    };
    const strike = (at: number, vol = 0.9) => {
      const o = ac.createOscillator(), g = ac.createGain();
      o.type = 'sine'; o.frequency.value = 1320;
      g.gain.setValueAtTime(vol, at); g.gain.exponentialRampToValueAtTime(0.001, at + 0.9);
      o.connect(g).connect(out); o.start(at); o.stop(at + 0.9); nodes.push(o);
    };
    for (const tok of tokens(pattern)) {
      if (tok === 's') horn(1);
      else if (tok === 'l') horn(4);
      else if (tok === 'continuous') horn(6);
      else if (tok === 'strike') { strike(t); t += 0.8; }
      else { for (let x = 0; x < 5; x += 0.14) strike(t + x, 0.5); t += 5.6; }
    }
    setPlaying(true);
    const timer = window.setTimeout(() => setPlaying(false), (t - ac.currentTime) * 1000);
    stop.current = () => { nodes.forEach((n) => { try { n.stop(); } catch { /* already stopped */ } }); window.clearTimeout(timer); setPlaying(false); };
  };

  return (
    <button type="button" className="btn btn-ghost play-btn" onClick={play} aria-label={playing ? 'Stopp' : 'Abspielen'}>
      {playing ? '■ Stopp' : '▶ Anhören'}
    </button>
  );
}
