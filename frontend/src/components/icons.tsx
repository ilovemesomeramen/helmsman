import type { SVGProps } from 'react';

type P = SVGProps<SVGSVGElement> & { size?: number };

function base({ size = 18, ...rest }: P) {
  return { width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.7, 'aria-hidden': true, ...rest };
}

export const IconHome = (p: P) => (<svg {...base(p)}><path d="M3 11 12 4l9 7" /><path d="M5 10v10h14V10" /></svg>);
export const IconExam = (p: P) => (<svg {...base(p)}><rect x="4" y="3" width="16" height="18" rx="2" /><path d="M8 8h8M8 12h8M8 16h5" /></svg>);
export const IconPractice = (p: P) => (<svg {...base(p)}><path d="M4 19V5" /><path d="M4 19h16" /><path d="m8 15 4-4 3 3 5-6" /></svg>);
export const IconResults = (p: P) => (<svg {...base(p)}><circle cx="12" cy="12" r="8" /><path d="m8.5 12 2.5 2.5 4.5-5" /></svg>);
export const IconChartWork = (p: P) => (<svg {...base(p)}><path d="M3 6l6-2 6 2 6-2v14l-6 2-6-2-6 2z" /><path d="M9 4v14M15 6v14" /></svg>);
export const IconTide = (p: P) => (<svg {...base(p)}><path d="M3 9c2-2 4-2 6 0s4 2 6 0 4-2 6 0" /><path d="M3 15c2-2 4-2 6 0s4 2 6 0 4-2 6 0" /></svg>);
export const IconSun = (p: P) => (<svg {...base(p)}><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></svg>);
export const IconMoon = (p: P) => (<svg {...base(p)}><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z" /></svg>);
export const IconAuto = (p: P) => (<svg {...base(p)}><circle cx="12" cy="12" r="8" /><path d="M12 4a8 8 0 0 1 0 16z" fill="currentColor" /></svg>);
export const IconLighthouse = (p: P) => (<svg {...base(p)}><path d="M10 3h4l1 4H9z" /><path d="M9 7l-2 14h10L15 7" /><path d="M8 13h8" /><path d="M4 5l3 1M20 5l-3 1" /></svg>);
export const IconCatalogue = (p: P) => (<svg {...base(p)}><path d="M4 5a2 2 0 0 1 2-2h13v15H6a2 2 0 0 0-2 2z" /><path d="M4 20a2 2 0 0 0 2 2h13v-4" /><path d="M8 7h7M8 11h5" /></svg>);
export const IconSearch = (p: P) => (<svg {...base(p)}><circle cx="11" cy="11" r="6.5" /><path d="m16 16 4.5 4.5" /></svg>);
export const IconBack = (p: P) => (<svg {...base({ strokeWidth: 2, ...p })}><path d="M15 5l-7 7 7 7" /></svg>);
export const IconNext = (p: P) => (<svg {...base({ strokeWidth: 2, ...p })}><path d="M9 5l7 7-7 7" /></svg>);
export const IconCheck = (p: P) => (<svg {...base({ strokeWidth: 3, ...p })}><path d="m5 12 5 5 9-10" /></svg>);
export const IconClock = (p: P) => (<svg {...base({ strokeWidth: 2, ...p })}><circle cx="12" cy="13" r="8" /><path d="M12 9v4l2.5 2" /><path d="M9 2h6" /></svg>);
export const IconInfo = (p: P) => (<svg {...base({ strokeWidth: 2, ...p })}><circle cx="12" cy="12" r="9" /><path d="M12 8v5M12 16v.5" /></svg>);
export const IconCalendar = (p: P) => (<svg {...base(p)}><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M3 10h18M8 3v4M16 3v4" /></svg>);
export const IconGroup = (p: P) => (<svg {...base(p)}><rect x="3" y="3" width="8" height="8" rx="1.5" /><rect x="13" y="3" width="8" height="8" rx="1.5" /><rect x="3" y="13" width="8" height="8" rx="1.5" /><rect x="13" y="13" width="8" height="8" rx="1.5" /></svg>);
export const IconFlag = ({ filled, ...p }: P & { filled?: boolean }) => (
  <svg {...base({ strokeWidth: 2, ...p })} fill={filled ? 'currentColor' : 'none'}><path d="M5 21V4h11l-2 4 2 4H5" /></svg>
);

export function Logo({ size = 30 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 30 30" fill="none" stroke="var(--ink)" strokeWidth="1.2" aria-hidden="true">
      <circle cx="15" cy="15" r="13.5" />
      <circle cx="15" cy="15" r="9" stroke="var(--line-strong)" />
      <path d="M15 2.5 L17.2 15 L15 27.5 L12.8 15 Z" fill="var(--accent)" stroke="var(--accent)" />
      <path d="M2.5 15 L15 13 L27.5 15 L15 17 Z" fill="var(--bg)" />
    </svg>
  );
}
