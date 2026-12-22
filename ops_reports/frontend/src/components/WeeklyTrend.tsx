import { useReports } from '../state/ReportsContext';
import { weeklyWindow } from '../lib/metrics';
import { wkLabel, num, peso } from '../lib/format';
import { VIEWER } from '../lib/api';
import { canSeeAmounts } from '../lib/roles';
import { isoWeek } from '../lib/email';
import { Delta } from './Deltas';

/** Standard WoW coverage: the last three weeks side by side, each compared with the week before it. */
export function WeeklyTrend() {
  const { dataset, ui, scope, settings, go } = useReports();
  const weeks = weeklyWindow(dataset, ui.period, scope, settings.unpaid);
  const money = canSeeAmounts(VIEWER);
  const all: { label: string; get: (totals: import('../lib/types').Agg) => number; fmt: (value: number) => string; bad?: boolean }[] = [
    { label: 'Trips', get: totals => totals.trips, fmt: num },
    { label: 'Attendees', get: totals => totals.att, fmt: num },
    { label: 'Released', get: totals => totals.released, fmt: peso },
    { label: 'Unpaid', get: totals => totals.unpaidAmt, fmt: peso, bad: true },
  ];
  const rows = all.filter(metricRow => money || (metricRow.label !== 'Released' && metricRow.label !== 'Unpaid'));
  return (
    <section className="sec" aria-label="Last three weeks">
      <div className="hd"><div><h2>Last 3 weeks</h2><p className="sub">Week on week: each week is compared with the one before it.</p></div></div>
      <div className="grid g3">
        {weeks.map((week, index) => (
          <button key={week.weekStart} className="card wk" onClick={() => go('records', {}, { d0: week.weekStart, d1: new Date(Date.parse(week.weekStart) + 6 * 864e5).toISOString().slice(0, 10) })}>
            <div className="l"><b>Week {isoWeek(week.weekStart)}</b>{index === weeks.length - 1 ? <span className="pill">Latest</span> : null}</div>
            <div className="sub">{wkLabel(week.weekStart)}</div>
            <dl>
              <div className="wk-head"><dt>Measure</dt><dd><span>Value</span><span>WoW</span></dd></div>
              {rows.map(metricRow => (
              <div key={metricRow.label}><dt>{metricRow.label}</dt><dd><b>{metricRow.fmt(metricRow.get(week.a))}</b><span><Delta current={metricRow.get(week.a)} previous={metricRow.get(week.prev)} tag="" options={{ bad: metricRow.bad }} /></span></dd></div>))}
            </dl>
          </button>))}
      </div>
    </section>
  );
}
