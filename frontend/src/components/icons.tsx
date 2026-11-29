import type { SVGProps } from 'react';

type P = SVGProps<SVGSVGElement> & { size?: number };

function base({ size = 18, ...rest }: P) {
  return { width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.7, 'aria-hidden': true, ...rest };
}

export const IconHome = (p: P) => (<svg {...base(p)}><path d="M3 11 12 4l9 7" /><path d="M5 10v10h14V10" /></svg>);
export const IconExam = (p: P) => (<svg {...base(p)}><rect x="4" y="3" width="16" height="18" rx="2" /><path d="M8 8h8M8 12h8M8 16h5" /></svg>);
export const IconPractice = (p: P) => (<svg {...base(p)}><path d="M4 19V5" /><path d="M4 19h16" /><path d="m8 15 4-4 3 3 5-6" /></svg>);
export const IconResults = (p: P) => (<svg {...base(p)}><circle cx="12" cy="12" r="8" /><path d="m8.5 12 2.5 2.5 4.5-5" /></svg>);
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
    <svg width={size} height={size} viewBox="0 0 30 30" fill="none" stroke="#16181D" strokeWidth="1.2" aria-hidden="true">
      <circle cx="15" cy="15" r="13.5" />
      <circle cx="15" cy="15" r="9" stroke="#C9C9C3" />
      <path d="M15 2.5 L17.2 15 L15 27.5 L12.8 15 Z" fill="#1F3A5A" stroke="#1F3A5A" />
      <path d="M2.5 15 L15 13 L27.5 15 L15 17 Z" fill="#FFFFFF" />
    </svg>
  );
}
