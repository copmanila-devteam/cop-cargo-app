/**
 * Builds the weekly management report email from the dataset.
 * Pure functions only (no React) so the wording and tables are easy to change and test.
 */
import { monthWeeks, type Dataset } from './dataset';
import { agg } from './metrics';
import { addDays, MON, num, pct, peso, utc } from './format';
import type { Agg, Insight, Trip, UnpaidRule } from './types';

export interface MailOptions { from: string; decisions: string; insights?: Insight[] }
export interface Mail { subject: string; body: string }

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

/** ISO week number of the week starting on `monday`. */
export function isoWeek(monday: string): number {
  const d = utc(addDays(monday, 3)), jan4 = utc(d.getUTCFullYear() + '-01-04');
  return 1 + Math.round(((d.getTime() - jan4.getTime()) / 864e5 - 3 + ((jan4.getUTCDay() + 6) % 7)) / 7);
}
/** "CW 48" for a week, "CW 44–48" for a month or the whole year: the ISO calendar weeks a period covers. */
export function calendarWeekLabel(ds: Dataset, period: string): string {
  const mondays = period === 'all' ? ds.weeks : period[0] === 'm' ? monthWeeks(ds, +period.slice(1)) : [period.slice(1)];
  if (!mondays.length) return '';
  const oldestMonday = [...mondays].sort()[0], newestMonday = [...mondays].sort().reverse()[0];
  const firstWeek = isoWeek(oldestMonday), lastWeek = isoWeek(newestMonday);
  return firstWeek === lastWeek ? `CW ${firstWeek}` : `CW ${firstWeek}–${lastWeek}`;
}
const dLong = (s: string) => `${MONTHS[+s.slice(5, 7) - 1]} ${+s.slice(8)}`;
const dShortMon = (s: string) => `${MON[+s.slice(5, 7) - 1]} ${+s.slice(8)}`;
/** "November 16 – 22, 2026" */
export function weekRange(monday: string): string {
  const end = addDays(monday, 6);
  return `${dLong(monday)} – ${monday.slice(5, 7) === end.slice(5, 7) ? +end.slice(8) : dLong(end)}, ${end.slice(0, 4)}`;
}
/** Mondays that have trips, newest first. */
export const reportWeeks = (ds: Dataset) => [...new Set(ds.rows.map((t: Trip) => t.weekStart))].sort().reverse();

export const escapeHtml = (s: string) => s.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]!));
const change = (a: number, b: number) => (b ? `${a >= b ? '+' : '−'}${Math.abs(((a - b) / b) * 100).toFixed(1)}%` : '—');
const per = (amount: number, count: number) => (count ? amount / count : 0);

// Outlook-friendly table: inline styles only.
const CELL = 'border:1px solid #c9d2ce;padding:6px 10px;vertical-align:top;';
function htmlTable(head: string[], rows: string[][]): string {
  const th = head.map((h, i) => `<th style="${CELL}text-align:${i ? 'right' : 'left'};background:#e6f3ed;font-weight:bold">${h}</th>`).join('');
  const tr = rows.map(r => `<tr>${r.map((c, i) => `<td style="${CELL}text-align:${i ? 'right' : 'left'}">${i ? c : `<b>${c}</b>`}</td>`).join('')}</tr>`).join('');
  return `<table cellpadding="0" cellspacing="0" style="border-collapse:collapse;font-family:Calibri,Arial,sans-serif;font-size:10.5pt;margin:0 0 8px"><tr>${th}</tr>${tr}</table>`;
}

export function buildManagementEmail(ds: Dataset, monday: string, rule: UnpaidRule, opt: MailOptions): Mail {
  const weeks = [addDays(monday, -14), addDays(monday, -7), monday];
  const A: Agg[] = weeks.map(w => agg(ds.rows.filter((t: Trip) => t.weekStart === w), rule));
  const [prev, cur] = [A[1], A[2]];
  const ytdRows = ds.rows.filter((t: Trip) => t.date <= addDays(monday, 6));
  const Y = agg(ytdRows, rule);
  const activeWeeks = new Set(ytdRows.map((t: Trip) => t.weekStart)).size || 1;
  const labels = weeks.map(w => `Week ${isoWeek(w)}`);

  const spend = cur.released < prev.released ? 'down' : cur.released > prev.released ? 'up' : 'flat';
  const attendance = cur.att > prev.att ? 'rose' : cur.att < prev.att ? 'fell' : 'held steady';
  const withChange = (vals: number[], fmt: (n: number) => string) => vals.map((v, i) => fmt(v) + (i ? ` (${change(v, vals[i - 1])})` : ''));

  const body = [
    `<p>Good day,</p>`,
    `<p>Here is the CarGo Operational Performance Report for Week ${isoWeek(monday)} (${weekRange(monday)}). Summary: spending is ${spend} on last week (${peso(cur.released)} vs ${peso(prev.released)}), while attendance ${attendance} (${num(cur.att)} members vs ${num(prev.att)}).</p>`,
    `<p><b>Year-to-Date (Jan 1 – ${dLong(addDays(monday, 6))}):</b></p>`,
    `<ul><li><b>Total disbursed:</b> ${peso(Y.released)} across ${num(Y.trips)} trips (${num(Y.att)} members), average ${peso(per(Y.released, Y.att))} per member.</li>`,
    `<li><b>Not claimed (below the 50% entitlement):</b> ${peso(Y.notClaimed)} (${pct(Y.notClaimed, Y.reimbursed + Y.notClaimed)} of entitlement): ${peso(Y.notClaimedLate)} late (0%), ${peso(Y.notClaimedAbsent)} absent (0%) and ${peso(Y.notClaimedPartial)} partly released (30%).</li>`,
    `<li><b>Weekly average:</b> ~${peso(Y.released / activeWeeks)} over ${activeWeeks} weeks with trips.</li>`,
    `<li><b>Unpaid:</b> ${num(Y.unpaidN)} trips, ${peso(Y.unpaidAmt)} ${rule === 'short' ? 'below the subsidy amount' : 'with nothing released'}.</li></ul>`,
    `<p><b>Last 3 Weeks (${labels.join(' → ')}):</b></p>`,
    htmlTable(['Metric', ...labels], [
      ['Disbursed', ...withChange(A.map(a => a.released), peso)],
      ['Trips', ...A.map(a => num(a.trips))],
      ['Members', ...withChange(A.map(a => a.att), num)],
      ['Leaders', ...A.map(a => num(a.leaders))],
      ['Late check-ins', ...A.map(a => `${a.late} of ${a.trips}${a.trips ? ` (${Math.round((a.late / a.trips) * 100)}%)` : ''}`)],
      ['Unpaid trips', ...A.map(a => `${a.unpaidN} of ${a.trips}`)],
    ]),
    `<p><b>Week on week (${labels[1]} → ${labels[2]}):</b></p>`,
    htmlTable(['Metric', `${labels[1]} (${dShortMon(weeks[1])})`, `${labels[2]} (${dShortMon(monday)})`, 'Change'], [
      ['Trips', num(prev.trips), num(cur.trips), `${cur.trips - prev.trips >= 0 ? '+' : ''}${cur.trips - prev.trips}`],
      ['Members', num(prev.att), num(cur.att), change(cur.att, prev.att)],
      ['Disbursed', peso(prev.released), peso(cur.released), change(cur.released, prev.released)],
      ['Avg released per trip', peso(per(prev.released, prev.trips)), peso(per(cur.released, cur.trips)), change(per(cur.released, cur.trips), per(prev.released, prev.trips))],
      ['Avg released per member', peso(per(prev.released, prev.att)), peso(per(cur.released, cur.att)), change(per(cur.released, cur.att), per(prev.released, prev.att))],
    ]),
    ...(opt.insights?.length ? [
      `<p><b>Model-based outlook:</b> <i>(statistical models on the last 3 weeks of bookings; indicative, to be verified)</i></p>`,
      `<ul>${opt.insights.map(i => `<li><b>${escapeHtml(i.title)}.</b> ${escapeHtml(i.detail)}</li>`).join('')}</ul>`,
    ] : []),
    `<p><b>Decisions needed:</b></p>`,
    `<p>${escapeHtml(opt.decisions).replace(/\n/g, '<br>')}</p>`,
    `<p>Figures come from the CarGo portal's approved cashier records and can still change if cashiers add or correct entries.</p>`,
    `<p>Thank you,<br>${escapeHtml(opt.from)}</p>`,
  ].join('\n');

  return { subject: `CarGo Operational Performance Report – ${weekRange(monday)}`, body };
}

/** Wraps the body in the email font, for pasting into Outlook. */
export const emailFragment = (body: string) => `<div style="font-family:Calibri,Arial,sans-serif;font-size:11pt;color:#1f1f1f">${body}</div>`;

/** Standalone HTML file with the header lines, for download. */
export const emailDocument = (m: Mail, to: string, cc: string) =>
  `<!DOCTYPE html><html><head><meta charset="utf-8"><title>${escapeHtml(m.subject)}</title></head><body style="margin:24px;max-width:860px">
<p style="color:#666;font-family:Calibri,Arial,sans-serif;font-size:10pt">Subject: <b>${escapeHtml(m.subject)}</b><br>To: ${escapeHtml(to)}<br>Cc: ${escapeHtml(cc)}</p><hr>${emailFragment(m.body)}</body></html>`;
