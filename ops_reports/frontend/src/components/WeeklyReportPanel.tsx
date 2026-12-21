import { useReports } from '../state/ReportsContext';
import { agg, inScope, weeklyWindow } from '../lib/metrics';
import { buildInsightLines, isoWeek, regularTripsOf, specialEventTripsOf, summarizeEvents } from '../lib/email';
import { addDays, num, pct, peso, wkLabel } from '../lib/format';
import type { Agg } from '../lib/types';

/** Trips count as unpaid in the weekly report when nothing was released, the same rule as the management email. */
const WEEKLY_REPORT_UNPAID_RULE = 'zero';
/** Opacity of each slice in the year-to-date bar, strongest first (same look as the vehicle bar). */
const SLICE_OPACITY = [1, 0.62, 0.4, 0.25];

/**
 * The weekly report for Ops Admin and Admin, on the dashboard: the headline against the usual week, the last three
 * regular weeks, what special events cost, and computed insights. It uses the same functions as the Management email
 * (lib/email.ts), so the dashboard and the email always agree.
 */
export function WeeklyReportPanel() {
  const { dataset, ui, scope, go } = useReports();
  const scopedTrips = dataset.rows.filter(trip => inScope(trip, scope));
  const mondays = weeklyWindow(dataset, ui.period, scope, WEEKLY_REPORT_UNPAID_RULE).map(week => week.weekStart);
  const latestMonday = mondays[mondays.length - 1];
  if (!latestMonday) return null;
  const weekTotals: Agg[] = mondays.map(monday => agg(regularTripsOf(scopedTrips.filter(trip => trip.weekStart === monday)), WEEKLY_REPORT_UNPAID_RULE));
  const thisWeek = weekTotals[weekTotals.length - 1];

  const tripsThroughWeek = scopedTrips.filter(trip => trip.date <= addDays(latestMonday, 6));
  const regularTrips = regularTripsOf(tripsThroughWeek);
  const eventTrips = specialEventTripsOf(tripsThroughWeek);
  const regularTotals = agg(regularTrips, WEEKLY_REPORT_UNPAID_RULE), eventTotals = agg(eventTrips, WEEKLY_REPORT_UNPAID_RULE);
  const regularWeekCount = new Set(regularTrips.map(trip => trip.weekStart)).size || 1;
  const usualWeekly = regularTotals.released / regularWeekCount;
  const events = summarizeEvents(eventTrips);
  const yearTotal = regularTotals.released + eventTotals.released;
  const insightLines = buildInsightLines(latestMonday, thisWeek, usualWeekly, regularTrips, eventTotals, regularTotals);
  const gapToUsual = usualWeekly ? Math.round(((thisWeek.released - usualWeekly) / usualWeekly) * 100) : 0;

  /** "₱2,900 (+26.1%)": the amount with its change from the week before. */
  const releasedWithChange = (week: Agg, index: number) => {
    const weekBefore = index ? weekTotals[index - 1].released : 0;
    if (!weekBefore) return peso(week.released);
    return `${peso(week.released)} (${week.released >= weekBefore ? '+' : '−'}${Math.abs(((week.released - weekBefore) / weekBefore) * 100).toFixed(1)}%)`;
  };
  const rows: { label: string; cells: string[] }[] = [
    { label: 'Disbursed', cells: weekTotals.map(releasedWithChange) },
    { label: 'Trips', cells: weekTotals.map(week => num(week.trips)) },
    { label: 'Members', cells: weekTotals.map(week => num(week.att)) },
    { label: 'Leaders', cells: weekTotals.map(week => num(week.leaders)) },
    { label: 'Late check-ins', cells: weekTotals.map(week => `${week.late} of ${week.trips}`) },
    { label: 'Unpaid trips (nothing released)', cells: weekTotals.map(week => `${week.unpaidN} of ${week.trips}`) },
  ];
  const slices = [{ name: 'Regular services', released: regularTotals.released, detail: `${num(regularTotals.trips)} trips` },
    ...events.map(event => ({ name: event.name, released: event.released, detail: event.dates }))];

  return (
    <section className="card" aria-label="Weekly report">
      <div className="hd"><div><h2>Weekly report · Week {isoWeek(latestMonday)}</h2>
        <p className="sub">{wkLabel(latestMonday)} · regular services; special events shown separately · the same figures as the Management email</p></div>
        <button className="go up" onClick={() => go('records', {}, { d0: latestMonday, d1: addDays(latestMonday, 6) })}>Open records</button></div>
      <p style={{ margin: '0 0 12px', fontSize: 16 }}><b>{peso(thisWeek.released)}</b> released this week
        {usualWeekly ? <>, {Math.abs(gapToUsual)}% {gapToUsual < 0 ? 'under' : 'over'} the usual ~{peso(usualWeekly)} regular week</> : null}.</p>
      <div className="scroll"><table data-row-details="off"><thead><tr><th>Metric</th>{mondays.map(monday => <th key={monday}>Week {isoWeek(monday)}</th>)}</tr></thead><tbody>
        {rows.map(row => <tr key={row.label}><td><b>{row.label}</b></td>{row.cells.map((cell, index) => <td key={index}>{cell}</td>)}</tr>)}
      </tbody></table></div>
      <h3 style={{ margin: '16px 0 8px', fontSize: 14 }}>How much did special events cost? <span className="sub">Year to date, {peso(yearTotal)} released</span></h3>
      <div className="stack" role="img" aria-label="Regular services versus special events">{slices.map((slice, index) => <i key={slice.name} style={{ flex: Math.max(slice.released, 1), opacity: SLICE_OPACITY[index] ?? 0.2 }} />)}</div>
      <div className="vl">{slices.map((slice, index) => (
        <div key={slice.name} className="row-static"><span><i style={{ opacity: SLICE_OPACITY[index] ?? 0.2 }} />{slice.name} <span className="sub">{slice.detail}</span></span><span>{peso(slice.released)}</span><span className="m">{pct(slice.released, yearTotal)}</span></div>))}</div>
      {insightLines.length ? <><h3 style={{ margin: '16px 0 6px', fontSize: 14 }}>Insights</h3>
        <ul style={{ margin: 0, paddingLeft: 18, display: 'grid', gap: 4 }}>{insightLines.map(line => <li key={line} dangerouslySetInnerHTML={{ __html: line }} />)}</ul></> : null}
    </section>
  );
}
