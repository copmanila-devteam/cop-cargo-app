import { describe, expect, it } from 'vitest';
import { currentExportWeek, exportWeeksOf, firstExportWeekStart } from './exportWeeks';

describe('export weeks', () => {
  it('starts week 1 on the Wednesday on or before 1 January, like the portal', () => {
    expect(firstExportWeekStart(2026)).toBe('2025-12-31'); // 1 Jan 2026 is a Thursday
    expect(firstExportWeekStart(2025)).toBe('2025-01-01'); // 1 Jan 2025 is a Wednesday
  });
  it('lists 52 weeks, Wednesday to Tuesday, named as the portal expects', () => {
    const weeks = exportWeeksOf('2026-12-20');
    expect(weeks).toHaveLength(52);
    expect(weeks[0]).toMatchObject({ name: 'Week 1', start: '2025-12-31', end: '2026-01-06' });
    expect(weeks[11].name).toBe('Week 12');
  });
  it('finds the week that holds today', () => {
    expect(currentExportWeek('2026-12-20')).toMatchObject({ name: 'Week 51', start: '2026-12-16', end: '2026-12-22' });
    expect(currentExportWeek('2026-12-30').name).toBe('Week 52'); // past the last listed week
  });
});
