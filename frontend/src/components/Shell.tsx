import { NavLink, Outlet } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { api } from '../api';
import { IconExam, IconHome, IconPractice, IconResults, Logo } from './icons';

const links = [
  { to: '/', label: 'Übersicht', icon: IconHome, end: true },
  { to: '/pruefung', label: 'Probeprüfung', icon: IconExam, end: true },
  { to: '/ueben', label: 'Üben', icon: IconPractice, end: false },
  { to: '/ergebnisse', label: 'Ergebnisse', icon: IconResults, end: false },
];

export function Shell() {
  const meta = useQuery({ queryKey: ['meta'], queryFn: api.meta, staleTime: Infinity });
  return (
    <div className="shell">
      <nav className="sidebar" aria-label="Hauptnavigation">
        <NavLink to="/" className="brand">
          <Logo />
          <span className="stack gap-4">
            <span className="brand-name">FB2 Trainer</span>
            <span className="tiny muted">Befähigungsausweis Küste</span>
          </span>
        </NavLink>
        <div className="nav">
          {links.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => 'nav-link' + (isActive ? ' active' : '')}>
              <Icon />
              {label}
            </NavLink>
          ))}
        </div>
        <div className="nav">
          <span className="kicker" style={{ padding: '0 13px 8px', fontSize: 11 }}>Weitere Prüfungsteile</span>
          <div className="nav-muted">Kartenarbeit <span className="tag-risk" style={{ color: 'var(--muted)', borderColor: 'var(--line-strong)' }}>folgt</span></div>
          <div className="nav-muted">Gezeitenarbeit <span className="tag-risk" style={{ color: 'var(--muted)', borderColor: 'var(--line-strong)' }}>folgt</span></div>
        </div>
        <div className="sidebar-foot">
          {meta.data ? (
            <>OeSV-Fragensammlung {meta.data.dataset.version.split('_')[0]}<br />{meta.data.dataset.questions.toLocaleString('de-AT')} Fragen</>
          ) : ' '}
        </div>
      </nav>
      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}
