import type { ItemSource } from './types';

/** "Quelle: KVR Regel 27 b" linking to the official text; the verbatim quote shows on hover. */
export function SourceRef({ source, fallback }: { source?: ItemSource; fallback?: string }) {
  if (!source) return fallback ? <span className="tiny muted">{fallback}</span> : null;
  const title = source.quote ? `„${source.quote}“` : undefined;
  if (!source.url) return <span className="tiny muted source-ref-plain" title={title}>{source.ref}</span>;
  return <a className="tiny source-ref" href={source.url} target="_blank" rel="noreferrer" title={title}>{source.ref}</a>;
}

/** Primary and secondary source of an item, separated by a dot. */
export function SourceRefs({ item, fallback }: { item: { source?: ItemSource; source2?: ItemSource; source3?: ItemSource }; fallback?: string }) {
  return (
    <span className="source-refs">
      <SourceRef source={item.source} fallback={fallback} />
      {item.source2 && <><span className="tiny muted"> · </span><SourceRef source={item.source2} /></>}
      {item.source3 && <><span className="tiny muted"> · </span><SourceRef source={item.source3} /></>}
    </span>
  );
}
