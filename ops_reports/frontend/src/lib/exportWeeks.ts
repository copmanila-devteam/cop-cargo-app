import { addDays, mondayIndex, utc, wkLabel } from './format';

/** The portal's Approval history and its Excel export use calendar weeks: Monday to Sunday, numbered like the CW in the
 *  Period filter (ISO 8601: week 1 holds the first Thursday of the year). This mirrors cashier/calendar_weeks.py. */
const DAYS_IN_A_WEEK = 7;
const DAYS_FROM_MONDAY_TO_THURSDAY = 3;

export interface ExportWeek { name: string; start: string; end: string; label: string }

const mondayOf = (isoDate: string) => addDays(isoDate, -mondayIndex(isoDate));

/** The year a day's calendar week belongs to: the year of that week's Thursday. Early January can belong to the year before. */
export const calendarWeekYearOf = (isoDate: string) => utc(addDays(mondayOf(isoDate), DAYS_FROM_MONDAY_TO_THURSDAY)).getUTCFullYear();

/** Monday of calendar week 1: the week that holds 4 January. */
export const firstWeekMondayOf = (year: number) => mondayOf(`${year}-01-04`);

/** 52 or 53. */
export const weeksInCalendarYear = (year: number) =>
  Math.round((utc(firstWeekMondayOf(year + 1)).getTime() - utc(firstWeekMondayOf(year)).getTime()) / (DAYS_IN_A_WEEK * 864e5));

/** Every calendar week of the year that holds `today`, each with its Monday and Sunday. The name is what the portal expects. */
export function exportWeeksOf(today: string): ExportWeek[] {
  const year = calendarWeekYearOf(today);
  const firstMonday = firstWeekMondayOf(year);
  return Array.from({ length: weeksInCalendarYear(year) }, (_unused, index) => {
    const start = addDays(firstMonday, index * DAYS_IN_A_WEEK);
    const weekNumber = index + 1;
    const name = `Week ${weekNumber}`;
    return { name, start, end: addDays(start, DAYS_IN_A_WEEK - 1), label: `${name} · ${wkLabel(start)}` };
  });
}

/** The calendar week that holds `today`. */
export function currentExportWeek(today: string): ExportWeek {
  const weeks = exportWeeksOf(today);
  return weeks.find(week => week.start <= today && today <= week.end) ?? weeks[weeks.length - 1];
}
