import type { Agg, Period, RecordFilter, Trip, UnpaidRule } from './types';
import type { Dataset } from './dataset';
import { inPeriod, mLast } from './dataset';
import { MON, addDays, mondayIndex, wkLabel } from './format';

export const FLAG_LABEL: Record<string, string> = {
  paid: 'Released', zero: 'Nothing released', over: 'Released above subsidy',
  late: 'Late remark', small: 'Under 10 members', short: 'Released below subsidy',
  lateunpaid: 'Late and nothing released', novoucher: 'Released without a voucher', absent: 'Absent: on time, 0% released', partial: 'Partly released: on time, below 50%', notclaimed: 'Not claimed (late, absent or partly released)',
};

export function matchFilter(t: Trip, f: RecordFilter): boolean {
  if (f.leader != null && t.driverName !== f.leader) return false;
  if (f.campus && t.campus !== f.campus) return false;
  if (f.vehicle && t.vehicle !== f.vehicle) return false;
  if (f.service && t.serviceCode !== f.service) return false;
  switch (f.flag) {
    case 'paid': return t.releasedAmount > 0;
    case 'zero': return !t.releasedAmount;
    case 'over': return t.releasedAmount > t.subsidyAmount;
    case 'short': return t.releasedAmount < t.subsidyAmount;
    case 'late': return t.lateMinutes != null;
    case 'novoucher': return t.releasedAmount > 0 && !t.voucherCode;
    case 'lateunpaid': return tierOf(t) === 'late';
    case 'small': return t.memberCount < 10;
    case 'absent': return tierOf(t) === 'absent';
    case 'partial': return tierOf(t) === 'partial';
    case 'notclaimed': return tierOf(t) !== null;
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
export const remarkCountOf = (t: Trip) => Object.values(t.roleRemarks).filter(Boolean).length + (t.remarks ? 1 : 0);

export const entitledOf = (t: Trip) => t.subsidyAmount * 0.5;
export const shortfallOf = (t: Trip) => Math.max(entitledOf(t) - t.releasedAmount, 0);

/** Each trip is in at most one tier: late (a LATE remark and nothing released), absent (on time, 0% released), partly released (below 50%). A late trip that was paid is not a shortfall, so it follows the on-time rules. */
export const tierOf = (t: Trip): Tier | null => {
  if (t.lateMinutes != null && t.releasedAmount === 0) return 'late';
  if (t.releasedAmount === 0) return 'absent';
  return shortfallOf(t) > 0.5 ? 'partial' : null;
};

/** Peso not claimed by tier; the tier's trips are exactly the ones matchFilter returns for that flag. */
export const notClaimedOf = (t: Trip): { late: number; absent: number; partial: number } => {
  const r = { late: 0, absent: 0, partial: 0 }, k = tierOf(t);
  if (k) r[k] = shortfallOf(t);
  return r;
};

export interface Scope { campus: string; service: string }
export const inScope = (t: Pick<Trip, 'campus' | 'serviceCode'>, s: Scope) =>
  (s.campus === 'All' || t.campus === s.campus) && (s.service === 'All' || t.serviceCode === s.service);

/** Records in a period within the campus/service scope; null for a missing previous period. */
export const base = (ds: Dataset, p: Period | null, s: Scope): Trip[] | null =>
  p === null ? null : ds.rows.filter(t => inPeriod(t, p) && inScope(t, s));

export function agg(l: Trip[], rule: UnpaidRule): Agg {
  const a: Agg = { trips: l.length, att: 0, requested: 0, released: 0, paidN: 0, unpaidN: 0, unpaidAmt: 0, late: 0, small: 0, leaders: 0,
    voucherGaps: 0, voucherGapAmt: 0, reimbursed: 0, notClaimed: 0, notClaimedLate: 0, notClaimedShort: 0, notClaimedAbsent: 0, notClaimedPartial: 0 };
  const leaderNames = new Set<string>();
  for (const t of l) {
    a.att += t.memberCount; a.requested += t.subsidyAmount; a.released += t.releasedAmount;
    if (t.releasedAmount) a.paidN++;
    if (rule === 'short' ? t.releasedAmount < t.subsidyAmount : !t.releasedAmount) {
      a.unpaidN++;
      a.unpaidAmt += rule === 'short' ? t.subsidyAmount - t.releasedAmount : t.subsidyAmount;
    }
    const n = notClaimedOf(t);
    a.notClaimedLate += n.late; a.notClaimedAbsent += n.absent; a.notClaimedPartial += n.partial;
    if (t.releasedAmount > 0 && !t.voucherCode) { a.voucherGaps++; a.voucherGapAmt += t.releasedAmount; }
    if (t.lateMinutes != null) a.late++;
    if (t.memberCount < 10) a.small++;
    leaderNames.add(t.driverName);
  }
  a.leaders = leaderNames.size;
  a.notClaimedShort = a.notClaimedAbsent + a.notClaimedPartial;
  a.notClaimed = a.notClaimedLate + a.notClaimedShort;
  a.reimbursed = a.released; // what leaders actually received; reimbursed + notClaimed = entitled under the rule
  return a;
}

export type Tone = 'good' | 'warn' | 'bad';
export const tone = (r: number): Tone => (r >= 90 ? 'good' : r >= 75 ? 'warn' : 'bad');
export const gapTone = (s: number): Tone => (s <= 10 ? 'good' : s <= 25 ? 'warn' : 'bad');
export const trend = (c: number, p: number | null | undefined, bad?: boolean): Tone | 'flat' =>
  p == null || c === p ? 'flat' : (c > p) !== !!bad ? 'good' : 'bad';
export const payRate = (a: Agg) => (a.trips ? (a.paidN / a.trips) * 100 : 0);
export const gapRate = (a: Agg) => (a.requested ? (a.unpaidAmt / a.requested) * 100 : 0);

/** Week-over-week and month-to-date-over-month comparison, anchored on the latest date in the period. */
export interface Comparison {
  W: [Trip[], Trip[]];
  M: [Trip[], Trip[] | null];
  w: [Agg, Agg];
  m: [Agg, Agg | null];
  wl: string; ml: string;
}

export function compare(ds: Dataset, period: Period, s: Scope, rule: UnpaidRule): Comparison {
  const pr = ds.rows.filter(t => inPeriod(t, period));
  const ad = pr.reduce((a, t) => (t.date > a ? t.date : a), '') || ds.dmax;
  const wk = addDays(ad, -mondayIndex(ad)), pw = addDays(wk, -7);
  const mi = +ad.slice(5, 7) - 1, day = +ad.slice(8), full = day === mLast(ds, mi);
  const F = ds.rows.filter(t => inScope(t, s));
  const W: [Trip[], Trip[]] = [F.filter(t => t.weekStart === wk), F.filter(t => t.weekStart === pw)];
  const M: [Trip[], Trip[] | null] = [
    F.filter(t => t.monthIndex === mi && +t.date.slice(8) <= day),
    mi > ds.M0 ? F.filter(t => t.monthIndex === mi - 1 && (full || +t.date.slice(8) <= day)) : null,
  ];
  const prevMon = mi > ds.M0 ? MON[mi - 1] : '–';
  return {
    W, M,
    w: [agg(W[0], rule), agg(W[1], rule)],
    m: [agg(M[0], rule), M[1] && agg(M[1], rule)],
    wl: wkLabel(wk) + ' vs ' + wkLabel(pw),
    ml: full ? MON[mi] + ' vs ' + prevMon + ' ' + ds.year : '1–' + day + ' ' + MON[mi] + ' vs 1–' + day + ' ' + prevMon,
  };
}

/** One week in the standard three-week WoW view. */
export interface WeekSlot { weekStart: string; a: Agg; prev: Agg }

/**
 * The standard WoW coverage: the last `n` weeks (default 3) ending with the week of the latest record
 * in the chosen period, each with the week before it for comparison.
 */
export function weeklyWindow(ds: Dataset, period: Period, s: Scope, rule: UnpaidRule, n = 3): WeekSlot[] {
  const pr = ds.rows.filter(t => inPeriod(t, period));
  const ad = pr.reduce((a, t) => (t.date > a ? t.date : a), '') || ds.dmax;
  const last = addDays(ad, -mondayIndex(ad));
  const F = ds.rows.filter(t => inScope(t, s));
  const at = (w: string) => agg(F.filter(t => t.weekStart === w), rule);
  return Array.from({ length: n }, (_, i) => {
    const w = addDays(last, -7 * (n - 1 - i));
    return { weekStart: w, a: at(w), prev: at(addDays(w, -7)) };
  });
}

export interface LeaderStat { name: string; trips: number; released: number; last: string; rows: Trip[]; campus: string }

export function leaderStats(l: Trip[]): LeaderStat[] {
  const m = new Map<string, { name: string; trips: number; released: number; last: string; rows: Trip[]; cc: Record<string, number> }>();
  for (const t of l) {
    let e = m.get(t.driverName);
    if (!e) { e = { name: t.driverName, trips: 0, released: 0, last: t.timestamp, rows: [], cc: {} }; m.set(t.driverName, e); }
    e.trips++; e.released += t.releasedAmount; e.rows.push(t);
    e.cc[t.campus] = (e.cc[t.campus] ?? 0) + 1;
    if (t.timestamp > e.last) e.last = t.timestamp;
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

export const sumMembers = (tripRecords: Trip[]) => tripRecords.reduce((total, t) => total + t.memberCount, 0);

/** Booking approvals in a period and scope. Approved = the records; pending/rejected come from ds.approvals. */
export interface ApprovalCounts { approved: number; pending: number; rejected: number; submitted: number; rate: number; known: boolean }
export function approvalCounts(ds: Dataset, p: Period, s: Scope): ApprovalCounts {
  const approved = ds.rows.filter(t => inPeriod(t, p) && inScope(t, s)).length;
  const q = ds.approvals ? ds.approvals.filter(x => inPeriod(x, p) && inScope(x, s)) : [];
  const pending = q.filter(x => x.status === 'pending').length;
  const rejected = q.filter(x => x.status === 'rejected').length;
  const submitted = approved + pending + rejected;
  return { approved, pending, rejected, submitted, rate: submitted ? (approved / submitted) * 100 : 0, known: ds.approvals != null };
}
