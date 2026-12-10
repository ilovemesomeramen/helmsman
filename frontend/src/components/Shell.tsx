import { NavLink, Outlet } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { api } from '../api';
import { num } from '../format';
import { IconExam, IconHome, IconPractice, IconResults, Logo, IconChartWork, IconTide, IconAuto, IconSun, IconMoon, IconLighthouse, IconCatalogue } from './icons';
import { setThemeChoice, useTheme, type ThemeChoice } from '../theme';

const THEMES: { id: ThemeChoice; label: string; icon: typeof IconSun }[] = [
  { id: 'auto', label: 'Auto', icon: IconAuto },
  { id: 'light', label: 'Hell', icon: IconSun },
  { id: 'dark', label: 'Dunkel', icon: IconMoon },
];

const links = [
  { to: '/', label: 'Übersicht', icon: IconHome, end: true },
  { to: '/pruefung', label: 'Probeprüfung', icon: IconExam, end: true },
  { to: '/ueben', label: 'Üben', icon: IconPractice, end: false },
  { to: '/fragen', label: 'Fragenkatalog', icon: IconCatalogue, end: false },
  { to: '/lichter', label: 'Lichter & Signale', icon: IconLighthouse, end: false },
  { to: '/statistik', label: 'Statistik', icon: IconResults, end: false },
];

export function Shell() {
  const meta = useQuery({ queryKey: ['meta'], queryFn: api.meta, staleTime: Infinity });
  const { choice } = useTheme();
  return (
    <div className="shell">
      <nav className="sidebar" aria-label="Hauptnavigation">
        <NavLink to="/" className="brand">
          <Logo />
          <span className="stack gap-4">
            <span className="brand-name">FB2 Trainer</span>
            <span className="brand-sub">Fahrtbereich 2 · Küste</span>
          </span>
        </NavLink>
        <div className="nav nav-main">
          {links.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => 'nav-link' + (isActive ? ' active' : '')}>
              <Icon />
              {label}
            </NavLink>
          ))}
        </div>
        <div className="nav nav-soon">
          <span className="kicker sm" style={{ padding: '0 14px 8px' }}>Weitere Prüfungsteile</span>
          <div className="nav-muted"><IconChartWork /><span>Kartenarbeit</span><span className="tag-soon">folgt</span></div>
          <div className="nav-muted"><IconTide /><span>Gezeitenarbeit</span><span className="tag-soon">folgt</span></div>
        </div>
        <div className="sidebar-foot stack gap-16">
          <div className="theme-switch" role="group" aria-label="Farbschema">
            {THEMES.map(({ id, label, icon: Icon }) => (
              <button key={id} type="button" aria-pressed={choice === id} onClick={() => setThemeChoice(id)}
                title={id === 'auto' ? 'Wie im Betriebssystem eingestellt' : label}>
                <Icon size={13} /><span className="label">{label}</span>
              </button>
            ))}
          </div>
          {meta.data && (
            <span className="stack gap-4 dataset-info">
              <span style={{ color: 'var(--ink-2)', fontWeight: 500 }}>ÖSV-Fragensammlung</span>
              <span>{num(meta.data.dataset.questions)} Fragen · Stand {meta.data.dataset.version.split('_')[0].split('-')[0]}</span>
            </span>
          )}
        </div>
      </nav>
      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}
