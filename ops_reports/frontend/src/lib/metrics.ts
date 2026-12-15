import type { Agg, Period, RecordFilter, Trip, UnpaidRule } from './types';
import type { Dataset } from './dataset';
import { inPeriod, mLast } from './dataset';
import { MON, addDays, mondayIndex, wkLabel } from './format';

export const FLAG_LABEL: Record<string, string> = {
  paid: 'Released', zero: 'Nothing released', over: 'Released above subsidy',
  late: 'Late remark', small: 'Under 10 members', short: 'Released below subsidy',
  lateunpaid: 'Late and nothing released', novoucher: 'Released without a voucher', absent: 'Absent: on time, 0% released', partial: 'Partly released: on time, below 50%', notclaimed: 'Not claimed (late, absent or partly released)',
};

export function matchFilter(trip: Trip, filter: RecordFilter): boolean {
  if (filter.leader != null && trip.driverName !== filter.leader) return false;
  if (filter.campus && trip.campus !== filter.campus) return false;
  if (filter.vehicle && trip.vehicle !== filter.vehicle) return false;
  if (filter.service && trip.serviceCode !== filter.service) return false;
  switch (filter.flag) {
    case 'paid': return trip.releasedAmount > 0;
    case 'zero': return !trip.releasedAmount;
    case 'over': return trip.releasedAmount > trip.subsidyAmount;
    case 'short': return trip.releasedAmount < trip.subsidyAmount;
    case 'late': return trip.lateMinutes != null;
    case 'novoucher': return trip.releasedAmount > 0 && !trip.voucherCode;
    case 'lateunpaid': return tierOf(trip) === 'late';
    case 'small': return trip.memberCount < 10;
    case 'absent': return tierOf(trip) === 'absent';
    case 'partial': return tierOf(trip) === 'partial';
    case 'notclaimed': return tierOf(trip) !== null;
  }
  return true;
}

/**
 * CarGo release rule (cashier/views.py): on time and enough registered members = 50% of the fare;
 * on time but fewer registered members than passengers = 30%; late with no valid reason = 0%;
 * absent = 0%. The fare is stored as the subsidy, so a trip is entitled to 50% of it and anything
 * below that is not claimed. Manual or rental amounts above 50% are never a shortfall.
 */
export type Tier = 'late' | 'absent' | 'partial';
/** How many remarks a record carries: one per role that left one (Pastor, Cashier, Accounting) plus the system remark. */
export const remarkCountOf = (trip: Trip) => Object.values(trip.roleRemarks).filter(Boolean).length + (trip.remarks ? 1 : 0);

export const entitledOf = (trip: Trip) => trip.subsidyAmount * 0.5;
export const shortfallOf = (trip: Trip) => Math.max(entitledOf(trip) - trip.releasedAmount, 0);

/** Each trip is in at most one tier: late (a LATE remark and nothing released), absent (on time, 0% released), partly released (below 50%). A late trip that was paid is not a shortfall, so it follows the on-time rules. */
export const tierOf = (trip: Trip): Tier | null => {
  if (trip.lateMinutes != null && trip.releasedAmount === 0) return 'late';
  if (trip.releasedAmount === 0) return 'absent';
  return shortfallOf(trip) > 0.5 ? 'partial' : null;
};

/** Peso not claimed by tier; the tier's trips are exactly the ones matchFilter returns for that flag. */
export const notClaimedOf = (trip: Trip): { late: number; absent: number; partial: number } => {
  const unclaimed = { late: 0, absent: 0, partial: 0 }, key = tierOf(trip);
  if (key) unclaimed[key] = shortfallOf(trip);
  return unclaimed;
};

export interface Scope { campus: string; service: string }
export const inScope = (item: Pick<Trip, 'campus' | 'serviceCode'>, scope: Scope) =>
  (scope.campus === 'All' || item.campus === scope.campus) && (scope.service === 'All' || item.serviceCode === scope.service);

/** Records in a period within the campus/service scope; null for a missing previous period. */
export const base = (dataset: Dataset, period: Period | null, scope: Scope): Trip[] | null =>
  period === null ? null : dataset.rows.filter(trip => inPeriod(trip, period) && inScope(trip, scope));

export function agg(trips: Trip[], rule: UnpaidRule): Agg {
  const totals: Agg = { trips: trips.length, att: 0, requested: 0, released: 0, paidN: 0, unpaidN: 0, unpaidAmt: 0, late: 0, small: 0, leaders: 0,
    voucherGaps: 0, voucherGapAmt: 0, reimbursed: 0, notClaimed: 0, notClaimedLate: 0, notClaimedShort: 0, notClaimedAbsent: 0, notClaimedPartial: 0 };
  const leaderNames = new Set<string>();
  for (const trip of trips) {
    totals.att += trip.memberCount; totals.requested += trip.subsidyAmount; totals.released += trip.releasedAmount;
    if (trip.releasedAmount) totals.paidN++;
    if (rule === 'short' ? trip.releasedAmount < trip.subsidyAmount : !trip.releasedAmount) {
      totals.unpaidN++;
      totals.unpaidAmt += rule === 'short' ? trip.subsidyAmount - trip.releasedAmount : trip.subsidyAmount;
    }
    const unclaimed = notClaimedOf(trip);
    totals.notClaimedLate += unclaimed.late; totals.notClaimedAbsent += unclaimed.absent; totals.notClaimedPartial += unclaimed.partial;
    if (trip.releasedAmount > 0 && !trip.voucherCode) { totals.voucherGaps++; totals.voucherGapAmt += trip.releasedAmount; }
    if (trip.lateMinutes != null) totals.late++;
    if (trip.memberCount < 10) totals.small++;
    leaderNames.add(trip.driverName);
  }
  totals.leaders = leaderNames.size;
  totals.notClaimedShort = totals.notClaimedAbsent + totals.notClaimedPartial;
  totals.notClaimed = totals.notClaimedLate + totals.notClaimedShort;
  totals.reimbursed = totals.released; // what leaders actually received; reimbursed + notClaimed = entitled under the rule
  return totals;
}

export type Tone = 'good' | 'warn' | 'bad';
export const tone = (percent: number): Tone => (percent >= 90 ? 'good' : percent >= 75 ? 'warn' : 'bad');
export const gapTone = (gapPercent: number): Tone => (gapPercent <= 10 ? 'good' : gapPercent <= 25 ? 'warn' : 'bad');
export const trend = (current: number, previous: number | null | undefined, bad?: boolean): Tone | 'flat' =>
  previous == null || current === previous ? 'flat' : (current > previous) !== !!bad ? 'good' : 'bad';
export const payRate = (totals: Agg) => (totals.trips ? (totals.paidN / totals.trips) * 100 : 0);
export const gapRate = (totals: Agg) => (totals.requested ? (totals.unpaidAmt / totals.requested) * 100 : 0);

/** Week-over-week and month-to-date-over-month comparison, anchored on the latest date in the period. */
export interface Comparison {
  W: [Trip[], Trip[]];
  M: [Trip[], Trip[] | null];
  w: [Agg, Agg];
  m: [Agg, Agg | null];
  wl: string; ml: string;
}

export function compare(dataset: Dataset, period: Period, scope: Scope, rule: UnpaidRule): Comparison {
  const trips = dataset.rows.filter(trip => inPeriod(trip, period));
  const latestDate = trips.reduce((latest, trip) => (trip.date > latest ? trip.date : latest), '') || dataset.dmax;
  const latestWeek = addDays(latestDate, -mondayIndex(latestDate)), previousWeek = addDays(latestWeek, -7);
  const monthIndex = +latestDate.slice(5, 7) - 1, day = +latestDate.slice(8), full = day === mLast(dataset, monthIndex);
  const scopedTrips = dataset.rows.filter(trip => inScope(trip, scope));
  const weekPair: [Trip[], Trip[]] = [scopedTrips.filter(trip => trip.weekStart === latestWeek), scopedTrips.filter(trip => trip.weekStart === previousWeek)];
  const monthPair: [Trip[], Trip[] | null] = [
    scopedTrips.filter(trip => trip.monthIndex === monthIndex && +trip.date.slice(8) <= day),
    monthIndex > dataset.M0 ? scopedTrips.filter(trip => trip.monthIndex === monthIndex - 1 && (full || +trip.date.slice(8) <= day)) : null,
  ];
  const prevMon = monthIndex > dataset.M0 ? MON[monthIndex - 1] : '–';
  return {
    W: weekPair, M: monthPair,
    w: [agg(weekPair[0], rule), agg(weekPair[1], rule)],
    m: [agg(monthPair[0], rule), monthPair[1] && agg(monthPair[1], rule)],
    wl: wkLabel(latestWeek) + ' vs ' + wkLabel(previousWeek),
    ml: full ? MON[monthIndex] + ' vs ' + prevMon + ' ' + dataset.year : '1–' + day + ' ' + MON[monthIndex] + ' vs 1–' + day + ' ' + prevMon,
  };
}

/** One week in the standard three-week WoW view. */
export interface WeekSlot { weekStart: string; a: Agg; prev: Agg }

/**
 * The standard WoW coverage: the last `n` weeks (default 3) ending with the week of the latest record
 * in the chosen period, each with the week before it for comparison.
 */
export function weeklyWindow(dataset: Dataset, period: Period, scope: Scope, rule: UnpaidRule, weekCount = 3): WeekSlot[] {
  const trips = dataset.rows.filter(trip => inPeriod(trip, period));
  const latestDate = trips.reduce((latest, trip) => (trip.date > latest ? trip.date : latest), '') || dataset.dmax;
  const last = addDays(latestDate, -mondayIndex(latestDate));
  const scopedTrips = dataset.rows.filter(trip => inScope(trip, scope));
  const totalsForWeek = (weekStart: string) => agg(scopedTrips.filter(trip => trip.weekStart === weekStart), rule);
  return Array.from({ length: weekCount }, (_, index) => {
    const slotWeek = addDays(last, -7 * (weekCount - 1 - index));
    return { weekStart: slotWeek, a: totalsForWeek(slotWeek), prev: totalsForWeek(addDays(slotWeek, -7)) };
  });
}

export interface LeaderStat { name: string; trips: number; released: number; last: string; rows: Trip[]; campus: string }

export function leaderStats(trips: Trip[]): LeaderStat[] {
  const statsByLeader = new Map<string, { name: string; trips: number; released: number; last: string; rows: Trip[]; cc: Record<string, number> }>();
  for (const trip of trips) {
    let leaderStat = statsByLeader.get(trip.driverName);
    if (!leaderStat) { leaderStat = { name: trip.driverName, trips: 0, released: 0, last: trip.timestamp, rows: [], cc: {} }; statsByLeader.set(trip.driverName, leaderStat); }
    leaderStat.trips++; leaderStat.released += trip.releasedAmount; leaderStat.rows.push(trip);
    leaderStat.cc[trip.campus] = (leaderStat.cc[trip.campus] ?? 0) + 1;
    if (trip.timestamp > leaderStat.last) leaderStat.last = trip.timestamp;
  }
  return [...statsByLeader.values()].map(({ cc, ...leaderStats }) => {
    const campusesMostFirst = Object.keys(cc).sort((first, second) => cc[second] - cc[first]);
    return { ...leaderStats, campus: campusesMostFirst[0] + (campusesMostFirst.length > 1 ? ' +' + (campusesMostFirst.length - 1) : '') };
  });
}

/** Seats on the bookings that report a vehicle capacity: seats offered, seats filled (never above what was offered) and seats left empty. */
export function seatUse(trips: Trip[]) {
  const withSeats = trips.filter(trip => trip.seatsOffered > 0);
  const offered = withSeats.reduce((total, trip) => total + trip.seatsOffered, 0);
  const filled = withSeats.reduce((total, trip) => total + Math.min(trip.memberCount, trip.seatsOffered), 0);
  return { offered, filled, empty: offered - filled, rate: offered ? (filled / offered) * 100 : 0, known: offered > 0 };
}

export const sumMembers = (tripRecords: Trip[]) => tripRecords.reduce((total, trip) => total + trip.memberCount, 0);

/** Booking approvals in a period and scope. Approved = the records; pending/rejected come from ds.approvals. */
export interface ApprovalCounts { approved: number; pending: number; rejected: number; submitted: number; rate: number; known: boolean }
export function approvalCounts(dataset: Dataset, period: Period, scope: Scope): ApprovalCounts {
  const approved = dataset.rows.filter(trip => inPeriod(trip, period) && inScope(trip, scope)).length;
  const bookings = dataset.approvals ? dataset.approvals.filter(booking => inPeriod(booking, period) && inScope(booking, scope)) : [];
  const pending = bookings.filter(booking => booking.status === 'pending').length;
  const rejected = bookings.filter(booking => booking.status === 'rejected').length;
  const submitted = approved + pending + rejected;
  return { approved, pending, rejected, submitted, rate: submitted ? (approved / submitted) * 100 : 0, known: dataset.approvals != null };
}
