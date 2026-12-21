import * as XLSX from 'xlsx';
import { logExport } from './api';
import type { ApiRecord, RoleRemark, Trip, UnpaidRule } from './types';
import { agg, inScope, type Scope } from './metrics';
import type { Dataset } from './dataset';
import { inPeriod } from './dataset';
import { addDays, dateLabel, mondayIndex, timeLabel, wkLabel } from './format';
import type { Period } from './types';

/** Column headers of the portal's "Cashier Report …xlsx", in order. */
export const EXPORT_COLUMNS = [
  'Leader Name', 'Origin', 'Campus', 'Service Schedule', 'Date & Time Arrived',
  'Vehicle Type', 'Number of Members', 'Subsidy Amount', 'Amount Released', 'Remarks',
] as const;

/** Name of the remarks column in exports made by release 1.24.2 and later. */
export const SYSTEM_REMARKS_COLUMN = 'System Remarks';

const MONTHS: Record<string, number> = {
  january: 1, february: 2, march: 3, april: 4, may: 5, june: 6, july: 7,
  august: 8, september: 9, october: 10, november: 11, december: 12,
};

/** "November 15, 2026 09:40 AM" → "2026-11-15T09:40" */
export function parseArrival(text: string): string {
  const match = /^([A-Za-z]+) (\d{1,2}), (\d{4}) (\d{1,2}):(\d{2}) ?([AP]M)$/i.exec(text.trim());
  if (!match) throw new Error(`Unrecognised arrival date "${text}"`);
  const mon = MONTHS[match[1].toLowerCase()];
  if (!mon) throw new Error(`Unrecognised month in "${text}"`);
  let hour = +match[4] % 12;
  if (match[6].toUpperCase() === 'PM') hour += 12;
  const twoDigits = (value: number) => String(value).padStart(2, '0');
  return `${match[3]}-${twoDigits(mon)}-${twoDigits(+match[2])}T${twoDigits(hour)}:${match[5]}`;
}

const str = (value: unknown) => (value == null ? '' : String(value).trim());
const int = (value: unknown) => Math.trunc(Number(value) || 0);

/** Parse a cashier export uploaded by the user. Throws with a readable message if the layout changed. */
export async function parseCashierExport(file: File): Promise<ApiRecord[]> {
  const workbook = XLSX.read(await file.arrayBuffer(), { type: 'array' });
  const sheet = workbook.Sheets[workbook.SheetNames[0]];
  const rows = XLSX.utils.sheet_to_json<unknown[]>(sheet, { header: 1, raw: true, defval: null });
  const header = (rows[0] ?? []).map(str);
  // Release 1.24.2 renamed the last column to "System Remarks" and added one column per role after it; older files still open.
  const bad = EXPORT_COLUMNS.some((column, index) => header[index] !== column && !(column === 'Remarks' && header[index] === SYSTEM_REMARKS_COLUMN));
  if (bad) throw new Error(`Unexpected columns. Expected: ${EXPORT_COLUMNS.join(', ')}. Got: ${header.join(', ')}`);
  return rows.slice(1).filter(row => row.some(value => value != null && value !== '')).map(row => {
    const parts = str(row[3]).split('|');
    return {
      leader_name: str(row[0]),
      origin: str(row[1]),
      campus: str(row[2]).replace(/^Campus /, ''),
      service_day: (parts[1] ?? '').trim(),
      service_time: (parts[2] ?? '').trim(),
      arrived_at: parseArrival(str(row[4])),
      vehicle_type: str(row[5]),
      members: int(row[6]),
      subsidy_amount: int(row[7]),
      amount_released: int(row[8]),
      remarks: str(row[9]),
    };
  });
}

/**
 * Three week-over-week comparisons ending at the latest week in the selected period:
 * W0 vs W-1, W-1 vs W-2, W-2 vs W-3 — overall, then per campus (when all campuses are selected).
 */
export function wowRows(dataset: Dataset, period: Period, scope: Scope, rule: UnpaidRule) {
  const periodTrips = dataset.rows.filter(trip => inPeriod(trip, period));
  const latestDate = periodTrips.reduce((latest, trip) => (trip.date > latest ? trip.date : latest), '') || dataset.dmax;
  const anchor = addDays(latestDate, -mondayIndex(latestDate));
  const wks = [0, 1, 2, 3].map(index => addDays(anchor, -7 * index));
  const percentChange = (first: number, second: number) => (second ? Math.round(((first - second) / second) * 1000) / 10 : null);
  const block = (label: string, pred: (trip: Trip) => boolean) => wks.slice(0, 3).map((week, index) => {
    const pick = (weekStart: string) => agg(dataset.rows.filter(trip => inScope(trip, scope) && pred(trip) && trip.weekStart === weekStart), rule);
    const totals = pick(week), previousTotals = pick(wks[index + 1]);
    return {
      Scope: label, Week: wkLabel(week), 'Compared with': wkLabel(wks[index + 1]),
      Trips: totals.trips, 'Trips prev': previousTotals.trips, 'Trips WoW %': percentChange(totals.trips, previousTotals.trips),
      Attendees: totals.att, 'Attendees prev': previousTotals.att, 'Attendees WoW %': percentChange(totals.att, previousTotals.att),
      Leaders: totals.leaders, 'Leaders prev': previousTotals.leaders, 'Leaders WoW %': percentChange(totals.leaders, previousTotals.leaders),
      'Amount released': totals.released, 'Released prev': previousTotals.released, 'Released WoW %': percentChange(totals.released, previousTotals.released),
      'Unpaid subsidy': totals.unpaidAmt, 'Unpaid prev': previousTotals.unpaidAmt, 'Unpaid WoW %': percentChange(totals.unpaidAmt, previousTotals.unpaidAmt),
    };
  });
  return [
    ...block(scope.campus === 'All' ? 'All campuses' : 'Campus ' + scope.campus, () => true),
    ...(scope.campus === 'All' ? dataset.campuses.flatMap(campus => block('Campus ' + campus, trip => trip.campus === campus)) : []),
  ];
}

/** One role's remark for a spreadsheet cell: the text, then who wrote it. Empty when that role left none. */
/** Only the remark itself: the sheet does not name who wrote it, so no account name or email leaves the app. */
const roleRemarkCell = (remark: RoleRemark | null) => (remark ? remark.text : '');

/** Build and download an .xlsx: records, by-campus summary, and the last 3 weeks' WoW comparisons. */
export function downloadXlsx(trips: Trip[], dataset: Dataset, period: Period, scope: Scope, rule: UnpaidRule, filename: string) {
  const campuses = dataset.campuses;
  const workbook = XLSX.utils.book_new();
  const tripsSheet = XLSX.utils.json_to_sheet(trips.map(trip => ({
    Leader: trip.driverName, 'Date arrived': dateLabel(trip.date), Time: timeLabel(trip.timestamp), Origin: trip.origin,
    Campus: 'Campus ' + trip.campus, Service: trip.serviceDay + ' ' + trip.serviceTime, Vehicle: trip.vehicle, Members: trip.memberCount,
    'Subsidy amount': trip.subsidyAmount, 'Amount released': trip.releasedAmount, 'System remarks': trip.remarks,
    'Pastor remarks': roleRemarkCell(trip.roleRemarks.PTR), 'Cashier remarks': roleRemarkCell(trip.roleRemarks.FI), 'Accounting remarks': roleRemarkCell(trip.roleRemarks.ACNT),
  })));
  tripsSheet['!cols'] = [22, 14, 10, 28, 18, 18, 10, 9, 14, 15, 50, 40, 40, 40].map(wch => ({ wch }));
  XLSX.utils.book_append_sheet(workbook, tripsSheet, 'Cashier records');
  const camps = campuses.map(campus => {
    const totals = agg(trips.filter(trip => trip.campus === campus), rule);
    return { Campus: campus, Trips: totals.trips, Leaders: totals.leaders, Attendees: totals.att, 'Subsidy amount': totals.requested, 'Amount released': totals.released, 'Unpaid subsidy': totals.unpaidAmt };
  }).filter(row => row.Trips);
  const campusSheet = XLSX.utils.json_to_sheet(camps);
  campusSheet['!cols'] = [16, 8, 9, 10, 15, 16, 15].map(wch => ({ wch }));
  XLSX.utils.book_append_sheet(workbook, campusSheet, 'By campus');
  const weeklySheet = XLSX.utils.json_to_sheet(wowRows(dataset, period, scope, rule));
  weeklySheet['!cols'] = [16, 18, 18, ...Array(15).fill(12)].map(wch => ({ wch }));
  XLSX.utils.book_append_sheet(workbook, weeklySheet, 'WoW last 3 weeks');
  XLSX.writeFile(workbook, filename);
  // The file is made in the browser, so the portal is told for the audit log. A failed note never blocks the download.
  logExport(filename, trips.length).catch(() => undefined);
}
