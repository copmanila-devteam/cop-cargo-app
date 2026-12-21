import { describe, expect, it } from 'vitest';
import { SEGMENT_GAP, axisTop, dayBars, shortDay } from './signInChart';

describe('sign-in chart', () => {
  it('picks an axis top that holds the biggest day', () => {
    expect([0, 3, 4, 5, 10, 11, 37, 40, 41, 250].map(axisTop)).toEqual([4, 4, 4, 10, 10, 20, 40, 40, 100, 400]);
  });
  it('stacks the failed part above the signed-in part with a gap', () => {
    const { bars, top } = dayBars([{ day: '2026-12-01', signed_in: 5, failed: 5 }, { day: '2026-12-02', signed_in: 0, failed: 0 }], 200, 100);
    expect(top).toBe(10);
    expect(bars[0]).toMatchObject({ signedInY: 50, signedInHeight: 50, failedHeight: 50, failedY: 50 - SEGMENT_GAP - 50, width: 24 });
    expect(bars[1]).toMatchObject({ signedInHeight: 0, failedHeight: 0, x: 100 + (100 - 24) / 2 });
  });
  it('uses no gap when a day has only one kind', () => {
    expect(dayBars([{ day: '2026-12-01', signed_in: 0, failed: 2 }], 100, 100).bars[0].failedY).toBe(50);
  });
  it('writes a short day label', () => { expect(shortDay('2026-12-05')).toBe('5 Dec'); });
});
