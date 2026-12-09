/** Progress of question families as four states: sicher / richtig / falsch / neu.
 *  "richtig" and "falsch" describe the latest answer, so progress shows from the first answer on;
 *  "sicher" needs two right answers marked "sicher" in a row, the second when due again (SRS level 3). */

export interface ProgressCounts { families: number; seen: number; sure: number; right?: number; wrong?: number }

export const STATE_LABEL = { sure: 'sicher', right: 'richtig', wrong: 'falsch', new: 'neu' } as const;
type StateKey = keyof typeof STATE_LABEL;

export function split(c: ProgressCounts) {
  const right = c.right ?? 0;
  const wrong = c.wrong ?? 0;
  const sure = c.sure;
  const fresh = Math.max(0, c.families - sure - right - wrong);
  // Share of answered families whose latest answer was right (sure counts as right).
  const accuracy = c.seen > 0 && c.right !== undefined ? Math.round(((right + sure) / c.seen) * 100) : null;
  const coverage = c.families ? Math.round((c.seen / c.families) * 100) : 0;
  return { sure, right, wrong, new: fresh, accuracy, coverage };
}

const fmt = (n: number) => n.toLocaleString('de-AT');

export function describe(c: ProgressCounts): string {
  const s = split(c);
  return `${fmt(c.seen)} von ${fmt(c.families)} Fragengruppen bearbeitet: ${fmt(s.sure)} sicher, ${fmt(s.right)} zuletzt richtig, ${fmt(s.wrong)} zuletzt falsch, ${fmt(s.new)} neu.`;
}

/** One whole split into parts; every non-zero part stays visible (min 3 px), 2 px gaps between parts. */
export function ProgressBar({ c, height = 8 }: { c: ProgressCounts; height?: number }) {
  const s = split(c);
  const parts: [StateKey, number][] = [['sure', s.sure], ['right', s.right], ['wrong', s.wrong], ['new', s.new]];
  return (
    <span className="pbar" style={{ height }} role="img" aria-label={describe(c)}>
      {parts.filter(([, v]) => v > 0).map(([k, v]) => (
        <span key={k} className={'pbar-' + k} style={{ flexGrow: v }}
          title={`${fmt(v)} ${STATE_LABEL[k]} (${Math.round((v / Math.max(1, c.families)) * 100)} %)`} />
      ))}
    </span>
  );
}

/** Legend in bar order; with counts when given. */
export function ProgressLegend({ c, showNew = true }: { c?: ProgressCounts; showNew?: boolean }) {
  const s = c ? split(c) : null;
  const keys: StateKey[] = showNew ? ['sure', 'right', 'wrong', 'new'] : ['sure', 'right', 'wrong'];
  return (
    <span className="plegend">
      {keys.map((k) => (
        <span key={k}><span className={'sw pbar-' + k} aria-hidden="true" />{s ? <strong>{fmt(s[k])}</strong> : null} {STATE_LABEL[k]}</span>
      ))}
    </span>
  );
}
