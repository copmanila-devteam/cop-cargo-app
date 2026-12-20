import { addDays, utc, wkLabel } from './format';

/** The portal's Excel export counts weeks from the Wednesday on or before 1 January, each running Wednesday to Tuesday
 *  (cashier/views.py, ReportsView._get_date_range_from_week). This mirrors that rule so the list can show the dates. */
export const EXPORT_WEEK_COUNT = 52;
const WEDNESDAY = 3; // Date.getUTCDay(): Sunday = 0
const DAYS_IN_A_WEEK = 7;

export interface ExportWeek { name: string; start: string; end: string; label: string }

/** First day (a Wednesday) of export week 1 of a year. */
export function firstExportWeekStart(year: number): string {
  const januaryFirst = `${year}-01-01`;
  const daysSinceWednesday = (utc(januaryFirst).getUTCDay() - WEDNESDAY + DAYS_IN_A_WEEK) % DAYS_IN_A_WEEK;
  return addDays(januaryFirst, -daysSinceWednesday);
}

/** "Week 1" to "Week 52" of the year of `today`, each with its first and last day. The name is what the portal expects. */
export function exportWeeksOf(today: string): ExportWeek[] {
  const firstStart = firstExportWeekStart(+today.slice(0, 4));
  return Array.from({ length: EXPORT_WEEK_COUNT }, (_unused, index) => {
    const start = addDays(firstStart, index * DAYS_IN_A_WEEK);
    const name = `Week ${index + 1}`;
    // wkLabel prints a Monday-to-Sunday range from its first day, so it is given this week's own first day
    return { name, start, end: addDays(start, DAYS_IN_A_WEEK - 1), label: `${name} · ${wkLabel(start)}` };
  });
}

/** The export week that holds `today`; the last one when today is past week 52. */
export function currentExportWeek(today: string): ExportWeek {
  const weeks = exportWeeksOf(today);
  return weeks.find(week => week.start <= today && today <= week.end) ?? weeks[weeks.length - 1];
}
