import { describe, expect, it } from 'vitest';
import { calendarWeekYearOf, currentExportWeek, exportRangeOf, exportWeeksOf, firstWeekMondayOf, weeksInCalendarYear } from './exportWeeks';

describe('export weeks', () => {
  it('turns the selected period or dates into the days to export', () => {
    expect(exportRangeOf('2026', 'w2026-12-14')).toEqual({ start: '2026-12-14', end: '2026-12-20' });
    expect(exportRangeOf('2026', 'm1')).toEqual({ start: '2026-02-01', end: '2026-02-28' });
    expect(exportRangeOf('2026', 'm11')).toEqual({ start: '2026-12-01', end: '2026-12-31' });
    expect(exportRangeOf('2026', 'all')).toEqual({ start: '2026-01-01', end: '2026-12-31' });
    expect(exportRangeOf('2026', 'all', '2026-03-05')).toEqual({ start: '2026-03-05', end: '2026-12-31' });
  });
  it('starts week 1 on the Monday of the week that holds 4 January', () => {
    expect(firstWeekMondayOf(2026)).toBe('2025-12-29');
    expect(firstWeekMondayOf(2025)).toBe('2024-12-30');
  });
  it('knows which years have 53 weeks', () => {
    expect(weeksInCalendarYear(2026)).toBe(53);
    expect(weeksInCalendarYear(2025)).toBe(52);
  });
  it('lists Monday-to-Sunday weeks named as the portal expects', () => {
    const weeks = exportWeeksOf('2026-12-20');
    expect(weeks).toHaveLength(53);
    expect(weeks[0]).toMatchObject({ name: 'Week 1', start: '2025-12-29', end: '2026-01-04' });
    expect(weeks[50]).toMatchObject({ name: 'Week 51', start: '2026-12-14', end: '2026-12-20', label: 'Week 51 · 14–20 Dec 2026' });
  });
  it('finds the week that holds today, also across the new year', () => {
    expect(currentExportWeek('2026-12-20').name).toBe('Week 51');
    expect(currentExportWeek('2026-12-21').name).toBe('Week 52');
    expect(calendarWeekYearOf('2027-01-02')).toBe(2026); // still the last week of 2026
    expect(currentExportWeek('2027-01-02')).toMatchObject({ name: 'Week 53', start: '2026-12-28', end: '2027-01-03' });
  });
});
