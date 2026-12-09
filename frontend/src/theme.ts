import { useSyncExternalStore } from 'react';

/** Stored choice; 'auto' follows the operating system. */
export type ThemeChoice = 'auto' | 'light' | 'dark';
export type Theme = 'light' | 'dark';

const KEY = 'fb2.theme';
const media = window.matchMedia('(prefers-color-scheme: dark)');
const listeners = new Set<() => void>();

function readChoice(): ThemeChoice {
  let v: string | null = null;
  try { v = localStorage.getItem(KEY); } catch { /* storage blocked: follow the OS */ }
  return v === 'light' || v === 'dark' ? v : 'auto';
}

let choice: ThemeChoice = readChoice();

function resolve(c: ThemeChoice): Theme {
  return c === 'auto' ? (media.matches ? 'dark' : 'light') : c;
}

function apply() {
  // index.html sets the attribute before first paint with the same logic; this keeps it in sync.
  document.documentElement.dataset.theme = resolve(choice);
  listeners.forEach((l) => l());
}

media.addEventListener('change', () => { if (choice === 'auto') apply(); });
window.addEventListener('storage', (e) => { if (e.key === KEY) { choice = readChoice(); apply(); } });

export function setThemeChoice(c: ThemeChoice) {
  choice = c;
  try {
    if (c === 'auto') localStorage.removeItem(KEY); else localStorage.setItem(KEY, c);
  } catch { /* storage blocked: the choice lasts for this page only */ }
  apply();
}

function subscribe(l: () => void) {
  listeners.add(l);
  return () => { listeners.delete(l); };
}

/** Current choice and the theme it resolves to; re-renders on change (also from the OS or other tabs). */
export function useTheme(): { choice: ThemeChoice; theme: Theme } {
  const c = useSyncExternalStore(subscribe, () => choice);
  const t = useSyncExternalStore(subscribe, () => resolve(choice));
  return { choice: c, theme: t };
}

apply();
