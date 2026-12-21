import type { SignInDay } from './api';

/** The top of the count axis: the smallest of 4, 10, 20, 40, 100, 200, 400 ... that holds the biggest day, so the three grid lines are whole numbers. */
export function axisTop(biggestDay: number): number {
  let top = 4;
  for (let power = 1; top < biggestDay; power *= 10) {
    for (const step of [10, 20, 40]) { top = step * power; if (top >= biggestDay) break; }
  }
  return top;
}

export interface DayBar { day: string; signedIn: number; failed: number; x: number; width: number; signedInY: number; signedInHeight: number; failedY: number; failedHeight: number }

/** Gap between the "signed in" and "failed" parts of one bar, so the two never touch. */
export const SEGMENT_GAP = 2;

/** Where each day's bar goes inside a plot of the given size. The failed part sits on top of the signed-in part. */
export function dayBars(daily: SignInDay[], plotWidth: number, plotHeight: number): { bars: DayBar[]; top: number } {
  const top = axisTop(Math.max(0, ...daily.map(day => day.signed_in + day.failed)));
  const slotWidth = daily.length ? plotWidth / daily.length : 0;
  const barWidth = Math.max(2, Math.min(24, slotWidth - 4));
  const heightOf = (count: number) => (count / top) * plotHeight;
  const bars = daily.map((day, index) => {
    const signedInHeight = heightOf(day.signed_in);
    const failedHeight = heightOf(day.failed);
    const gap = day.signed_in && day.failed ? SEGMENT_GAP : 0;
    return {
      day: day.day, signedIn: day.signed_in, failed: day.failed, x: index * slotWidth + (slotWidth - barWidth) / 2, width: barWidth,
      signedInY: plotHeight - signedInHeight, signedInHeight, failedY: plotHeight - signedInHeight - gap - failedHeight, failedHeight,
    };
  });
  return { bars, top };
}

/** "5 Dec" from "2026-12-05". */
export function shortDay(isoDay: string): string {
  const [year, month, day] = isoDay.split('-').map(Number);
  return new Date(year, month - 1, day).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
}
