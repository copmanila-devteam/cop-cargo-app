/**
 * Plain-language interpretation of the weekly report for management.
 * Every sentence is computed from the records by fixed rules (no AI service, nothing leaves the server);
 * it explains WHY the week looks the way it does, not only what the numbers are.
 * Pure functions, returning plain text: the email builder escapes and lays it out.
 */
import type { Dataset } from './dataset';
import { agg } from './metrics';
import { addDays, peso } from './format';
import type { Agg, Trip, UnpaidRule } from './types';

const RECENT_WEEKS = 8;               // how far back the trend and outlook look
const MIN_WEEKS_FOR_TREND = 4;        // fewer weeks than this is too little history to call a trend
const TREND_IS_FLAT_BELOW = 0.05;     // a weekly change under 5% of the average counts as flat
const SPENDING_IS_UNEVEN_ABOVE = 0.25;// weekly spending varying more than 25% around its average counts as uneven
const RATE_GAP_WORTH_NOTING = 0.1;    // unpaid or late share 10 points away from the year-to-date share
const MIN_OUTLOOK_SPREAD = 0.1;       // the expected range is never narrower than 10% of the median
const ROBUST_SPREAD_FACTOR = 1.4826;  // turns the median absolute deviation into a standard-deviation equivalent

export interface Interpretation { headline: string; points: string[] }

export interface InterpretationInput {
  ds: Dataset;
  monday: string;
  rule: UnpaidRule;
  currentWeek: Agg;
  previousWeek: Agg;
  currentWeekTrips: Trip[];
  previousWeekTrips: Trip[];
  usualWeeklyRelease: number;
  yearToDate: Agg;
}

const signedPeso = (amount: number) => `${amount < 0 ? '−' : '+'}${peso(Math.abs(amount))}`;
const percentText = (share: number) => `${Math.round(share * 100)}%`;
const safeShare = (part: number, whole: number) => (whole ? part / whole : 0);
const tripsText = (count: number) => `${count} trip${count === 1 ? '' : 's'}`;

function median(values: number[]): number {
  const sorted = [...values].sort((first, second) => first - second);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

/** Amount released in each of the last regular weeks that had trips, oldest first, ending at `monday`. */
function recentWeeklyReleases(dataset: Dataset, monday: string, rule: UnpaidRule): number[] {
  const releases: number[] = [];
  for (let index = RECENT_WEEKS - 1; index >= 0; index--) {
    const weekStart = addDays(monday, -7 * index);
    const regularTrips = dataset.rows.filter((trip: Trip) => trip.weekStart === weekStart && !trip.isSpecialEvent);
    if (regularTrips.length) releases.push(agg(regularTrips, rule).released);
  }
  return releases;
}

/** How the usual-week comparison reads in words. */
function weekVersusUsual(released: number, usual: number): string {
  if (!usual) return 'not comparable with a usual week yet';
  const ratio = released / usual;
  if (ratio >= 1.1) return 'above the usual week';
  if (ratio >= 0.9) return 'in line with the usual week';
  if (ratio >= 0.75) return 'softer than the usual week';
  return 'well below the usual week';
}

interface SpendingDrivers { tripCount: number; membersPerTrip: number; amountPerMember: number }

/**
 * Splits the change in released money into three parts that add up exactly:
 * more or fewer trips, more or fewer members per trip, and more or less released per member.
 */
export function spendingDrivers(previous: Agg, current: Agg): SpendingDrivers | null {
  if (!previous.trips || !previous.att) return null;
  const previousMembersPerTrip = previous.att / previous.trips, previousPerMember = previous.released / previous.att;
  const currentMembersPerTrip = safeShare(current.att, current.trips), currentPerMember = safeShare(current.released, current.att);
  return {
    tripCount: (current.trips - previous.trips) * previousMembersPerTrip * previousPerMember,
    membersPerTrip: current.trips * (currentMembersPerTrip - previousMembersPerTrip) * previousPerMember,
    amountPerMember: current.trips * currentMembersPerTrip * (currentPerMember - previousPerMember),
  };
}

const DRIVER_NAMES: Record<keyof SpendingDrivers, string> = {
  tripCount: 'the number of trips', membersPerTrip: 'members per trip', amountPerMember: 'the amount released per member',
};
const DRIVER_FALL_HINTS: Record<keyof SpendingDrivers, string> = {
  tripCount: 'worth checking whether campuses ran fewer services or fewer bookings were submitted',
  membersPerTrip: 'groups were smaller per vehicle',
  amountPerMember: 'usually a sign of more unpaid or partly paid trips',
};

function spendingSentence(previous: Agg, current: Agg): string {
  if (!previous.trips) return 'There were no regular trips last week, so there is nothing to compare this week with.';
  const change = current.released - previous.released;
  if (Math.abs(change) < 1) return 'Spending was flat on last week.';
  const drivers = spendingDrivers(previous, current);
  const direction = `${peso(Math.abs(change))} ${change < 0 ? 'down' : 'up'} on last week (${peso(previous.released)} → ${peso(current.released)})`;
  if (!drivers) return `Spending was ${direction}; last week had no members recorded, so the cause cannot be split.`;
  const ranked = (Object.keys(drivers) as (keyof SpendingDrivers)[]).sort((first, second) => Math.abs(drivers[second]) - Math.abs(drivers[first]));
  const [main, ...others] = ranked;
  const otherText = others.map(driver => `${DRIVER_NAMES[driver]} ${signedPeso(drivers[driver])}`).join(' and ');
  const hint = change < 0 && drivers[main] < 0 ? ` (${DRIVER_FALL_HINTS[main]})` : '';
  return `Spending was ${direction}. Mostly it is ${DRIVER_NAMES[main]}, ${signedPeso(drivers[main])}${hint}; ${otherText}.`;
}

function releasedByCampus(trips: Trip[]): Map<string, { released: number; trips: number }> {
  const byCampus = new Map<string, { released: number; trips: number }>();
  for (const trip of trips) {
    const totalSoFar = byCampus.get(trip.campus) ?? { released: 0, trips: 0 };
    byCampus.set(trip.campus, { released: totalSoFar.released + trip.releasedAmount, trips: totalSoFar.trips + 1 });
  }
  return byCampus;
}

/** The campuses that moved the most week on week, and any that went quiet. */
function campusMoverSentences(previousTrips: Trip[], currentTrips: Trip[]): string[] {
  const before = releasedByCampus(previousTrips), after = releasedByCampus(currentTrips);
  const moves = [...new Set([...before.keys(), ...after.keys()])].map(campus => {
    const was = before.get(campus) ?? { released: 0, trips: 0 }, now = after.get(campus) ?? { released: 0, trips: 0 };
    return { campus, change: now.released - was.released, was, now };
  });
  const describe = (move: (typeof moves)[number]) => `${move.campus} ${signedPeso(move.change)} (${move.was.trips}→${move.now.trips} trips)`;
  const biggestFall = moves.filter(move => move.change < 0).sort((first, second) => first.change - second.change)[0];
  const biggestRise = moves.filter(move => move.change > 0).sort((first, second) => second.change - first.change)[0];
  const sentences: string[] = [];
  const movers = [biggestFall && `biggest fall ${describe(biggestFall)}`, biggestRise && `biggest rise ${describe(biggestRise)}`].filter(Boolean);
  if (movers.length) sentences.push(`By campus: ${movers.join('; ')}.`);
  const wentQuiet = moves.filter(move => move.was.trips && !move.now.trips).map(move => `${move.campus} (${tripsText(move.was.trips)} last week)`);
  if (wentQuiet.length) sentences.push(`No trips this week from ${wentQuiet.join(', ')}.`);
  return sentences;
}

/** Direction and steadiness of weekly spending over the recent weeks. */
function trendSentence(weeklyReleases: number[]): string | null {
  if (weeklyReleases.length < MIN_WEEKS_FOR_TREND) return null;
  const count = weeklyReleases.length;
  const average = weeklyReleases.reduce((sum, value) => sum + value, 0) / count;
  if (!average) return null;
  const meanIndex = (count - 1) / 2;
  const slope = weeklyReleases.reduce((sum, value, index) => sum + (index - meanIndex) * (value - average), 0)
    / weeklyReleases.reduce((sum, _value, index) => sum + (index - meanIndex) ** 2, 0);
  const weeklyChange = slope / average;
  const spread = Math.sqrt(weeklyReleases.reduce((sum, value) => sum + (value - average) ** 2, 0) / count) / average;
  const direction = Math.abs(weeklyChange) < TREND_IS_FLAT_BELOW ? 'flat'
    : weeklyChange > 0 ? `rising by about ${percentText(weeklyChange)} a week` : `falling by about ${percentText(-weeklyChange)} a week`;
  const steadiness = spread > SPENDING_IS_UNEVEN_ABOVE ? `uneven (swinging about ${percentText(spread)} around the ${peso(average)} average)` : `steady (within about ${percentText(spread)} of the ${peso(average)} average)`;
  return `Over the last ${count} regular weeks spending is ${direction} and ${steadiness}.`;
}

/** Unpaid and late shares compared with the year so far; only a clear gap is mentioned. */
function paymentSentences(current: Agg, yearToDate: Agg): string[] {
  if (!current.trips) return [];
  const sentences: string[] = [];
  const compare = (label: string, weekCount: number, yearCount: number, moreMeans: string, lessMeans: string) => {
    const weekShare = safeShare(weekCount, current.trips), yearShare = safeShare(yearCount, yearToDate.trips);
    if (weekShare - yearShare >= RATE_GAP_WORTH_NOTING) sentences.push(`${label} ${weekCount} of ${current.trips} trips (${percentText(weekShare)}) against ${percentText(yearShare)} for the year so far: ${moreMeans}.`);
    else if (yearShare - weekShare >= RATE_GAP_WORTH_NOTING) sentences.push(`${label} ${weekCount} of ${current.trips} trips (${percentText(weekShare)}) against ${percentText(yearShare)} for the year so far: ${lessMeans}.`);
  };
  compare('Unpaid:', current.unpaidN, yearToDate.unpaidN, 'more trips went unpaid than usual', 'fewer trips went unpaid than usual');
  compare('Late check-ins:', current.late, yearToDate.late, 'punctuality is worse than usual', 'punctuality is better than usual');
  return sentences;
}

/** A range for next week from the median of the recent weeks; a statistical guide, not a promise. */
function outlookSentence(weeklyReleases: number[], thisWeekReleased: number): string | null {
  if (weeklyReleases.length < MIN_WEEKS_FOR_TREND) return null;
  const centre = median(weeklyReleases);
  if (!centre) return null;
  const spread = Math.max(median(weeklyReleases.map(value => Math.abs(value - centre))) * ROBUST_SPREAD_FACTOR, centre * MIN_OUTLOOK_SPREAD);
  const lowest = Math.max(0, centre - spread), highest = centre + spread;
  const range = `If next week follows the recent pattern, expect roughly ${peso(lowest)}–${peso(highest)} released (the median of the last ${weeklyReleases.length} weeks with a typical spread; a guide, not a forecast).`;
  if (thisWeekReleased >= lowest && thisWeekReleased <= highest) return range;
  return `${range} This week sits ${thisWeekReleased < lowest ? 'below' : 'above'} that range, so treat it as a sign something changed rather than normal variation: confirm the cause before relying on the range.`;
}

export function buildInterpretation(input: InterpretationInput): Interpretation {
  const { ds, monday, rule, currentWeek, previousWeek, currentWeekTrips, previousWeekTrips, usualWeeklyRelease, yearToDate } = input;
  const weeklyReleases = recentWeeklyReleases(ds, monday, rule);
  const headline = `This week is ${weekVersusUsual(currentWeek.released, usualWeeklyRelease)}: ${peso(currentWeek.released)} released against a usual ~${peso(usualWeeklyRelease)}, from ${tripsText(currentWeek.trips)} and ${currentWeek.att.toLocaleString('en-US')} members.`;
  const points = [
    spendingSentence(previousWeek, currentWeek),
    ...campusMoverSentences(previousWeekTrips, currentWeekTrips),
    trendSentence(weeklyReleases),
    ...paymentSentences(currentWeek, yearToDate),
    outlookSentence(weeklyReleases, currentWeek.released),
  ].filter((point): point is string => Boolean(point));
  return { headline, points };
}
