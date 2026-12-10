import type { ReactNode } from 'react';

/** Kicker line, then title and actions on one row, vertically centred. */
export function PageHeader({ kicker, title, actions }: { kicker?: ReactNode; title: ReactNode; actions?: ReactNode }) {
  return (
    <header className="page-header">
      {kicker && <span className="kicker">{kicker}</span>}
      <div className="page-header-row">
        <h1 className="page-title">{title}</h1>
        {actions && <div className="row wrap gap-12">{actions}</div>}
      </div>
    </header>
  );
}
