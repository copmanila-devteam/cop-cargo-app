import type { ApiRecord, ApprovalItem, ApprovalRow, Period, Trip } from './types';
import { DOW, MON, addDays, dShort, mondayIndex, wkLabel } from './format';

export const isWeekly = (p: Period) => p[0] === 'w';

const LATE_RE = /LATE - (\d+) mins/;
const SPECIAL_EVENT_CAMPUS = 'Special Event';

export function toTrip(r: ApiRecord, index: number): Trip {
  const timestamp = r.arrived_at.slice(0, 16);
  const date = timestamp.slice(0, 10);
  const dayOfWeek = mondayIndex(date);
  const remarks = (r.remarks ?? '').trim();
  const lateMatch = LATE_RE.exec(remarks);
  const campus = r.campus.replace(/^Campus /, '');
  /** A trip tagged with an Event is special; so are trips booked under the "Special Event" campus, which older special events (e.g. Kong Hee) used before events were tagged. */
  const eventName = r.event || (campus === SPECIAL_EVENT_CAMPUS ? SPECIAL_EVENT_CAMPUS : '');
  return {
    id: index + 1,
    driverName: r.leader_name?.trim() || '(No name)',
    origin: r.origin,
    campus,
    serviceDay: r.service_day,
    serviceTime: r.service_time,
    serviceCode: r.service_day.slice(0, 3) + ' ' + r.service_time,
    timestamp, date, dayOfWeek,
    weekStart: addDays(date, -dayOfWeek),
    weekOfMonth: Math.floor((+date.slice(8) - 1) / 7),
    monthIndex: +timestamp.slice(5, 7) - 1,
    vehicle: r.vehicle_type,
    memberCount: Math.trunc(r.members),
    subsidyAmount: Math.trunc(r.subsidy_amount),
    releasedAmount: Math.trunc(r.amount_released),
    remarks,
    lateMinutes: lateMatch ? +lateMatch[1] : null,
    images: r.images ?? [],
    passengers: r.passengers ?? [],
    plate: r.plate_num ?? '',
    subsidyType: r.subsidy_type ?? '',
    roleRemarks: r.role_remarks ?? { PTR: null, FI: null, ACNT: null },
    eventName,
    isSpecialEvent: eventName !== '',
    seatsOffered: Math.trunc(r.capacity ?? 0),
    voucherCode: r.voucher ?? '',
    isCompleted: !!r.completed,
  };
}

/** Keys sorted by frequency, most common first. */
const byCount = <K extends keyof Trip>(trips: Trip[], key: K) => {
  const m = new Map<string, number>();
  for (const trip of trips) m.set(String(trip[key]), (m.get(String(trip[key])) ?? 0) + 1);
  return [...m.keys()].sort((first, second) => m.get(second)! - m.get(first)!);
};

export interface Dataset {
  rows: Trip[];
  /** Pending and rejected bookings; null when the data has no approval information (uploaded export). */
  approvals: ApprovalRow[] | null;
  exported: string;
  year: string;
  M0: number; M1: number;
  campuses: string[]; vehicles: string[]; services: string[];
  weeks: string[];          // Mondays, newest first
  dmin: string; dmax: string;
}

/**
 * Reports are scoped to ONE calendar year (month indexes are 0–11).
 * Records outside the newest year present are dropped.
 */
export function buildDataset(records: ApiRecord[], exported: string, approvals?: ApprovalItem[]): Dataset {
  let rows = records.map(toTrip).sort((trip, b) => (trip.timestamp < b.timestamp ? 1 : trip.timestamp > b.timestamp ? -1 : 0));
  const year = rows[0]?.timestamp.slice(0, 4) ?? String(new Date().getFullYear());
  rows = rows.filter(trip => trip.timestamp.startsWith(year)).map((trip, index) => ({ ...trip, id: index + 1 }));
  const mis = rows.map(trip => trip.monthIndex);
  const approvalRows: ApprovalRow[] | null = approvals
    ? approvals.filter(x => x.date.startsWith(year)).map(x => ({
      date: x.date, weekStart: addDays(x.date, -mondayIndex(x.date)), monthIndex: +x.date.slice(5, 7) - 1,
      campus: x.campus.replace(/^Campus /, ''), serviceCode: x.service_day.slice(0, 3) + ' ' + x.service_time, status: x.status,
    }))
    : null;
  return {
    rows, approvals: approvalRows, exported, year,
    M0: mis.length ? Math.min(...mis) : 0,
    M1: mis.length ? Math.max(...mis) : 0,
    campuses: byCount(rows, 'campus'),
    vehicles: byCount(rows, 'vehicle'),
    services: byCount(rows, 'serviceCode'),
    weeks: byCount(rows, 'weekStart').sort().reverse(),
    dmin: rows.reduce((a, trip) => (trip.date < a ? trip.date : a), '9'),
    dmax: rows.reduce((a, trip) => (trip.date > a ? trip.date : a), '0'),
  };
}

/* ---------- periods ---------- */

/** Monday of the calendar week that `today` falls in, in the viewer's local time. */
export function currentWeekMonday(today = new Date()): string {
  const todayLocal = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;
  return addDays(todayLocal, -mondayIndex(todayLocal));
}

/**
 * Weeks offered in the period selectors, newest first: every week with trips, plus the current week even before it has any.
 * A dataset for another year (an old export) keeps only its own weeks.
 */
export function selectableWeeks(ds: Dataset, today = new Date()): string[] {
  const currentMonday = currentWeekMonday(today);
  if (ds.year !== String(today.getFullYear())) return ds.weeks;
  // The current and previous weeks are always offered: the reports open on one of them (see openingPeriod).
  return [...new Set([...ds.weeks, currentMonday, addDays(currentMonday, -7)])].sort().reverse();
}

export const mStart = (dataset: Dataset, m: number) => dataset.year + '-' + String(m + 1).padStart(2, '0') + '-01';
export const mLast = (dataset: Dataset, m: number) => new Date(Date.UTC(+dataset.year, m + 1, 0)).getUTCDate();

export const pLabel = (dataset: Dataset, p: Period) =>
  p === 'all' ? MON[dataset.M0] + '–' + MON[dataset.M1] + ' ' + dataset.year
    : p[0] === 'm' ? MON[+p.slice(1)] + ' ' + dataset.year
      : wkLabel(p.slice(1));

export const inPeriod = (t: Pick<Trip, 'monthIndex' | 'weekStart'>, p: Period) =>
  p === 'all' || (p[0] === 'm' ? t.monthIndex === +p.slice(1) : t.weekStart === p.slice(1));

export const prevPeriod = (dataset: Dataset, p: Period): Period | null =>
  p === 'all' ? null
    : p[0] === 'm' ? (+p.slice(1) > dataset.M0 ? 'm' + (+p.slice(1) - 1) : null)
      : 'w' + addDays(p.slice(1), -7);

/** drill: the period a click on this bucket opens (month → its weeks, week → its days). */
export interface Bucket { label: string; test: (trip: Trip) => boolean; dr: { d0: string; d1: string }; drill?: Period }

/** Mondays of every week that overlaps month m. */
export function monthWeeks(dataset: Dataset, m: number): string[] {
  const f = mStart(dataset, m), me = f.slice(0, 8) + String(mLast(dataset, m)).padStart(2, '0');
  let w = addDays(f, -mondayIndex(f));
  const a: string[] = [];
  while (w <= me) { a.push(w); w = addDays(w, 7); }
  return a;
}

/** Chart / pivot columns: months for 'all', Monday weeks (clipped to the month) for a month, days for a week. */
export function buckets(dataset: Dataset, p: Period): Bucket[] {
  if (p === 'all') {
    const a: Bucket[] = [];
    for (let m = dataset.M0; m <= dataset.M1; m++) {
      a.push({ label: MON[m], drill: 'm' + m, test: trip => trip.monthIndex === m, dr: { d0: mStart(dataset, m), d1: mStart(dataset, m).slice(0, 8) + mLast(dataset, m) } });
    }
    return a;
  }
  if (p[0] === 'm') {
    const m = +p.slice(1), first = mStart(dataset, m), me = first.slice(0, 8) + String(mLast(dataset, m)).padStart(2, '0');
    return monthWeeks(dataset, m).map(w => {
      const s = w < first ? first : w, e0 = addDays(w, 6), event = e0 > me ? me : e0;
      return {
        label: (s.slice(5, 7) === event.slice(5, 7) ? s.slice(8, 10) : dShort(s)) + '–' + dShort(event),
        test: (trip: Trip) => trip.weekStart === w && trip.monthIndex === m,
        dr: { d0: s, d1: event },
        drill: 'w' + w,
      };
    });
  }
  return DOW.map((d, index) => {
    const day = addDays(p.slice(1), index);
    return { label: d + ' ' + dShort(day), test: trip => trip.date === day, dr: { d0: day, d1: day } };
  });
}
