import type { ApiRecord, ApprovalItem, ApprovalRow, Period, Trip } from './types';
import { DOW, MON, addDays, dShort, mondayIndex, wkLabel } from './format';

export const isWeekly = (p: Period) => p[0] === 'w';

const LATE_RE = /LATE - (\d+) mins/;
const SPECIAL_EVENT_CAMPUS = 'Special Event';

export function toTrip(r: ApiRecord, i: number): Trip {
  const timestamp = r.arrived_at.slice(0, 16);
  const date = timestamp.slice(0, 10);
  const dayOfWeek = mondayIndex(date);
  const remarks = (r.remarks ?? '').trim();
  const lateMatch = LATE_RE.exec(remarks);
  const campus = r.campus.replace(/^Campus /, '');
  /** A trip tagged with an Event is special; so are trips booked under the "Special Event" campus, which older special events (e.g. Kong Hee) used before events were tagged. */
  const eventName = r.event || (campus === SPECIAL_EVENT_CAMPUS ? SPECIAL_EVENT_CAMPUS : '');
  return {
    id: i + 1,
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
const byCount = <K extends keyof Trip>(l: Trip[], k: K) => {
  const m = new Map<string, number>();
  for (const t of l) m.set(String(t[k]), (m.get(String(t[k])) ?? 0) + 1);
  return [...m.keys()].sort((a, b) => m.get(b)! - m.get(a)!);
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
  let rows = records.map(toTrip).sort((a, b) => (a.timestamp < b.timestamp ? 1 : a.timestamp > b.timestamp ? -1 : 0));
  const year = rows[0]?.timestamp.slice(0, 4) ?? String(new Date().getFullYear());
  rows = rows.filter(t => t.timestamp.startsWith(year)).map((t, i) => ({ ...t, id: i + 1 }));
  const mis = rows.map(t => t.monthIndex);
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
    dmin: rows.reduce((a, t) => (t.date < a ? t.date : a), '9'),
    dmax: rows.reduce((a, t) => (t.date > a ? t.date : a), '0'),
  };
}

/* ---------- periods ---------- */

export const mStart = (ds: Dataset, m: number) => ds.year + '-' + String(m + 1).padStart(2, '0') + '-01';
export const mLast = (ds: Dataset, m: number) => new Date(Date.UTC(+ds.year, m + 1, 0)).getUTCDate();

export const pLabel = (ds: Dataset, p: Period) =>
  p === 'all' ? MON[ds.M0] + '–' + MON[ds.M1] + ' ' + ds.year
    : p[0] === 'm' ? MON[+p.slice(1)] + ' ' + ds.year
      : wkLabel(p.slice(1));

export const inPeriod = (t: Pick<Trip, 'monthIndex' | 'weekStart'>, p: Period) =>
  p === 'all' || (p[0] === 'm' ? t.monthIndex === +p.slice(1) : t.weekStart === p.slice(1));

export const prevPeriod = (ds: Dataset, p: Period): Period | null =>
  p === 'all' ? null
    : p[0] === 'm' ? (+p.slice(1) > ds.M0 ? 'm' + (+p.slice(1) - 1) : null)
      : 'w' + addDays(p.slice(1), -7);

/** drill: the period a click on this bucket opens (month → its weeks, week → its days). */
export interface Bucket { label: string; test: (t: Trip) => boolean; dr: { d0: string; d1: string }; drill?: Period }

/** Mondays of every week that overlaps month m. */
export function monthWeeks(ds: Dataset, m: number): string[] {
  const f = mStart(ds, m), me = f.slice(0, 8) + String(mLast(ds, m)).padStart(2, '0');
  let w = addDays(f, -mondayIndex(f));
  const a: string[] = [];
  while (w <= me) { a.push(w); w = addDays(w, 7); }
  return a;
}

/** Chart / pivot columns: months for 'all', Monday weeks (clipped to the month) for a month, days for a week. */
export function buckets(ds: Dataset, p: Period): Bucket[] {
  if (p === 'all') {
    const a: Bucket[] = [];
    for (let m = ds.M0; m <= ds.M1; m++) {
      a.push({ label: MON[m], drill: 'm' + m, test: t => t.monthIndex === m, dr: { d0: mStart(ds, m), d1: mStart(ds, m).slice(0, 8) + mLast(ds, m) } });
    }
    return a;
  }
  if (p[0] === 'm') {
    const m = +p.slice(1), first = mStart(ds, m), me = first.slice(0, 8) + String(mLast(ds, m)).padStart(2, '0');
    return monthWeeks(ds, m).map(w => {
      const s = w < first ? first : w, e0 = addDays(w, 6), e = e0 > me ? me : e0;
      return {
        label: (s.slice(5, 7) === e.slice(5, 7) ? s.slice(8, 10) : dShort(s)) + '–' + dShort(e),
        test: (t: Trip) => t.weekStart === w && t.monthIndex === m,
        dr: { d0: s, d1: e },
        drill: 'w' + w,
      };
    });
  }
  return DOW.map((d, i) => {
    const day = addDays(p.slice(1), i);
    return { label: d + ' ' + dShort(day), test: t => t.date === day, dr: { d0: day, d1: day } };
  });
}
