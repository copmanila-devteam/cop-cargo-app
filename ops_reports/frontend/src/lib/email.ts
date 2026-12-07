/**
 * Builds the weekly management report email from the dataset.
 * Pure functions only (no React) so the wording and tables are easy to change and test.
 */
import { monthWeeks, type Dataset } from './dataset';
import { agg, sumMembers } from './metrics';
import { addDays, MON, num, pct, peso, utc } from './format';
import { buildInterpretation } from './interpretation';
import type { Agg, Insight, Trip, UnpaidRule } from './types';

export interface MailOptions {
  from: string;
  /** Job title and organisation lines printed under the name, one per line. */
  signatureLines?: string;
  decisions: string;
  insights?: Insight[];
  /** Add the plain-language interpretation (why the week looks this way, trend, outlook). */
  interpretation?: boolean;
  /** Link to the live Operations Reports dashboard; left out of the email when blank. */
  dashboardUrl?: string;
}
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
/** "+3", "−2" or "0" for a difference between two counts. */
const signedGap = (gap: number) => (gap === 0 ? '0' : `${gap > 0 ? '+' : '−'}${Math.abs(gap)}`);
const per = (amount: number, count: number) => (count ? amount / count : 0);

// Outlook-friendly table: inline styles only.
const CELL = 'border:1px solid #c9d2ce;padding:6px 10px;vertical-align:top;';
function htmlTable(head: string[], rows: string[][]): string {
  const th = head.map((h, i) => `<th style="${CELL}text-align:${i ? 'right' : 'left'};background:#e6f3ed;font-weight:bold">${h}</th>`).join('');
  const tr = rows.map(r => `<tr>${r.map((c, i) => `<td style="${CELL}text-align:${i ? 'right' : 'left'}">${i ? c : `<b>${c}</b>`}</td>`).join('')}</tr>`).join('');
  return `<table cellpadding="0" cellspacing="0" style="border-collapse:collapse;font-family:Calibri,Arial,sans-serif;font-size:10.5pt;margin:0 0 8px"><tr>${th}</tr>${tr}</table>`;
}

/** Trips that belong to a special event are reported separately from the regular Sunday services. */
export const regularTripsOf = (trips: Trip[]) => trips.filter(trip => !trip.isSpecialEvent);
export const specialEventTripsOf = (trips: Trip[]) => trips.filter(trip => trip.isSpecialEvent);

interface EventSummary { name: string; dates: string; released: number; trips: number; members: number }

/** One summary per special event: its name without the "Special Event:" prefix, its dates, what was released. */
export function summarizeEvents(eventTrips: Trip[]): EventSummary[] {
  const byName = new Map<string, Trip[]>();
  for (const trip of eventTrips) byName.set(trip.eventName, [...(byName.get(trip.eventName) ?? []), trip]);
  return [...byName.entries()].map(([eventName, trips]) => {
    const tripDates = trips.map(trip => trip.date).sort();
    const firstDate = tripDates[0], lastDate = tripDates[tripDates.length - 1];
    const dates = firstDate === lastDate ? dShortMon(firstDate)
      : firstDate.slice(5, 7) === lastDate.slice(5, 7) ? `${dShortMon(firstDate)}–${+lastDate.slice(8)}` : `${dShortMon(firstDate)} – ${dShortMon(lastDate)}`;
    const totals = agg(trips, 'zero');
    return { name: eventName.replace(/^Special Event:\s*/i, ''), dates, released: totals.released, trips: totals.trips, members: totals.att };
  }).sort((first, second) => second.released - first.released);
}

/** Facts for the Insights list: each sentence is computed from the records, never typed by hand. */
export function buildInsightLines(monday: string, weekRegular: Agg, usualWeekly: number, regularYtdTrips: Trip[], eventTotals: Agg, regularTotals: Agg): string[] {
  const lines: string[] = [];
  if (usualWeekly > 0 && weekRegular.trips) {
    const gap = ((weekRegular.released - usualWeekly) / usualWeekly) * 100;
    lines.push(`<b>Against the usual week:</b> ${peso(weekRegular.released)} is about ${Math.abs(Math.round(gap))}% ${gap < 0 ? 'under' : 'over'} the ~${peso(usualWeekly)} regular weekly average.`);
  }
  const lateTrips = regularYtdTrips.filter(trip => trip.lateMinutes != null);
  if (lateTrips.length) {
    const campusLate = new Map<string, Trip[]>();
    for (const trip of lateTrips) campusLate.set(trip.campus, [...(campusLate.get(trip.campus) ?? []), trip]);
    const parts = [...campusLate.entries()].sort((first, second) => second[1].length - first[1].length).map(([campus, trips]) => {
      const paid = trips.filter(trip => trip.releasedAmount > 0);
      return `${escapeHtml(campus)} paid ${paid.length} of ${trips.length} (${peso(paid.reduce((sum, trip) => sum + trip.releasedAmount, 0))})`;
    });
    const weekLate = regularYtdTrips.filter(trip => trip.weekStart === monday && trip.lateMinutes != null);
    const weekLatePaid = weekLate.filter(trip => trip.releasedAmount > 0).length;
    lines.push(`<b>Late rule:</b> this week ${weekLate.length} late trip${weekLate.length === 1 ? '' : 's'}, ${weekLatePaid} paid. Late regular trips paid across the year: ${parts.join('; ')}.`);
  }
  const campusTotals = new Map<string, Trip[]>();
  for (const trip of regularYtdTrips) campusTotals.set(trip.campus, [...(campusTotals.get(trip.campus) ?? []), trip]);
  const neverPaid = [...campusTotals.entries()].filter(([, trips]) => trips.every(trip => trip.releasedAmount === 0))
    .map(([campus, trips]) => `${escapeHtml(campus)} (${trips.length} trip${trips.length === 1 ? '' : 's'}, ${num(sumMembers(trips))} members)`);
  if (neverPaid.length) lines.push(`<b>Never paid this year:</b> ${neverPaid.join('; ')}.`);
  const topCampus = [...campusTotals.entries()].map(([campus, trips]) => [campus, trips.reduce((sum, trip) => sum + trip.releasedAmount, 0)] as const).sort((first, second) => second[1] - first[1])[0];
  if (topCampus && regularTotals.released) lines.push(`<b>Concentration:</b> Campus ${escapeHtml(topCampus[0])} received ${peso(topCampus[1])} (${Math.round((topCampus[1] / regularTotals.released) * 100)}%) of regular releases.`);
  if (eventTotals.att && regularTotals.att) lines.push(`<b>Events cost more per head:</b> about ${peso(per(eventTotals.released, eventTotals.att))} per member at special events vs ${peso(per(regularTotals.released, regularTotals.att))} on a regular service.`);
  return lines;
}

/** The campus that receives most regular releases: the one other campuses are compared with. */
export function mainCampusOf(regularYtdTrips: Trip[]): string {
  const releasedByCampus = new Map<string, number>();
  for (const trip of regularYtdTrips) releasedByCampus.set(trip.campus, (releasedByCampus.get(trip.campus) ?? 0) + trip.releasedAmount);
  return [...releasedByCampus.entries()].sort((first, second) => second[1] - first[1])[0]?.[0] ?? '';
}

/** "1 Sta Rosa + 2 Main": how many trips each campus has in the list, most first. */
const countByCampus = (trips: Trip[]) => {
  const counts = new Map<string, number>();
  for (const trip of trips) counts.set(trip.campus, (counts.get(trip.campus) ?? 0) + 1);
  return [...counts.entries()].sort((first, second) => second[1] - first[1]).map(([campus, count]) => `${count} ${escapeHtml(campus)}`).join(' + ');
};

const WEEK_IS_LOW_BELOW = 0.75; // a regular week under this share of the usual week counts as a low week
const ORDINALS = ['', 'First', 'Second', 'Third', 'Fourth', 'Fifth', 'Sixth', 'Seventh', 'Eighth', 'Ninth', 'Tenth'];

/** How many regular weeks in a row, ending at `monday`, were below the usual week. */
function lowWeeksInARow(ds: Dataset, monday: string, usualWeekly: number, rule: UnpaidRule): number {
  let count = 0;
  for (let week = monday; ; week = addDays(week, -7)) {
    const weekTrips = regularTripsOf(ds.rows.filter((trip: Trip) => trip.weekStart === week));
    if (!weekTrips.length || agg(weekTrips, rule).released >= usualWeekly * WEEK_IS_LOW_BELOW) return count;
    count++;
  }
}

/** Decisions the data points to, numbered like the weekly email. Management can edit them before sending. */
export function suggestDecisions(monday: string, regularYtdTrips: Trip[], mainCampus: string): string {
  const neverPaid = [...new Set(regularYtdTrips.map(trip => trip.campus))].filter(campus => regularYtdTrips.filter(trip => trip.campus === campus).every(trip => trip.releasedAmount === 0));
  const weekLateTrips = regularYtdTrips.filter(trip => trip.weekStart === monday && trip.lateMinutes != null);
  const weekLatePaid = weekLateTrips.filter(trip => trip.releasedAmount > 0);
  const decisions: string[] = [];
  decisions.push(neverPaid.length
    ? `Campuses with no subsidy paid this year (${neverPaid.join(', ')}): set a subsidy rate, and decide whether their earlier trips should be reviewed and paid.`
    : `Campuses outside ${mainCampus}: confirm the booking instruction for their leaders and whether earlier unpaid trips should be reviewed.`);
  decisions.push(weekLateTrips.length
    ? `Late trips: confirm the rule applied this week (a late trip is paid only with a valid reason in the remarks or an on-time photo timestamp). ${weekLateTrips.length} late this week, ${weekLatePaid.length} paid.`
    : `Late trips: confirm the rule (a late trip is paid only with a valid reason in the remarks or an on-time photo timestamp). No late trips this week.`);
  decisions.push('Trip reporting and approval: agree with Campus Pastors, Accounting and Finance how leaders without signal or data report trips on time, then require pastor approval before any trip is paid.');
  return decisions.map((decision, index) => `${index + 1}. ${decision}`).join('\n');
}

export function buildManagementEmail(ds: Dataset, monday: string, rule: UnpaidRule, opt: MailOptions): Mail {
  const weeks = [addDays(monday, -14), addDays(monday, -7), monday];
  /** The weekly tables cover regular services; special events are reported on their own in the year-to-date section. */
  const weekTrips = weeks.map(w => regularTripsOf(ds.rows.filter((t: Trip) => t.weekStart === w)));
  const A: Agg[] = weekTrips.map(trips => agg(trips, rule));
  const [prev, cur] = [A[1], A[2]];
  const ytdRows = ds.rows.filter((t: Trip) => t.date <= addDays(monday, 6));
  const regularYtdTrips = regularTripsOf(ytdRows), eventYtdTrips = specialEventTripsOf(ytdRows);
  const Y = agg(ytdRows, rule), regularTotals = agg(regularYtdTrips, rule), eventTotals = agg(eventYtdTrips, rule);
  const regularWeekCount = new Set(regularYtdTrips.map((t: Trip) => t.weekStart)).size || 1;
  const usualWeekly = regularTotals.released / regularWeekCount;
  const events = summarizeEvents(eventYtdTrips);
  const labels = weeks.map(w => `Week ${isoWeek(w)}`);
  const mainCampus = mainCampusOf(regularYtdTrips);

  const spend = cur.released < prev.released ? 'down' : cur.released > prev.released ? 'up' : 'flat';
  const attendance = cur.att > prev.att ? 'rose' : cur.att < prev.att ? 'fell' : 'held steady';
  const withChange = (vals: number[], fmt: (n: number) => string) => vals.map((v, i) => fmt(v) + (i ? ` (${change(v, vals[i - 1])})` : ''));
  const insightLines = buildInsightLines(monday, cur, usualWeekly, regularYtdTrips, eventTotals, regularTotals);

  const lowRun = lowWeeksInARow(ds, monday, usualWeekly, rule);
  if (lowRun >= 2) {
    insightLines.shift(); // the low-week line below already says how far under the usual week this week is
    const runWeeks = Array.from({ length: lowRun }, (_, index) => regularTripsOf(ds.rows.filter((t: Trip) => t.weekStart === addDays(monday, -7 * index))));
    const runAverage = runWeeks.reduce((sum, trips) => sum + agg(trips, rule).released, 0) / lowRun;
    insightLines.unshift(`<b>${ORDINALS[lowRun] ?? `${lowRun}th`} low week in a row:</b> ${peso(cur.released)} is about ${Math.abs(Math.round(((cur.released - usualWeekly) / usualWeekly) * 100))}% under the ~${peso(usualWeekly)} weekly average. The last ${lowRun} weeks averaged ${peso(runAverage)}.`);
  }

  const lateRateThisYear = regularTotals.trips ? Math.round((regularYtdTrips.filter(trip => trip.lateMinutes != null).length / regularTotals.trips) * 100) : 0;
  const unpaidThisWeek = weekTrips[2].filter(trip => trip.releasedAmount === 0);
  const paidOutsideMain = (trips: Trip[]) => trips.filter(trip => trip.campus !== mainCampus).reduce((sum, trip) => sum + trip.releasedAmount, 0);
  const threeWeekAverage = A.reduce((sum, a) => sum + a.released, 0) / 3;
  const serviceDays = [...new Set(weekTrips.flat().map(trip => trip.serviceDay))];
  const campusesInWeekOnWeek = [...new Set([...weekTrips[1], ...weekTrips[2]].map(trip => trip.campus))]
    .sort((first, second) => weekTrips[2].filter(trip => trip.campus === second).length - weekTrips[2].filter(trip => trip.campus === first).length).slice(0, 4);
  const tripGap = cur.trips - prev.trips, memberGap = cur.att - prev.att, releasedGap = cur.released - prev.released;
  const moreOrFewer = (gap: number, noun: string) => `${gap === 0 ? 'the same number of' : `${num(Math.abs(gap))} ${gap < 0 ? 'fewer' : 'more'}`} ${noun}`;

  const interpretation = opt.interpretation && cur.trips
    ? buildInterpretation({ ds, monday, rule, currentWeek: cur, previousWeek: prev, currentWeekTrips: weekTrips[2], previousWeekTrips: weekTrips[1], usualWeeklyRelease: usualWeekly, yearToDate: regularTotals })
    : null;

  const body = [
    `<p>Good day,</p>`,
    `<p>Here is the CarGo Operational Performance Report for Week ${isoWeek(monday)} (${weekRange(monday)}).</p>`,
    `<p>Summary: regular-service spending is ${spend} on last week (${peso(cur.released)} vs ${peso(prev.released)}) and ${usualWeekly ? `${Math.abs(Math.round(((cur.released - usualWeekly) / usualWeekly) * 100))}% ${cur.released < usualWeekly ? 'under' : 'over'} the ~${peso(usualWeekly)} regular weekly average` : 'has no weekly average yet'}, while attendance ${attendance} (${num(cur.att)} members vs ${num(prev.att)}). ${decisionsCountText(opt.decisions)}</p>`,
    ...(interpretation ? [`<p><b>What this means:</b> ${escapeHtml(interpretation.headline)}</p>`, `<ul>${interpretation.points.map(point => `<li>${escapeHtml(point)}</li>`).join('')}</ul>`] : []),
    `<p><b>Year-to-Date Breakdown (Jan 1 – ${dLong(addDays(monday, 6))}):</b></p>`,
    `<ul><li><b>Total Disbursed:</b> ${peso(Y.released)} YTD.</li>`,
    `<li><b>Regular Services:</b> ${peso(regularTotals.released)} disbursed across ${num(regularTotals.trips)} trips (${num(regularTotals.att)} members) at an average cost of ${peso(per(regularTotals.released, regularTotals.att))} per member. Weekly spending averages ~${peso(usualWeekly)} per regular week (${regularWeekCount} weeks).</li>`,
    `<li><b>Special Events:</b> ${peso(eventTotals.released)} disbursed across ${events.length} event${events.length === 1 ? '' : 's'}${events.length ? ` (${events.map(e => `${escapeHtml(e.name)}, ${e.dates}: ${peso(e.released)}`).join('; ')})` : ''}, ${pct(eventTotals.released, Y.released)} of total YTD funds.</li></ul>`,
    `<p><b>Last 3 Weeks (${labels.join(' → ')}):</b></p>`,
    htmlTable(['Metric', ...labels, 'Notes'], [
      ['Disbursed', ...withChange(A.map(a => a.released), peso), `3-week avg ${peso(threeWeekAverage)} vs ~${peso(usualWeekly)} usual`],
      ['Trips', ...A.map(a => num(a.trips)), ''],
      ['Members', ...withChange(A.map(a => a.att), num), ''],
      ['Leaders', ...A.map(a => num(a.leaders)), ''],
      ['Late check-ins', ...A.map(a => `${a.late} of ${a.trips}${a.trips ? ` (${Math.round((a.late / a.trips) * 100)}%)` : ''}`), `Year rate ${lateRateThisYear}%`],
      ['Unpaid trips (nothing released)', ...A.map(a => `${a.unpaidN} of ${a.trips}`), unpaidThisWeek.length ? `${labels[2]}: ${countByCampus(unpaidThisWeek)}` : `${labels[2]}: none`],
      [`Paid outside ${escapeHtml(mainCampus)}`, ...weekTrips.map(trips => peso(paidOutsideMain(trips))), `Released to campuses other than ${escapeHtml(mainCampus)}`],
    ]),
    `<p>${serviceDays.length === 1 ? `All three weeks were ${escapeHtml(serviceDays[0])}-only.` : `Services ran on ${serviceDays.map(escapeHtml).join(', ')} across the three weeks.`}</p>`,
    `<p><b>Week on week (${labels[1]} → ${labels[2]}):</b></p>`,
    htmlTable(['Metric', `${labels[1]} (${dShortMon(weeks[1])})`, `${labels[2]} (${dShortMon(monday)})`, 'Change'], [
      ['Trips', num(prev.trips), num(cur.trips), signedGap(tripGap)],
      ['Members', num(prev.att), num(cur.att), change(cur.att, prev.att)],
      ['Disbursed', peso(prev.released), peso(cur.released), change(cur.released, prev.released)],
      ['Avg released per trip', peso(per(prev.released, prev.trips)), peso(per(cur.released, cur.trips)), change(per(cur.released, cur.trips), per(prev.released, prev.trips))],
      ['Avg released per member', peso(per(prev.released, prev.att)), peso(per(cur.released, cur.att)), change(per(cur.released, cur.att), per(prev.released, prev.att))],
      ...campusesInWeekOnWeek.map(campus => {
        const before = weekTrips[1].filter(trip => trip.campus === campus), after = weekTrips[2].filter(trip => trip.campus === campus);
        const paidNow = after.filter(trip => trip.releasedAmount > 0).length;
        return [`${escapeHtml(campus)} trips`, num(before.length), num(after.length), `${signedGap(after.length - before.length)} (${paidNow} paid)`];
      }),
      ['Late check-ins', `${prev.late} of ${prev.trips}`, `${cur.late} of ${cur.trips}`, signedGap(cur.late - prev.late)],
    ]),
    `<p>${labels[2]} had ${moreOrFewer(tripGap, 'trips')} and ${moreOrFewer(memberGap, 'members')} than ${labels[1]}, and ${peso(Math.abs(releasedGap))} ${releasedGap < 0 ? 'less' : 'more'} released.</p>`,
    ...(insightLines.length ? [`<p><b>Insights:</b></p>`, `<ul>${insightLines.map(line => `<li>${line}</li>`).join('')}</ul>`] : []),
    ...(opt.insights?.length ? [
      `<p><b>Model findings (scikit-learn):</b> <i>statistical models over recent bookings; indicative, to be verified</i></p>`,
      `<ul>${opt.insights.map(i => `<li><b>${escapeHtml(i.title)}.</b> ${escapeHtml(i.detail)}</li>`).join('')}</ul>`,
    ] : []),
    `<p><b>Decisions needed from management:</b></p>`,
    `<p>${escapeHtml(opt.decisions).replace(/\n/g, '<br>')}</p>`,
    `<p>Please review and advise on which of these should go ahead this week.</p>`,
    ...(opt.dashboardUrl ? [`<p>The full interactive CarGo Operations Reports dashboard is available here: <a href="${escapeHtml(opt.dashboardUrl)}">CarGo Operations Reports</a>.<br>Note: the link opens for signed-in CarGo portal users with reports access. If you cannot open it, please let me know and I will arrange access for you.</p>`] : []),
    `<p>${escapeHtml(opt.from)}${opt.signatureLines ? '<br>' + escapeHtml(opt.signatureLines).replace(/\n/g, '<br>') : ''}</p>`,
  ].join('\n');

  return { subject: `CarGo Operational Performance Report – ${weekRange(monday)}`, body };
}

/** The closing sentence of the summary: how many decisions are waiting. */
const decisionsCountText = (decisions: string) => {
  const waiting = decisions.split('\n').filter(line => /^\s*\d+\.\s*\S/.test(line)).length;
  return waiting ? `${waiting} decision${waiting === 1 ? '' : 's'} remain${waiting === 1 ? 's' : ''} (below).` : '';
};

/** Wraps the body in the email font, for pasting into Outlook. */
export const emailFragment = (body: string) => `<div style="font-family:Calibri,Arial,sans-serif;font-size:11pt;color:#1f1f1f">${body}</div>`;

/** Standalone HTML file with the header lines, for download. */
export const emailDocument = (m: Mail, to: string, cc: string) =>
  `<!DOCTYPE html><html><head><meta charset="utf-8"><title>${escapeHtml(m.subject)}</title></head><body style="margin:24px;max-width:860px">
<p style="color:#666;font-family:Calibri,Arial,sans-serif;font-size:10pt">Subject: <b>${escapeHtml(m.subject)}</b><br>To: ${escapeHtml(to)}<br>Cc: ${escapeHtml(cc)}</p><hr>${emailFragment(m.body)}</body></html>`;
