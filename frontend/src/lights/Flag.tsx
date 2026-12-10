import { useId } from 'react';

/** Signal flag designs of the International Code of Signals, drawn from a small design vocabulary. */
export type FlagColor = 'white' | 'red' | 'blue' | 'yellow' | 'black';
export type FlagShape = 'rect' | 'swallowtail' | 'pennant' | 'triangle';
export type FlagDesign =
  | { type: 'solid'; color: FlagColor }
  | { type: 'vbars'; colors: FlagColor[]; weights?: number[] }
  | { type: 'hbars'; colors: FlagColor[]; weights?: number[] }
  | { type: 'quarters'; colors: [FlagColor, FlagColor, FlagColor, FlagColor] }   // top-hoist, top-fly, bottom-hoist, bottom-fly
  | { type: 'chequer'; n: number; colors: [FlagColor, FlagColor] }
  | { type: 'diagonal'; colors: [FlagColor, FlagColor] }                          // lower hoist triangle, upper fly triangle
  | { type: 'saltire'; colors: [FlagColor, FlagColor] }                           // field, cross
  | { type: 'cross'; colors: [FlagColor, FlagColor] }                             // field, cross
  | { type: 'square'; colors: [FlagColor, FlagColor] }                            // field, centre square
  | { type: 'border'; colors: FlagColor[] }                                       // outer → inner
  | { type: 'diamond'; colors: [FlagColor, FlagColor] }                           // field, lozenge
  | { type: 'disc'; colors: [FlagColor, FlagColor]; cx?: number }                 // field, disc
  | { type: 'diagstripes'; colors: [FlagColor, FlagColor]; n?: number }
  | { type: 'triangles'; colors: [FlagColor, FlagColor, FlagColor, FlagColor] }  // top, fly, bottom, hoist
  | { type: 'hoistfly'; colors: [FlagColor, FlagColor]; split?: number }           // hoist part, fly part (vertical split)
  | { type: 'innertriangle'; colors: [FlagColor, FlagColor] };                     // field, smaller triangle inside (1st substitute)

export const FLAG_CSS: Record<FlagColor, string> = {
  white: '#FFFFFF', red: '#D22630', blue: '#1F4E9C', yellow: '#F7C600', black: '#16181D',
};

const W = 150, H = 100;

function outline(shape: FlagShape): string {
  switch (shape) {
    case 'rect': return `M0 0 H${W} V${H} H0 Z`;
    case 'swallowtail': return `M0 0 H${W} L${W * 0.72} ${H / 2} L${W} ${H} H0 Z`;
    case 'pennant': return `M0 0 L${W} ${H * 0.35} L${W} ${H * 0.65} L0 ${H} Z`;
    case 'triangle': return `M0 0 L${W} ${H / 2} L0 ${H} Z`;
  }
}

function Field({ d }: { d: FlagDesign }) {
  const c = (x: FlagColor) => FLAG_CSS[x];
  const bars = (colors: FlagColor[], weights: number[] | undefined, vertical: boolean) => {
    const w = weights ?? colors.map(() => 1);
    const total = w.reduce((a, b) => a + b, 0);
    let pos = 0;
    return colors.map((col, i) => {
      const size = ((vertical ? W : H) * w[i]) / total;
      const r = vertical
        ? <rect key={i} x={pos} y={0} width={size + 0.5} height={H} fill={c(col)} />
        : <rect key={i} x={0} y={pos} width={W} height={size + 0.5} fill={c(col)} />;
      pos += size;
      return r;
    });
  };
  switch (d.type) {
    case 'solid': return <rect width={W} height={H} fill={c(d.color)} />;
    case 'vbars': return <>{bars(d.colors, d.weights, true)}</>;
    case 'hbars': return <>{bars(d.colors, d.weights, false)}</>;
    case 'hoistfly': {
      const s = (d.split ?? 0.5) * W;
      return <><rect width={s + 0.5} height={H} fill={c(d.colors[0])} /><rect x={s} width={W - s} height={H} fill={c(d.colors[1])} /></>;
    }
    case 'quarters': return (
      <>
        <rect width={W / 2 + 0.5} height={H / 2 + 0.5} fill={c(d.colors[0])} />
        <rect x={W / 2} width={W / 2} height={H / 2 + 0.5} fill={c(d.colors[1])} />
        <rect y={H / 2} width={W / 2 + 0.5} height={H / 2} fill={c(d.colors[2])} />
        <rect x={W / 2} y={H / 2} width={W / 2} height={H / 2} fill={c(d.colors[3])} />
      </>
    );
    case 'chequer': {
      const cells = [];
      for (let r = 0; r < d.n; r++) for (let k = 0; k < d.n; k++) {
        cells.push(<rect key={`${r}-${k}`} x={(k * W) / d.n} y={(r * H) / d.n} width={W / d.n + 0.5} height={H / d.n + 0.5} fill={c(d.colors[(r + k) % 2])} />);
      }
      return <>{cells}</>;
    }
    case 'diagonal': return <><rect width={W} height={H} fill={c(d.colors[1])} /><path d={`M0 0 L${W} ${H} L0 ${H} Z`} fill={c(d.colors[0])} /></>;
    case 'saltire': return (
      <><rect width={W} height={H} fill={c(d.colors[0])} />
        <path d={`M0 0 L${W} ${H} M${W} 0 L0 ${H}`} stroke={c(d.colors[1])} strokeWidth={H * 0.2} /></>
    );
    case 'cross': return (
      <><rect width={W} height={H} fill={c(d.colors[0])} />
        <rect x={W / 2 - H * 0.1} width={H * 0.2} height={H} fill={c(d.colors[1])} />
        <rect y={H * 0.4} width={W} height={H * 0.2} fill={c(d.colors[1])} /></>
    );
    case 'square': return <><rect width={W} height={H} fill={c(d.colors[0])} /><rect x={W / 3} y={H / 3} width={W / 3} height={H / 3} fill={c(d.colors[1])} /></>;
    case 'border': return (
      <>{d.colors.map((col, i) => {
        const inset = (i * H) / (2 * d.colors.length);
        return <rect key={i} x={inset * (W / H)} y={inset} width={W - 2 * inset * (W / H)} height={H - 2 * inset} fill={c(col)} />;
      })}</>
    );
    case 'diamond': return <><rect width={W} height={H} fill={c(d.colors[0])} /><path d={`M${W / 2} 0 L${W} ${H / 2} L${W / 2} ${H} L0 ${H / 2} Z`} fill={c(d.colors[1])} /></>;
    case 'innertriangle': return <><rect width={W} height={H} fill={c(d.colors[0])} /><path d={`M${W * 0.1} ${H * 0.2} L${W * 0.72} ${H / 2} L${W * 0.1} ${H * 0.8} Z`} fill={c(d.colors[1])} /></>;
    case 'disc': return <><rect width={W} height={H} fill={c(d.colors[0])} /><circle cx={(d.cx ?? 0.5) * W} cy={H / 2} r={H * 0.28} fill={c(d.colors[1])} /></>;
    case 'diagstripes': {
      const n = d.n ?? 10, step = (W + H) / n;
      return (
        <><rect width={W} height={H} fill={c(d.colors[0])} />
          {Array.from({ length: n }, (_, i) => i % 2 ? (
            <path key={i} d={`M${i * step} 0 L${(i + 1) * step} 0 L${(i + 1) * step - H} ${H} L${i * step - H} ${H} Z`} fill={c(d.colors[1])} />
          ) : null)}</>
      );
    }
    case 'triangles': return (
      <>
        <path d={`M0 0 L${W} 0 L${W / 2} ${H / 2} Z`} fill={c(d.colors[0])} />
        <path d={`M${W} 0 L${W} ${H} L${W / 2} ${H / 2} Z`} fill={c(d.colors[1])} />
        <path d={`M0 ${H} L${W} ${H} L${W / 2} ${H / 2} Z`} fill={c(d.colors[2])} />
        <path d={`M0 0 L0 ${H} L${W / 2} ${H / 2} Z`} fill={c(d.colors[3])} />
      </>
    );
  }
}

/** One flag. Shapes: rectangular, swallow-tailed (A, B), pennant (numerals), triangle (substitutes). */
export function Flag({ design, shape = 'rect', width = 90, label }: { design: FlagDesign; shape?: FlagShape; width?: number; label: string }) {
  const clip = useId();
  return (
    <svg viewBox={`-2 -2 ${W + 4} ${H + 4}`} width={width} height={(width * (H + 4)) / (W + 4)} role="img" aria-label={label} className="flag">
      <defs><clipPath id={clip}><path d={outline(shape)} /></clipPath></defs>
      <g clipPath={`url(#${clip})`}><Field d={design} /></g>
      <path d={outline(shape)} fill="none" className="flag-edge" />
    </svg>
  );
}

/** Flags hoisted one above the other (multi-flag signals read from the top). */
export function FlagHoist({ flags, width = 70 }: { flags: { name: string; design?: FlagDesign; shape?: FlagShape }[]; width?: number }) {
  return (
    <span className="flag-hoist">
      {flags.map((f, i) => <Flag key={i} design={f.design!} shape={f.shape} width={width} label={f.name} />)}
    </span>
  );
}
