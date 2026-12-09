import type { ReactNode } from 'react';

/** Kicker line, then title and actions on one row, vertically centred. */
export function PageHeader({ kicker, title, actions, size }: { kicker?: ReactNode; title: ReactNode; actions?: ReactNode; size?: number }) {
  return (
    <header className="page-header">
      {kicker && <span className="kicker">{kicker}</span>}
      <div className="page-header-row">
        <h1 className="page-title" style={size ? { fontSize: size } : undefined}>{title}</h1>
        {actions && <div className="row wrap gap-12">{actions}</div>}
      </div>
    </header>
  );
}
