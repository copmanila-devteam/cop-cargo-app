import type { ApiRecord, ApprovalItem, ApprovalRow, Period, Trip } from './types';
import { DOW, MON, addDays, dShort, mondayIndex, wkLabel } from './format';

export const isWeekly = (period: Period) => period[0] === 'w';

const LATE_RE = /LATE - (\d+) mins/;
const SPECIAL_EVENT_CAMPUS = 'Special Event';

export function toTrip(record: ApiRecord, index: number): Trip {
  const timestamp = record.arrived_at.slice(0, 16);
  const date = timestamp.slice(0, 10);
  const dayOfWeek = mondayIndex(date);
  const remarks = (record.remarks ?? '').trim();
  const lateMatch = LATE_RE.exec(remarks);
  const campus = record.campus.replace(/^Campus /, '');
  /** A trip tagged with an Event is special; so are trips booked under the "Special Event" campus, which older special events (e.g. Kong Hee) used before events were tagged. */
  const eventName = record.event || (campus === SPECIAL_EVENT_CAMPUS ? SPECIAL_EVENT_CAMPUS : '');
  return {
    id: index + 1,
    cashierId: record.cashier_id ?? 0,
    driverName: record.leader_name?.trim() || '(No name)',
    origin: record.origin,
    campus,
    serviceDay: record.service_day,
    serviceTime: record.service_time,
    serviceCode: record.service_day.slice(0, 3) + ' ' + record.service_time,
    timestamp, date, dayOfWeek,
    weekStart: addDays(date, -dayOfWeek),
    weekOfMonth: Math.floor((+date.slice(8) - 1) / 7),
    monthIndex: +timestamp.slice(5, 7) - 1,
    vehicle: record.vehicle_type,
    memberCount: Math.trunc(record.members),
    subsidyAmount: Math.trunc(record.subsidy_amount),
    releasedAmount: Math.trunc(record.amount_released),
    remarks,
    lateMinutes: lateMatch ? +lateMatch[1] : null,
    images: record.images ?? [],
    passengers: record.passengers ?? [],
    plate: record.plate_num ?? '',
    subsidyType: record.subsidy_type ?? '',
    roleRemarks: record.role_remarks ?? { PTR: null, FI: null, ACNT: null },
    eventName,
    isSpecialEvent: eventName !== '',
    seatsOffered: Math.trunc(record.capacity ?? 0),
    voucherCode: record.voucher ?? '',
    isCompleted: !!record.completed,
  };
}

/** Keys sorted by frequency, most common first. */
const byCount = <K extends keyof Trip>(trips: Trip[], key: K) => {
  const countByKey = new Map<string, number>();
  for (const trip of trips) countByKey.set(String(trip[key]), (countByKey.get(String(trip[key])) ?? 0) + 1);
  return [...countByKey.keys()].sort((first, second) => countByKey.get(second)! - countByKey.get(first)!);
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
  let rows = records.map(toTrip).sort((first, second) => (first.timestamp < second.timestamp ? 1 : first.timestamp > second.timestamp ? -1 : 0));
  const year = rows[0]?.timestamp.slice(0, 4) ?? String(new Date().getFullYear());
  rows = rows.filter(trip => trip.timestamp.startsWith(year)).map((trip, index) => ({ ...trip, id: index + 1 }));
  const mis = rows.map(trip => trip.monthIndex);
  const approvalRows: ApprovalRow[] | null = approvals
    ? approvals.filter(booking => booking.date.startsWith(year)).map(booking => ({
      date: booking.date, weekStart: addDays(booking.date, -mondayIndex(booking.date)), monthIndex: +booking.date.slice(5, 7) - 1,
      campus: booking.campus.replace(/^Campus /, ''), serviceCode: booking.service_day.slice(0, 3) + ' ' + booking.service_time, status: booking.status, leader: booking.leader ?? '',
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
    dmin: rows.reduce((earliest, trip) => (trip.date < earliest ? trip.date : earliest), '9'),
    dmax: rows.reduce((latest, trip) => (trip.date > latest ? trip.date : latest), '0'),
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
export function selectableWeeks(dataset: Dataset, today = new Date()): string[] {
  const currentMonday = currentWeekMonday(today);
  if (dataset.year !== String(today.getFullYear())) return dataset.weeks;
  // The current and previous weeks are always offered: the reports open on one of them (see openingPeriod).
  return [...new Set([...dataset.weeks, currentMonday, addDays(currentMonday, -7)])].sort().reverse();
}

export const mStart = (dataset: Dataset, monthIndex: number) => dataset.year + '-' + String(monthIndex + 1).padStart(2, '0') + '-01';
export const mLast = (dataset: Dataset, monthIndex: number) => new Date(Date.UTC(+dataset.year, monthIndex + 1, 0)).getUTCDate();

export const pLabel = (dataset: Dataset, period: Period) =>
  period === 'all' ? MON[dataset.M0] + '–' + MON[dataset.M1] + ' ' + dataset.year
    : period[0] === 'm' ? MON[+period.slice(1)] + ' ' + dataset.year
      : wkLabel(period.slice(1));

export const inPeriod = (item: Pick<Trip, 'monthIndex' | 'weekStart'>, period: Period) =>
  period === 'all' || (period[0] === 'm' ? item.monthIndex === +period.slice(1) : item.weekStart === period.slice(1));

export const prevPeriod = (dataset: Dataset, period: Period): Period | null =>
  period === 'all' ? null
    : period[0] === 'm' ? (+period.slice(1) > dataset.M0 ? 'm' + (+period.slice(1) - 1) : null)
      : 'w' + addDays(period.slice(1), -7);

/** drill: the period a click on this bucket opens (month → its weeks, week → its days). */
export interface Bucket { label: string; test: (trip: Trip) => boolean; dr: { d0: string; d1: string }; drill?: Period }

/** Mondays of every week that overlaps month m. */
export function monthWeeks(dataset: Dataset, monthIndex: number): string[] {
  const monthStart = mStart(dataset, monthIndex), monthEnd = monthStart.slice(0, 8) + String(mLast(dataset, monthIndex)).padStart(2, '0');
  let weekMonday = addDays(monthStart, -mondayIndex(monthStart));
  const mondays: string[] = [];
  while (weekMonday <= monthEnd) { mondays.push(weekMonday); weekMonday = addDays(weekMonday, 7); }
  return mondays;
}

/** Chart / pivot columns: months for 'all', Monday weeks (clipped to the month) for a month, days for a week. */
export function buckets(dataset: Dataset, period: Period): Bucket[] {
  if (period === 'all') {
    const monthBuckets: Bucket[] = [];
    for (let monthIndex = dataset.M0; monthIndex <= dataset.M1; monthIndex++) {
      monthBuckets.push({ label: MON[monthIndex], drill: 'm' + monthIndex, test: trip => trip.monthIndex === monthIndex, dr: { d0: mStart(dataset, monthIndex), d1: mStart(dataset, monthIndex).slice(0, 8) + mLast(dataset, monthIndex) } });
    }
    return monthBuckets;
  }
  if (period[0] === 'm') {
    const monthIndex = +period.slice(1), first = mStart(dataset, monthIndex), monthEnd = first.slice(0, 8) + String(mLast(dataset, monthIndex)).padStart(2, '0');
    return monthWeeks(dataset, monthIndex).map(weekMonday => {
      const shownStart = weekMonday < first ? first : weekMonday, weekSunday = addDays(weekMonday, 6), shownEnd = weekSunday > monthEnd ? monthEnd : weekSunday;
      return {
        label: (shownStart.slice(5, 7) === shownEnd.slice(5, 7) ? shownStart.slice(8, 10) : dShort(shownStart)) + '–' + dShort(shownEnd),
        test: (trip: Trip) => trip.weekStart === weekMonday && trip.monthIndex === monthIndex,
        dr: { d0: shownStart, d1: shownEnd },
        drill: 'w' + weekMonday,
      };
    });
  }
  return DOW.map((weekdayName, index) => {
    const day = addDays(period.slice(1), index);
    return { label: weekdayName + ' ' + dShort(day), test: trip => trip.date === day, dr: { d0: day, d1: day } };
  });
}
