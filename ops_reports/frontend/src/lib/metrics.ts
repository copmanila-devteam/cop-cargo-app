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
  const r = { late: 0, absent: 0, partial: 0 }, key = tierOf(trip);
  if (key) r[key] = shortfallOf(trip);
  return r;
};

export interface Scope { campus: string; service: string }
export const inScope = (t: Pick<Trip, 'campus' | 'serviceCode'>, s: Scope) =>
  (s.campus === 'All' || t.campus === s.campus) && (s.service === 'All' || t.serviceCode === s.service);

/** Records in a period within the campus/service scope; null for a missing previous period. */
export const base = (dataset: Dataset, p: Period | null, s: Scope): Trip[] | null =>
  p === null ? null : dataset.rows.filter(trip => inPeriod(trip, p) && inScope(trip, s));

export function agg(l: Trip[], rule: UnpaidRule): Agg {
  const totals: Agg = { trips: l.length, att: 0, requested: 0, released: 0, paidN: 0, unpaidN: 0, unpaidAmt: 0, late: 0, small: 0, leaders: 0,
    voucherGaps: 0, voucherGapAmt: 0, reimbursed: 0, notClaimed: 0, notClaimedLate: 0, notClaimedShort: 0, notClaimedAbsent: 0, notClaimedPartial: 0 };
  const leaderNames = new Set<string>();
  for (const trip of l) {
    totals.att += trip.memberCount; totals.requested += trip.subsidyAmount; totals.released += trip.releasedAmount;
    if (trip.releasedAmount) totals.paidN++;
    if (rule === 'short' ? trip.releasedAmount < trip.subsidyAmount : !trip.releasedAmount) {
      totals.unpaidN++;
      totals.unpaidAmt += rule === 'short' ? trip.subsidyAmount - trip.releasedAmount : trip.subsidyAmount;
    }
    const n = notClaimedOf(trip);
    totals.notClaimedLate += n.late; totals.notClaimedAbsent += n.absent; totals.notClaimedPartial += n.partial;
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
export const tone = (r: number): Tone => (r >= 90 ? 'good' : r >= 75 ? 'warn' : 'bad');
export const gapTone = (s: number): Tone => (s <= 10 ? 'good' : s <= 25 ? 'warn' : 'bad');
export const trend = (c: number, p: number | null | undefined, bad?: boolean): Tone | 'flat' =>
  p == null || c === p ? 'flat' : (c > p) !== !!bad ? 'good' : 'bad';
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

export function compare(dataset: Dataset, period: Period, s: Scope, rule: UnpaidRule): Comparison {
  const trips = dataset.rows.filter(trip => inPeriod(trip, period));
  const ad = trips.reduce((a, trip) => (trip.date > a ? trip.date : a), '') || dataset.dmax;
  const wk = addDays(ad, -mondayIndex(ad)), pw = addDays(wk, -7);
  const mi = +ad.slice(5, 7) - 1, day = +ad.slice(8), full = day === mLast(dataset, mi);
  const F = dataset.rows.filter(trip => inScope(trip, s));
  const W: [Trip[], Trip[]] = [F.filter(trip => trip.weekStart === wk), F.filter(trip => trip.weekStart === pw)];
  const M: [Trip[], Trip[] | null] = [
    F.filter(trip => trip.monthIndex === mi && +trip.date.slice(8) <= day),
    mi > dataset.M0 ? F.filter(trip => trip.monthIndex === mi - 1 && (full || +trip.date.slice(8) <= day)) : null,
  ];
  const prevMon = mi > dataset.M0 ? MON[mi - 1] : '–';
  return {
    W, M,
    w: [agg(W[0], rule), agg(W[1], rule)],
    m: [agg(M[0], rule), M[1] && agg(M[1], rule)],
    wl: wkLabel(wk) + ' vs ' + wkLabel(pw),
    ml: full ? MON[mi] + ' vs ' + prevMon + ' ' + dataset.year : '1–' + day + ' ' + MON[mi] + ' vs 1–' + day + ' ' + prevMon,
  };
}

/** One week in the standard three-week WoW view. */
export interface WeekSlot { weekStart: string; a: Agg; prev: Agg }

/**
 * The standard WoW coverage: the last `n` weeks (default 3) ending with the week of the latest record
 * in the chosen period, each with the week before it for comparison.
 */
export function weeklyWindow(dataset: Dataset, period: Period, s: Scope, rule: UnpaidRule, n = 3): WeekSlot[] {
  const trips = dataset.rows.filter(trip => inPeriod(trip, period));
  const ad = trips.reduce((a, trip) => (trip.date > a ? trip.date : a), '') || dataset.dmax;
  const last = addDays(ad, -mondayIndex(ad));
  const F = dataset.rows.filter(trip => inScope(trip, s));
  const at = (w: string) => agg(F.filter(trip => trip.weekStart === w), rule);
  return Array.from({ length: n }, (_, index) => {
    const w = addDays(last, -7 * (n - 1 - index));
    return { weekStart: w, a: at(w), prev: at(addDays(w, -7)) };
  });
}

export interface LeaderStat { name: string; trips: number; released: number; last: string; rows: Trip[]; campus: string }

export function leaderStats(l: Trip[]): LeaderStat[] {
  const m = new Map<string, { name: string; trips: number; released: number; last: string; rows: Trip[]; cc: Record<string, number> }>();
  for (const trip of l) {
    let leaderStat = m.get(trip.driverName);
    if (!leaderStat) { leaderStat = { name: trip.driverName, trips: 0, released: 0, last: trip.timestamp, rows: [], cc: {} }; m.set(trip.driverName, leaderStat); }
    leaderStat.trips++; leaderStat.released += trip.releasedAmount; leaderStat.rows.push(trip);
    leaderStat.cc[trip.campus] = (leaderStat.cc[trip.campus] ?? 0) + 1;
    if (trip.timestamp > leaderStat.last) leaderStat.last = trip.timestamp;
  }
  return [...m.values()].map(({ cc, ...x }) => {
    const cs = Object.keys(cc).sort((p, q) => cc[q] - cc[p]);
    return { ...x, campus: cs[0] + (cs.length > 1 ? ' +' + (cs.length - 1) : '') };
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
export function approvalCounts(dataset: Dataset, p: Period, s: Scope): ApprovalCounts {
  const approved = dataset.rows.filter(trip => inPeriod(trip, p) && inScope(trip, s)).length;
  const bookings = dataset.approvals ? dataset.approvals.filter(booking => inPeriod(booking, p) && inScope(booking, s)) : [];
  const pending = bookings.filter(booking => booking.status === 'pending').length;
  const rejected = bookings.filter(booking => booking.status === 'rejected').length;
  const submitted = approved + pending + rejected;
  return { approved, pending, rejected, submitted, rate: submitted ? (approved / submitted) * 100 : 0, known: dataset.approvals != null };
}
