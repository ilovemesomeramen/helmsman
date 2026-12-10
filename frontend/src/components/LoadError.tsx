/** Shown when a page's data cannot be loaded – in this local app that means the server is not running. */
export function LoadError({ what }: { what: string }) {
  return <p role="alert" className="banner warn">{what} nicht verfügbar. Server neu starten: uv run run.py</p>;
}
