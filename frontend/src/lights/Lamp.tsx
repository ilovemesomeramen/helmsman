import { useEffect, useMemo, useRef } from 'react';
import { LIGHT_CSS, timeline, type Timeline } from './kennung';

export const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function colorAt(t: Timeline, time: number) {
  let x = time % t.period;
  for (const s of t.segments) {
    if (x < s.d) return s.c;
    x -= s.d;
  }
  return null;
}

/** A light in the dark, flashing with the characteristic's rhythm; optional rhythm strip with playhead. */
export function Lamp({ notation, size = 72, strip = true, label }: { notation: string; size?: number; strip?: boolean; label?: string }) {
  const tl = useMemo(() => timeline(notation), [notation]);
  const dot = useRef<HTMLSpanElement>(null);
  const head = useRef<SVGLineElement>(null);

  useEffect(() => {
    const still = reduced();
    const start = performance.now();
    let raf = 0;
    const tick = (now: number) => {
      const t = (now - start) / 1000;
      const c = still ? tl.segments.find((s) => s.c)?.c ?? null : colorAt(tl, t);
      if (dot.current) {
        dot.current.style.background = c ? LIGHT_CSS[c] : 'transparent';
        dot.current.style.boxShadow = c ? `0 0 ${size / 5}px ${size / 10}px ${LIGHT_CSS[c]}88, 0 0 ${size / 2}px ${size / 6}px ${LIGHT_CSS[c]}33` : 'none';
      }
      if (head.current) {
        const x = ((t % tl.period) / tl.period) * 100;
        head.current.setAttribute('x1', `${x}`);
        head.current.setAttribute('x2', `${x}`);
      }
      if (!still) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [tl, size]);

  return (
    <span className="lamp-wrap" style={{ width: size * 1.6 }}>
      <span className="lamp-night" style={{ height: size * 1.6 }} role="img" aria-label={label ?? `Leuchtfeuer ${notation}`}>
        <span ref={dot} className="lamp-dot" style={{ width: size / 5, height: size / 5 }} />
      </span>
      {strip && <RhythmStrip tl={tl} headRef={head} />}
    </span>
  );
}

/** One period as a strip: lit parts in the light colour, dark parts as track. */
export function RhythmStrip({ tl, headRef }: { tl: Timeline; headRef?: React.Ref<SVGLineElement> }) {
  let x = 0;
  return (
    <svg className="rhythm" viewBox="0 0 100 10" preserveAspectRatio="none" aria-hidden="true">
      <rect x="0" y="0" width="100" height="10" rx="2" className="rhythm-dark" />
      {tl.segments.map((s, i) => {
        const w = (s.d / tl.period) * 100;
        const r = s.c ? <rect key={i} x={x} y="1.5" width={Math.max(w, 0.6)} height="7" rx="1" fill={LIGHT_CSS[s.c]} /> : null;
        x += w;
        return r;
      })}
      {headRef && <line ref={headRef} x1="0" x2="0" y1="0" y2="10" className="rhythm-head" vectorEffect="non-scaling-stroke" />}
    </svg>
  );
}
