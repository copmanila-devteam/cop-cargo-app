import { describe, expect, it } from 'vitest';
import { addDays, dateLabel, mondayIndex, pct, peso, peso2, timeLabel, wkLabel } from './format';

describe('format', () => {
  it('formats money', () => {
    expect(peso(1450.4)).toBe('₱1,450');
    expect(peso2(17.466)).toBe('₱17.47');
  });
  it('does date maths across a month end', () => {
    expect(addDays('2026-11-30', 1)).toBe('2026-12-01');
    expect(mondayIndex('2026-12-13')).toBe(6);
  });
  it('labels dates, times and weeks', () => {
    expect(dateLabel('2026-12-15')).toBe('15 Dec 2026');
    expect(timeLabel('2026-12-13T00:05')).toBe('12:05 AM');
    expect(wkLabel('2026-12-07')).toBe('07–13 Dec 2026');
    expect(wkLabel('2026-11-30')).toBe('30 Nov–06 Dec 2026');
  });
  it('shows a dash when there is nothing to divide by', () => {
    expect(pct(1, 0)).toBe('–');
    expect(pct(1, 8)).toBe('12.5%');
  });
});
