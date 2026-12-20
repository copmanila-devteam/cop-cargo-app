import type { Dataset } from './dataset';
import type { Trip } from './types';
import { addDays, mondayIndex } from './format';

const DAYS_IN_A_WEEK = 7;
/** How many earlier days with trips the Service roster offers, besides the days of the current week. */
export const ROSTER_EARLIER_DAYS = 14;

/** Today on the server (the date the data was read), not the latest day that happens to have trips. */
export const todayOf = (dataset: Pick<Dataset, 'exported' | 'dmax'>) => dataset.exported.slice(0, 10) || dataset.dmax;

export interface CampusTotal { campus: string; trips: number; members: number; late: number }

/** One total per campus, in the order given, including campuses with no trip yet. */
export function campusTotals(trips: Pick<Trip, 'campus' | 'memberCount' | 'lateMinutes'>[], campuses: readonly string[]): CampusTotal[] {
  return campuses.map(campus => {
    const campusTrips = trips.filter(trip => trip.campus === campus);
    return {
      campus, trips: campusTrips.length,
      members: campusTrips.reduce((total, trip) => total + trip.memberCount, 0),
      late: campusTrips.filter(trip => trip.lateMinutes != null).length,
    };
  });
}

/** Monday to Sunday of the week that holds this day. */
export function daysOfWeekHolding(isoDate: string): string[] {
  const monday = addDays(isoDate, -mondayIndex(isoDate));
  return Array.from({ length: DAYS_IN_A_WEEK }, (_unused, dayOffset) => addDays(monday, dayOffset));
}

/** Days the Service roster offers, newest first: every day of the current week up to today, then the latest days that have trips. */
export function rosterDayChoices(tripDates: readonly string[], today: string): string[] {
  const currentWeekSoFar = daysOfWeekHolding(today).filter(day => day <= today);
  const daysWithTrips = [...new Set(tripDates)].sort().reverse().slice(0, ROSTER_EARLIER_DAYS);
  return [...new Set([...currentWeekSoFar, ...daysWithTrips])].sort().reverse();
}
