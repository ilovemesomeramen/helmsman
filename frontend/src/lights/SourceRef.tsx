import type { ItemSource } from './types';

type Sourced = { source?: ItemSource; source2?: ItemSource; source3?: ItemSource };

const sourcesOf = (item: Sourced) => [item.source, item.source2, item.source3].filter((s): s is ItemSource => !!s);

/** The reference most items share (more than half cite it), so a card grid names it once instead of in every card. */
export function sharedRef(items: Sourced[]): string | null {
  const counts = new Map<string, number>();
  for (const it of items) for (const s of sourcesOf(it)) counts.set(s.ref, (counts.get(s.ref) ?? 0) + 1);
  const [ref, n] = [...counts].sort((a, b) => b[1] - a[1])[0] ?? [null, 0];
  return ref && n > items.length / 2 ? ref : null;
}

/** Names the shared reference once; the cards below link to it as "Quelle". */
export function SharedSource({ shared }: { shared: string | null }) {
  return shared ? <p className="tiny muted">Quelle, wenn nicht anders angegeben: {shared}</p> : null;
}

/** "KVR Regel 27 b" linking to the official text; the verbatim quote shows on hover.
 *  With `short`, the visible text is just "Quelle" (the full reference stays in the tooltip and for screen readers). */
export function SourceRef({ source, fallback, short = false }: { source?: ItemSource; fallback?: string; short?: boolean }) {
  if (!source) return fallback ? <span className="tiny muted">{fallback}</span> : null;
  const quote = source.quote ? `„${source.quote}“` : undefined;
  const title = short ? [source.ref, quote].filter(Boolean).join(' – ') : quote;
  const text = short ? 'Quelle' : source.ref;
  if (!source.url) return <span className="tiny muted" title={title}>{text}</span>;
  return <a className="tiny source-ref" href={source.url} target="_blank" rel="noreferrer" title={title} aria-label={short ? `Quelle: ${source.ref}` : undefined}>{text}</a>;
}

/** All sources of an item, separated by a dot. `shared` is the reference the surrounding grid already names; it comes first, as "Quelle". */
export function SourceRefs({ item, fallback, shared }: { item: Sourced; fallback?: string; shared?: string | null }) {
  const all = sourcesOf(item);
  const sources = [...all.filter((s) => s.ref === shared), ...all.filter((s) => s.ref !== shared)];
  if (!sources.length) return <SourceRef fallback={fallback} />;
  return (
    <span className="source-refs">
      {sources.map((s, i) => (
        <span key={s.ref}>{i > 0 && <span className="tiny muted"> · </span>}<SourceRef source={s} short={s.ref === shared} /></span>
      ))}
    </span>
  );
}
