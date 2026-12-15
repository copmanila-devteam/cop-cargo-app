/**
 * Builds the weekly management report email from the dataset.
 * Pure functions only (no React) so the wording and tables are easy to change and test.
 */
import { currentWeekMonday, monthWeeks, type Dataset } from './dataset';
import { agg, sumMembers } from './metrics';
import { addDays, MON, num, pct, peso, utc } from './format';
import { buildInterpretation } from './interpretation';
import type { Agg, Insight, Trip, UnpaidRule } from './types';

export interface MailOptions {
  from: string;
  /** Job title and organisation lines printed under the name, one per line. */
  signatureLines?: string;
  /** Decisions drawn from the data and the models (see buildDecisions); nobody types them. */
  decisions: Decision[];
  insights?: Insight[];
  /** Add the plain-language interpretation (why the week looks this way, trend, outlook). */
  interpretation?: boolean;
  /** Site address, e.g. https://cop-cargo.com. The email shows buttons, never raw links, and each button signs in first. */
  siteUrl?: string;
  /** Address of the short summary picture shown in the body: a PNG data URL for the preview, or the server placeholder when sending. */
  opsBriefDataUrl?: string;
}
export interface Mail { subject: string; body: string }
/** A decision for management; `link` opens the records behind it, already filtered. */
export interface Decision { title: string; detail: string; link?: { label: string; path: string } }

/** /reports/<view>/?<filters>: the same address scheme as lib/url.ts, without depending on who is signed in. */
export function reportsPath(view: string, filters: Record<string, string | undefined> = {}): string {
  const query = new URLSearchParams(Object.entries(filters).filter((entry): entry is [string, string] => !!entry[1])).toString();
  return `/reports/${view === 'overview' ? '' : `${view}/`}${query ? `?${query}` : ''}`;
}

/** The page a model finding points to, with its filters (Insight.action). */
function insightPath(insight: Insight): string {
  const { view, filter, range } = insight.action;
  return reportsPath(view, {
    flag: filter?.flag, leader: filter?.leader, fcampus: filter?.campus, vehicle: filter?.vehicle, fservice: filter?.service,
    d0: range?.d0, d1: range?.d1, period: range ? 'all' : undefined,
  });
}

/** A reports page reached through the login page, so a forwarded email still asks for a password. */
export const loginFirstUrl = (siteUrl: string, reportsPath: string) => `${siteUrl.replace(/\/$/, '')}/login/?next=${encodeURIComponent(reportsPath)}`;

/** Table-based button: the only button shape Outlook draws reliably. */
export const emailButton = (label: string, url: string) =>
  `<table role="presentation" cellpadding="0" cellspacing="0" style="display:inline-table;margin:4px 8px 4px 0"><tr><td style="background:#0a7d5a;border-radius:6px">`
  + `<a href="${escapeHtml(url)}" style="display:inline-block;padding:9px 18px;font-family:Inter,Aptos,Calibri,Arial,sans-serif;font-size:11pt;font-weight:bold;color:#ffffff;text-decoration:none">${escapeHtml(label)}</a></td></tr></table>`;

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

/** ISO week number of the week starting on `monday`. */
export function isoWeek(monday: string): number {
  const thursday = utc(addDays(monday, 3)), jan4 = utc(thursday.getUTCFullYear() + '-01-04');
  return 1 + Math.round(((thursday.getTime() - jan4.getTime()) / 864e5 - 3 + ((jan4.getUTCDay() + 6) % 7)) / 7);
}
/** "CW 48" for a week, "CW 44–48" for a month or the whole year: the ISO calendar weeks a period covers. */
export function calendarWeekLabel(dataset: Dataset, period: string): string {
  const mondays = period === 'all' ? dataset.weeks : period[0] === 'm' ? monthWeeks(dataset, +period.slice(1)) : [period.slice(1)];
  if (!mondays.length) return '';
  const oldestMonday = [...mondays].sort()[0], newestMonday = [...mondays].sort().reverse()[0];
  const firstWeek = isoWeek(oldestMonday), lastWeek = isoWeek(newestMonday);
  return firstWeek === lastWeek ? `CW ${firstWeek}` : `CW ${firstWeek}–${lastWeek}`;
}
const dLong = (isoDate: string) => `${MONTHS[+isoDate.slice(5, 7) - 1]} ${+isoDate.slice(8)}`;
const dShortMon = (isoDate: string) => `${MON[+isoDate.slice(5, 7) - 1]} ${+isoDate.slice(8)}`;
/** "November 16 – 22, 2026" */
export function weekRange(monday: string): string {
  const end = addDays(monday, 6);
  return `${dLong(monday)} – ${monday.slice(5, 7) === end.slice(5, 7) ? +end.slice(8) : dLong(end)}, ${end.slice(0, 4)}`;
}
/** Mondays that have trips, newest first. */
/**
 * Weeks offered for the weekly email, newest first: only calendar weeks with at least one regular trip,
 * up to the current week. A week with no trips (or only special events) is left out.
 */
export function reportWeeks(dataset: Dataset, today = new Date()): string[] {
  const currentMonday = currentWeekMonday(today);
  return [...new Set(regularTripsOf(dataset.rows).map((trip: Trip) => trip.weekStart))].filter(monday => monday <= currentMonday).sort().reverse();
}

/** The week the email opens on: the current calendar week when it has trips, otherwise the latest week before it that does. */
export const defaultReportWeek = (weeks: string[]) => weeks[0] ?? '';

export const escapeHtml = (text: string) => text.replace(/[&<>"]/g, character => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[character]!));
const change = (first: number, second: number) => (second ? `${first >= second ? '+' : '−'}${Math.abs(((first - second) / second) * 100).toFixed(1)}%` : '—');
/** "+3", "−2" or "0" for a difference between two counts. */
const signedGap = (gap: number) => (gap === 0 ? '0' : `${gap > 0 ? '+' : '−'}${Math.abs(gap)}`);
const per = (amount: number, count: number) => (count ? amount / count : 0);

// Outlook-friendly table: inline styles only.
const CELL = 'border:1px solid #e2e8e4;padding:6px 10px;vertical-align:top;';
function htmlTable(head: string[], rows: string[][]): string {
  const headerCells = head.map((heading, index) => `<th style="${CELL}text-align:${index ? 'right' : 'left'};background:#e6f3ed;color:#0a7d5a;font-weight:bold">${heading}</th>`).join('');
  const bodyRows = rows.map(row => `<tr>${row.map((cell, index) => `<td style="${CELL}text-align:${index ? 'right' : 'left'}">${index ? cell : `<b>${cell}</b>`}</td>`).join('')}</tr>`).join('');
  return `<table cellpadding="0" cellspacing="0" style="border-collapse:collapse;font-family:Inter,Aptos,Calibri,Arial,sans-serif;font-size:10.5pt;margin:0 0 8px"><tr>${headerCells}</tr>${bodyRows}</table>`;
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
function lowWeeksInARow(dataset: Dataset, monday: string, usualWeekly: number, rule: UnpaidRule): number {
  let count = 0;
  for (let week = monday; ; week = addDays(week, -7)) {
    const weekTrips = regularTripsOf(dataset.rows.filter((trip: Trip) => trip.weekStart === week));
    if (!weekTrips.length || agg(weekTrips, rule).released >= usualWeekly * WEEK_IS_LOW_BELOW) return count;
    count++;
  }
}

/** Model findings strong enough to become a decision for management. */
const DECISION_SEVERITIES: Insight['severity'][] = ['high', 'medium'];
const MAX_MODEL_DECISIONS = 2;

/**
 * Decisions for management, built from the data and the scikit-learn findings. Nobody types them,
 * so the same data always gives the same decisions.
 */
export function buildDecisions(monday: string, regularYtdTrips: Trip[], mainCampus: string, modelInsights: Insight[] = []): Decision[] {
  const campuses = [...new Set(regularYtdTrips.map(trip => trip.campus))];
  const neverPaid = campuses.filter(campus => regularYtdTrips.filter(trip => trip.campus === campus).every(trip => trip.releasedAmount === 0));
  const weekLateTrips = regularYtdTrips.filter(trip => trip.weekStart === monday && trip.lateMinutes != null);
  const weekLatePaid = weekLateTrips.filter(trip => trip.releasedAmount > 0);
  const lateTripsPaidThisYear = regularYtdTrips.filter(trip => trip.lateMinutes != null && trip.releasedAmount > 0);
  const decisions: Decision[] = [];
  if (neverPaid.length) decisions.push({
    title: `Set a rate for ${neverPaid.join(' and ')}`,
    detail: `No subsidy has been paid there this year. Set a subsidy rate and decide whether their earlier trips are reviewed and paid.`,
    link: { label: `${neverPaid[0]} unpaid trips`, path: reportsPath('records', { period: 'all', fcampus: neverPaid[0], flag: 'zero' }) },
  });
  if (lateTripsPaidThisYear.length) decisions.push({
    title: 'Decide on paid late trips',
    detail: `${lateTripsPaidThisYear.length} late trip${lateTripsPaidThisYear.length === 1 ? ' was' : 's were'} paid this year (${weekLatePaid.length} of ${weekLateTrips.length} this week). Adopt the rule: pay a late trip only with a valid reason or an on-time photo, and review the unexplained payments.`,
    link: { label: 'Late trips this year', path: reportsPath('records', { period: 'all', flag: 'late' }) },
  });
  for (const insight of modelInsights.filter(item => DECISION_SEVERITIES.includes(item.severity)).slice(0, MAX_MODEL_DECISIONS)) {
    decisions.push({ title: insight.title, detail: insight.detail, link: { label: insight.action.label || 'Open', path: insightPath(insight) } });
  }
  if (!decisions.length) decisions.push({
    title: `Confirm the booking instruction outside ${mainCampus || 'the main campus'}`,
    detail: 'Nothing needs a decision from the data this week. Confirm leaders at every campus know how to book and report trips.',
  });
  return decisions;
}

/** Service days that had regular trips this year but none in the given week, e.g. ["Friday", "Saturday"]. */
export function daysWithoutTrips(regularYtdTrips: Trip[], weekRegularTrips: Trip[]): string[] {
  const usualDays = new Set(regularYtdTrips.map(trip => trip.serviceDay).filter(Boolean));
  const daysThisWeek = new Set(weekRegularTrips.map(trip => trip.serviceDay));
  return [...usualDays].filter(day => !daysThisWeek.has(day));
}

/** The numbers drawn on the Ops Brief picture (see lib/opsBrief.ts). Every figure is computed from the records. */
export interface OpsBriefWeek { label: string; monday: string; released: number; trips: number; members: number; late: number; unpaid: number }
export interface OpsBriefFacts {
  weekNumber: number; dateRange: string; yearToDateRange: string; dataDate: string;
  thisWeek: OpsBriefWeek; previousWeek: OpsBriefWeek; lastThreeWeeks: OpsBriefWeek[];
  usualWeekly: number; releasedChange: string; membersChange: string;
  campusesThisWeek: { campus: string; trips: number; released: number }[];
  unpaidCampusesThisWeek: string[];
  serviceDays: { day: string; date: string; trips: number; members: number; times: string; pending: number }[];
  recentWeeks: { label: string; released: number }[];
  releasedByCampus: { campus: string; released: number; trips: number; members: number }[];
  regularReleasedYtd: number;
  lateByCampus: { campus: string; paid: number; notPaid: number; paidAmount: number }[];
  spending: { label: string; detail: string; released: number }[];
  totalReleasedYtd: number;
  pendingThisWeek: number;
  decisions: Decision[];
}

const RECENT_WEEKS_SHOWN = 12;
const DAY_ORDER = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

function weekTotals(dataset: Dataset, monday: string, rule: UnpaidRule): OpsBriefWeek {
  const totals = agg(regularTripsOf(dataset.rows.filter((trip: Trip) => trip.weekStart === monday)), rule);
  return { label: `Wk ${isoWeek(monday)}`, monday, released: totals.released, trips: totals.trips, members: totals.att, late: totals.late, unpaid: totals.unpaidN };
}

function groupBy<T>(items: T[], keyOf: (item: T) => string): Map<string, T[]> {
  const groups = new Map<string, T[]>();
  for (const item of items) groups.set(keyOf(item), [...(groups.get(keyOf(item)) ?? []), item]);
  return groups;
}

export function buildOpsBriefFacts(dataset: Dataset, monday: string, rule: UnpaidRule, decisions: Decision[]): OpsBriefFacts {
  const sunday = addDays(monday, 6);
  const lastThreeWeeks = [addDays(monday, -14), addDays(monday, -7), monday].map(week => weekTotals(dataset, week, rule));
  const [, previousWeek, thisWeek] = lastThreeWeeks;
  const ytdRows = dataset.rows.filter((trip: Trip) => trip.date <= sunday);
  const regularYtdTrips = regularTripsOf(ytdRows);
  const weekTrips = regularYtdTrips.filter(trip => trip.weekStart === monday);
  const regularWeeks = [...new Set(regularYtdTrips.map(trip => trip.weekStart))].sort();
  const regularReleasedYtd = regularYtdTrips.reduce((sum, trip) => sum + trip.releasedAmount, 0);
  const usualWeekly = regularWeeks.length ? regularReleasedYtd / regularWeeks.length : 0;
  const pendingInWeek = (dataset.approvals ?? []).filter(row => row.status === 'pending' && row.weekStart === monday);

  const usualDays = [...new Set(regularYtdTrips.map(trip => trip.serviceDay).filter(Boolean))]
    .sort((first, second) => DAY_ORDER.indexOf(first) - DAY_ORDER.indexOf(second));
  const serviceDays = usualDays.map(day => {
    const dayTrips = weekTrips.filter(trip => trip.serviceDay === day);
    const times = [...groupBy(dayTrips, trip => trip.serviceTime).entries()].map(([time, trips]) => `${time}: ${trips.length} trip${trips.length === 1 ? '' : 's'}`).join(' · ');
    const dayDate = addDays(monday, Math.max(0, DAY_ORDER.indexOf(day)));
    return { day, date: dShortMon(dayDate), trips: dayTrips.length, members: sumMembers(dayTrips), times, pending: pendingInWeek.filter(row => row.date === dayDate).length };
  });

  const releasedByCampus = [...groupBy(regularYtdTrips, trip => trip.campus).entries()]
    .map(([campus, trips]) => ({ campus, released: trips.reduce((sum, trip) => sum + trip.releasedAmount, 0), trips: trips.length, members: sumMembers(trips) }))
    .sort((first, second) => second.released - first.released);
  const lateByCampus = [...groupBy(regularYtdTrips.filter(trip => trip.lateMinutes != null), trip => trip.campus).entries()]
    .map(([campus, trips]) => {
      const paidTrips = trips.filter(trip => trip.releasedAmount > 0);
      return { campus, paid: paidTrips.length, notPaid: trips.length - paidTrips.length, paidAmount: paidTrips.reduce((sum, trip) => sum + trip.releasedAmount, 0) };
    })
    .sort((first, second) => (second.paid + second.notPaid) - (first.paid + first.notPaid));
  const events = summarizeEvents(specialEventTripsOf(ytdRows));
  const spending = [
    { label: 'Regular services', detail: `${num(regularYtdTrips.length)} trips`, released: regularReleasedYtd },
    ...events.map(event => ({ label: event.name, detail: event.dates, released: event.released })),
  ];

  return {
    weekNumber: isoWeek(monday), dateRange: weekRange(monday), yearToDateRange: `Jan 1 – ${dLong(sunday)}`, dataDate: dataset.exported,
    thisWeek, previousWeek, lastThreeWeeks, usualWeekly,
    releasedChange: change(thisWeek.released, previousWeek.released), membersChange: change(thisWeek.members, previousWeek.members),
    campusesThisWeek: [...groupBy(weekTrips, trip => trip.campus).entries()]
      .map(([campus, trips]) => ({ campus, trips: trips.length, released: trips.reduce((sum, trip) => sum + trip.releasedAmount, 0) }))
      .sort((first, second) => second.trips - first.trips),
    unpaidCampusesThisWeek: [...new Set(weekTrips.filter(trip => trip.releasedAmount === 0).map(trip => trip.campus))],
    serviceDays,
    recentWeeks: regularWeeks.slice(-RECENT_WEEKS_SHOWN).map(week => ({ label: dShortMon(addDays(week, 6)), released: weekTotals(dataset, week, rule).released })),
    releasedByCampus, regularReleasedYtd, lateByCampus, spending,
    totalReleasedYtd: spending.reduce((sum, part) => sum + part.released, 0),
    pendingThisWeek: pendingInWeek.length,
    decisions,
  };
}

export function buildManagementEmail(dataset: Dataset, monday: string, rule: UnpaidRule, opt: MailOptions): Mail {
  const weeks = [addDays(monday, -14), addDays(monday, -7), monday];
  /** The weekly tables cover regular services; special events are reported on their own in the year-to-date section. */
  const weekTrips = weeks.map(weekMonday => regularTripsOf(dataset.rows.filter((trip: Trip) => trip.weekStart === weekMonday)));
  const weeklyTotals: Agg[] = weekTrips.map(trips => agg(trips, rule));
  const [prev, cur] = [weeklyTotals[1], weeklyTotals[2]];
  const ytdRows = dataset.rows.filter((trip: Trip) => trip.date <= addDays(monday, 6));
  const regularYtdTrips = regularTripsOf(ytdRows), eventYtdTrips = specialEventTripsOf(ytdRows);
  const totals = agg(ytdRows, rule), regularTotals = agg(regularYtdTrips, rule), eventTotals = agg(eventYtdTrips, rule);
  const regularWeekCount = new Set(regularYtdTrips.map((trip: Trip) => trip.weekStart)).size || 1;
  const usualWeekly = regularTotals.released / regularWeekCount;
  const events = summarizeEvents(eventYtdTrips);
  const labels = weeks.map(weekMonday => `Week ${isoWeek(weekMonday)}`);
  const mainCampus = mainCampusOf(regularYtdTrips);

  const spend = cur.released < prev.released ? 'down' : cur.released > prev.released ? 'up' : 'flat';
  const attendance = cur.att > prev.att ? 'rose' : cur.att < prev.att ? 'fell' : 'held steady';
  const withChange = (vals: number[], fmt: (value: number) => string) => vals.map((value, index) => fmt(value) + (index ? ` (${change(value, vals[index - 1])})` : ''));
  const insightLines = buildInsightLines(monday, cur, usualWeekly, regularYtdTrips, eventTotals, regularTotals);

  const lowRun = lowWeeksInARow(dataset, monday, usualWeekly, rule);
  if (lowRun >= 2) {
    insightLines.shift(); // the low-week line below already says how far under the usual week this week is
    const runWeeks = Array.from({ length: lowRun }, (_, index) => regularTripsOf(dataset.rows.filter((trip: Trip) => trip.weekStart === addDays(monday, -7 * index))));
    const runAverage = runWeeks.reduce((sum, trips) => sum + agg(trips, rule).released, 0) / lowRun;
    insightLines.unshift(`<b>${ORDINALS[lowRun] ?? `${lowRun}th`} low week in a row:</b> ${peso(cur.released)} is about ${Math.abs(Math.round(((cur.released - usualWeekly) / usualWeekly) * 100))}% under the ~${peso(usualWeekly)} weekly average. The last ${lowRun} weeks averaged ${peso(runAverage)}.`);
  }

  const lateRateThisYear = regularTotals.trips ? Math.round((regularYtdTrips.filter(trip => trip.lateMinutes != null).length / regularTotals.trips) * 100) : 0;
  const unpaidThisWeek = weekTrips[2].filter(trip => trip.releasedAmount === 0);
  const paidOutsideMain = (trips: Trip[]) => trips.filter(trip => trip.campus !== mainCampus).reduce((sum, trip) => sum + trip.releasedAmount, 0);
  const threeWeekAverage = weeklyTotals.reduce((sum, totals) => sum + totals.released, 0) / 3;
  const serviceDays = [...new Set(weekTrips.flat().map(trip => trip.serviceDay))];
  const campusesInWeekOnWeek = [...new Set([...weekTrips[1], ...weekTrips[2]].map(trip => trip.campus))]
    .sort((first, second) => weekTrips[2].filter(trip => trip.campus === second).length - weekTrips[2].filter(trip => trip.campus === first).length).slice(0, 4);
  const tripGap = cur.trips - prev.trips, memberGap = cur.att - prev.att, releasedGap = cur.released - prev.released;
  const moreOrFewer = (gap: number, noun: string) => `${gap === 0 ? 'the same number of' : `${num(Math.abs(gap))} ${gap < 0 ? 'fewer' : 'more'}`} ${noun}`;

  const quietDays = daysWithoutTrips(regularYtdTrips, weekTrips[2]);
  const interpretation = opt.interpretation && cur.trips
    ? buildInterpretation({ ds: dataset, monday, rule, currentWeek: cur, previousWeek: prev, currentWeekTrips: weekTrips[2], previousWeekTrips: weekTrips[1], usualWeeklyRelease: usualWeekly, yearToDate: regularTotals })
    : null;

  const body = [
    `<p>Good day,</p>`,
    `<p>Here is the CarGo Operational Performance Report for Week ${isoWeek(monday)} (${weekRange(monday)}).</p>`,
    `<p><b>Summary:</b></p>`,
    `<p>${labels[2]} released ${peso(cur.released)} to ${num(cur.trips)} trip${cur.trips === 1 ? '' : 's'} (${num(cur.att)} members), ${spend === 'flat' ? 'the same as' : `${spend} ${change(cur.released, prev.released).replace(/^[+−]/, '')} from`} ${labels[1]}.</p>`,
    `<p>${usualWeekly ? `That is ${Math.abs(Math.round(((cur.released - usualWeekly) / usualWeekly) * 100))}% ${cur.released < usualWeekly ? 'under' : 'over'} the ~${peso(usualWeekly)} regular weekly average.` : 'There is no weekly average yet.'} Attendance ${attendance} (${num(cur.att)} vs ${num(prev.att)} members).</p>`,
    ...(quietDays.length ? [`<p>There were no trips on ${quietDays.map(escapeHtml).join(' or ')} this week.</p>`] : []),
    ...(opt.decisions.length ? [`<p>${opt.decisions.length} decision${opt.decisions.length === 1 ? ' is' : 's are'} needed (below).</p>`] : []),
    ...(opt.opsBriefDataUrl ? [`<p style="text-align:center"><img src="${opt.opsBriefDataUrl}" alt="CarGo Weekly Brief, Week ${isoWeek(monday)} summary" width="640" style="max-width:100%;height:auto"></p>`] : []),
    ...(interpretation ? [`<p><b>What this means:</b> ${escapeHtml(interpretation.headline)}</p>`, `<ul>${interpretation.points.map(point => `<li>${escapeHtml(point)}</li>`).join('')}</ul>`] : []),
    `<p><b>Year-to-Date Breakdown (Jan 1 – ${dLong(addDays(monday, 6))}):</b></p>`,
    `<ul><li><b>Total Disbursed:</b> ${peso(totals.released)} YTD.</li>`,
    `<li><b>Regular Services:</b> ${peso(regularTotals.released)} disbursed across ${num(regularTotals.trips)} trips (${num(regularTotals.att)} members) at an average cost of ${peso(per(regularTotals.released, regularTotals.att))} per member. Weekly spending averages ~${peso(usualWeekly)} per regular week (${regularWeekCount} weeks).</li>`,
    `<li><b>Special Events:</b> ${peso(eventTotals.released)} disbursed across ${events.length} event${events.length === 1 ? '' : 's'}${events.length ? ` (${events.map(event => `${escapeHtml(event.name)}, ${event.dates}: ${peso(event.released)}`).join('; ')})` : ''}, ${pct(eventTotals.released, totals.released)} of total YTD funds.</li></ul>`,
    `<p><b>Last 3 Weeks (${labels.join(' → ')}):</b></p>`,
    htmlTable(['Metric', ...labels, 'Notes'], [
      ['Disbursed', ...withChange(weeklyTotals.map(totals => totals.released), peso), `3-week avg ${peso(threeWeekAverage)} vs ~${peso(usualWeekly)} usual`],
      ['Trips', ...weeklyTotals.map(totals => num(totals.trips)), ''],
      ['Members', ...withChange(weeklyTotals.map(totals => totals.att), num), ''],
      ['Leaders', ...weeklyTotals.map(totals => num(totals.leaders)), ''],
      ['Late check-ins', ...weeklyTotals.map(totals => `${totals.late} of ${totals.trips}${totals.trips ? ` (${Math.round((totals.late / totals.trips) * 100)}%)` : ''}`), `Year rate ${lateRateThisYear}%`],
      ['Unpaid trips (nothing released)', ...weeklyTotals.map(totals => `${totals.unpaidN} of ${totals.trips}`), unpaidThisWeek.length ? `${labels[2]}: ${countByCampus(unpaidThisWeek)}` : `${labels[2]}: none`],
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
      `<p><b>Outlook:</b></p>`,
      `<ul>${opt.insights.map(insight => `<li><b>${escapeHtml(insight.title)}.</b> ${escapeHtml(insight.detail)}</li>`).join('')}</ul>`,
    ] : []),
    `<p><b>Decisions needed from management:</b></p>`,
    `<ol>${opt.decisions.map(decision => `<li><b>${escapeHtml(decision.title)}.</b> ${escapeHtml(decision.detail)}${decision.link && opt.siteUrl ? `<br>${emailButton(decision.link.label, loginFirstUrl(opt.siteUrl, decision.link.path))}` : ''}</li>`).join('')}</ol>`,
    `<p>Please review and advise on which of these should go ahead this week.</p>`,
    ...(opt.siteUrl ? [
      `<p>Open the reports (you will be asked to sign in):</p>`,
      `<p>${[
        emailButton(`Week ${isoWeek(monday)} dashboard`, loginFirstUrl(opt.siteUrl, reportsPath('overview', { period: `w${monday}` }))),
        emailButton(`Week ${isoWeek(monday)} records`, loginFirstUrl(opt.siteUrl, reportsPath('records', { period: `w${monday}` }))),
        emailButton(`Unpaid trips (${cur.unpaidN})`, loginFirstUrl(opt.siteUrl, reportsPath('records', { period: `w${monday}`, flag: 'zero' }))),
        emailButton(`Late check-ins (${cur.late})`, loginFirstUrl(opt.siteUrl, reportsPath('records', { period: `w${monday}`, flag: 'late' }))),
        emailButton('Pending approvals', loginFirstUrl(opt.siteUrl, reportsPath('approvals', { period: `w${monday}` }))),
      ].join('')}</p>`,
    ] : []),
    `<p>${escapeHtml(opt.from)}${opt.signatureLines ? '<br>' + escapeHtml(opt.signatureLines).replace(/\n/g, '<br>') : ''}</p>`,
  ].join('\n');

  return { subject: `CarGo Operational Performance Report – ${weekRange(monday)}`, body };
}


/** Wraps the body in the email font, for pasting into Outlook. */
const EMAIL_FONT = 'font-family:Inter,Aptos,Calibri,Arial,sans-serif;font-size:11pt;color:#15211c;line-height:1.5;';
/** Outlook drops styles set on a wrapper, so every paragraph and list item carries the font itself. */
export const emailFragment = (body: string) =>
  `<div style="${EMAIL_FONT}">${body.replace(/<p>/g, `<p style="margin:0 0 .6em;${EMAIL_FONT}">`).replace(/<li>/g, `<li style="${EMAIL_FONT}">`)}</div>`;

/** Standalone HTML file with the header lines, for download. */
export const emailDocument = (mail: Mail, toLine: string, ccLine: string) =>
  `<!DOCTYPE html><html><head><meta charset="utf-8"><title>${escapeHtml(mail.subject)}</title></head><body style="margin:24px;max-width:860px">
<p style="color:#666;font-family:Calibri,Arial,sans-serif;font-size:10pt">Subject: <b>${escapeHtml(mail.subject)}</b><br>To: ${escapeHtml(toLine)}<br>Cc: ${escapeHtml(ccLine)}</p><hr>${emailFragment(mail.body)}</body></html>`;

/** Replaced by the server with the hosted summary picture's address (see report_email_views.py). */
export const SUMMARY_IMAGE_PLACEHOLDER = '__CARGO_SUMMARY_IMAGE__';
