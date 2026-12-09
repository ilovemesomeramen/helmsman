import type { Countdown } from './api';

const WEEKDAY = ['So', 'Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa'];

/** Text and progress of the exam countdown card. */
export function countdownText(cd: Countdown): { headline: string; target: string | null; share: number; done: boolean } {
  const d = new Date(cd.examDate + 'T12:00:00');
  const when = `${WEEKDAY[d.getDay()]} ${d.getDate()}.${d.getMonth() + 1}.`;
  const left = cd.daysLeft > 1 ? `noch ${cd.daysLeft} Tage` : cd.daysLeft === 1 ? 'noch 1 Tag' : cd.daysLeft === 0 ? 'heute' : 'vorbei';
  const headline = `Prüfung am ${when} · ${left}`;
  if (cd.dailyTarget === null) return { headline, target: null, share: 1, done: true };
  if (cd.dailyTarget === 0) return { headline, target: 'Alle Fragengruppen gesehen – jetzt Fehler wiederholen', share: 1, done: true };
  return {
    headline,
    target: `Tagesziel: ${cd.dailyTarget} neue Fragengruppen · heute ${cd.newToday}`,
    share: Math.min(1, cd.newToday / cd.dailyTarget),
    done: cd.newToday >= cd.dailyTarget,
  };
}
