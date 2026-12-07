import * as XLSX from 'xlsx';
import type { ApiRecord, Trip, UnpaidRule } from './types';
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

const MONTHS: Record<string, number> = {
  january: 1, february: 2, march: 3, april: 4, may: 5, june: 6, july: 7,
  august: 8, september: 9, october: 10, november: 11, december: 12,
};

/** "November 15, 2026 09:40 AM" → "2026-11-15T09:40" */
export function parseArrival(s: string): string {
  const m = /^([A-Za-z]+) (\d{1,2}), (\d{4}) (\d{1,2}):(\d{2}) ?([AP]M)$/i.exec(s.trim());
  if (!m) throw new Error(`Unrecognised arrival date "${s}"`);
  const mon = MONTHS[m[1].toLowerCase()];
  if (!mon) throw new Error(`Unrecognised month in "${s}"`);
  let h = +m[4] % 12;
  if (m[6].toUpperCase() === 'PM') h += 12;
  const p = (n: number) => String(n).padStart(2, '0');
  return `${m[3]}-${p(mon)}-${p(+m[2])}T${p(h)}:${m[5]}`;
}

const str = (v: unknown) => (v == null ? '' : String(v).trim());
const int = (v: unknown) => Math.trunc(Number(v) || 0);

/** Parse a cashier export uploaded by the user. Throws with a readable message if the layout changed. */
export async function parseCashierExport(file: File): Promise<ApiRecord[]> {
  const wb = XLSX.read(await file.arrayBuffer(), { type: 'array' });
  const ws = wb.Sheets[wb.SheetNames[0]];
  const rows = XLSX.utils.sheet_to_json<unknown[]>(ws, { header: 1, raw: true, defval: null });
  const header = (rows[0] ?? []).map(str);
  const bad = EXPORT_COLUMNS.some((c, i) => header[i] !== c);
  if (bad) throw new Error(`Unexpected columns. Expected: ${EXPORT_COLUMNS.join(', ')}. Got: ${header.join(', ')}`);
  return rows.slice(1).filter(r => r.some(v => v != null && v !== '')).map(r => {
    const parts = str(r[3]).split('|');
    return {
      leader_name: str(r[0]),
      origin: str(r[1]),
      campus: str(r[2]).replace(/^Campus /, ''),
      service_day: (parts[1] ?? '').trim(),
      service_time: (parts[2] ?? '').trim(),
      arrived_at: parseArrival(str(r[4])),
      vehicle_type: str(r[5]),
      members: int(r[6]),
      subsidy_amount: int(r[7]),
      amount_released: int(r[8]),
      remarks: str(r[9]),
    };
  });
}

/**
 * Three week-over-week comparisons ending at the latest week in the selected period:
 * W0 vs W-1, W-1 vs W-2, W-2 vs W-3 — overall, then per campus (when all campuses are selected).
 */
export function wowRows(ds: Dataset, period: Period, scope: Scope, rule: UnpaidRule) {
  const pr = ds.rows.filter(t => inPeriod(t, period));
  const ad = pr.reduce((a, t) => (t.date > a ? t.date : a), '') || ds.dmax;
  const anchor = addDays(ad, -mondayIndex(ad));
  const wks = [0, 1, 2, 3].map(i => addDays(anchor, -7 * i));
  const ch = (a: number, b: number) => (b ? Math.round(((a - b) / b) * 1000) / 10 : null);
  const block = (label: string, pred: (t: Trip) => boolean) => wks.slice(0, 3).map((w, i) => {
    const pick = (wk: string) => agg(ds.rows.filter(t => inScope(t, scope) && pred(t) && t.weekStart === wk), rule);
    const a = pick(w), b = pick(wks[i + 1]);
    return {
      Scope: label, Week: wkLabel(w), 'Compared with': wkLabel(wks[i + 1]),
      Trips: a.trips, 'Trips prev': b.trips, 'Trips WoW %': ch(a.trips, b.trips),
      Attendees: a.att, 'Attendees prev': b.att, 'Attendees WoW %': ch(a.att, b.att),
      Leaders: a.leaders, 'Leaders prev': b.leaders, 'Leaders WoW %': ch(a.leaders, b.leaders),
      'Amount released': a.released, 'Released prev': b.released, 'Released WoW %': ch(a.released, b.released),
      'Unpaid subsidy': a.unpaidAmt, 'Unpaid prev': b.unpaidAmt, 'Unpaid WoW %': ch(a.unpaidAmt, b.unpaidAmt),
    };
  });
  return [
    ...block(scope.campus === 'All' ? 'All campuses' : 'Campus ' + scope.campus, () => true),
    ...(scope.campus === 'All' ? ds.campuses.flatMap(c => block('Campus ' + c, t => t.campus === c)) : []),
  ];
}

/** Build and download an .xlsx: records, by-campus summary, and the last 3 weeks' WoW comparisons. */
export function downloadXlsx(l: Trip[], ds: Dataset, period: Period, scope: Scope, rule: UnpaidRule, filename: string) {
  const campuses = ds.campuses;
  const wb = XLSX.utils.book_new();
  const ws = XLSX.utils.json_to_sheet(l.map(t => ({
    Leader: t.driverName, 'Date arrived': dateLabel(t.date), Time: timeLabel(t.timestamp), Origin: t.origin,
    Campus: 'Campus ' + t.campus, Service: t.serviceDay + ' ' + t.serviceTime, Vehicle: t.vehicle, Members: t.memberCount,
    'Subsidy amount': t.subsidyAmount, 'Amount released': t.releasedAmount, Remarks: t.remarks,
  })));
  ws['!cols'] = [22, 14, 10, 28, 18, 18, 10, 9, 14, 15, 50].map(wch => ({ wch }));
  XLSX.utils.book_append_sheet(wb, ws, 'Cashier records');
  const camps = campuses.map(c => {
    const a = agg(l.filter(t => t.campus === c), rule);
    return { Campus: c, Trips: a.trips, Leaders: a.leaders, Attendees: a.att, 'Subsidy amount': a.requested, 'Amount released': a.released, 'Unpaid subsidy': a.unpaidAmt };
  }).filter(r => r.Trips);
  const s2 = XLSX.utils.json_to_sheet(camps);
  s2['!cols'] = [16, 8, 9, 10, 15, 16, 15].map(wch => ({ wch }));
  XLSX.utils.book_append_sheet(wb, s2, 'By campus');
  const s3 = XLSX.utils.json_to_sheet(wowRows(ds, period, scope, rule));
  s3['!cols'] = [16, 18, 18, ...Array(15).fill(12)].map(wch => ({ wch }));
  XLSX.utils.book_append_sheet(wb, s3, 'WoW last 3 weeks');
  XLSX.writeFile(wb, filename);
}
