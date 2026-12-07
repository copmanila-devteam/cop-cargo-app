import { useReports } from '../state/ReportsContext';
import { weeklyWindow } from '../lib/metrics';
import { wkLabel, num, peso } from '../lib/format';
import { VIEWER } from '../lib/api';
import { canSeeAmounts } from '../lib/roles';
import { isoWeek } from '../lib/email';
import { Delta } from './Deltas';

/** Standard WoW coverage: the last three weeks side by side, each compared with the week before it. */
export function WeeklyTrend() {
  const { ds, ui, scope, settings, go } = useReports();
  const weeks = weeklyWindow(ds, ui.period, scope, settings.unpaid);
  const money = canSeeAmounts(VIEWER);
  const all: { label: string; get: (a: import('../lib/types').Agg) => number; fmt: (n: number) => string; bad?: boolean }[] = [
    { label: 'Trips', get: a => a.trips, fmt: num },
    { label: 'Attendees', get: a => a.att, fmt: num },
    { label: 'Released', get: a => a.released, fmt: peso },
    { label: 'Unpaid', get: a => a.unpaidAmt, fmt: peso, bad: true },
  ];
  const rows = all.filter(r => money || (r.label !== 'Released' && r.label !== 'Unpaid'));
  return (
    <section className="sec" aria-label="Last three weeks">
      <div className="hd"><div><h2>Last 3 weeks</h2><p className="sub">Week on week: each week is compared with the one before it.</p></div></div>
      <div className="grid g3">
        {weeks.map((w, i) => (
          <button key={w.weekStart} className="card wk" onClick={() => go('records', {}, { d0: w.weekStart, d1: new Date(Date.parse(w.weekStart) + 6 * 864e5).toISOString().slice(0, 10) })}>
            <div className="l"><b>Week {isoWeek(w.weekStart)}</b>{i === weeks.length - 1 ? <span className="pill">Latest</span> : null}</div>
            <div className="sub">{wkLabel(w.weekStart)}</div>
            <dl>{rows.map(r => (
              <div key={r.label}><dt>{r.label}</dt><dd><b>{r.fmt(r.get(w.a))}</b><Delta c={r.get(w.a)} p={r.get(w.prev)} tag="WoW" o={{ bad: r.bad }} /></dd></div>))}
            </dl>
          </button>))}
      </div>
    </section>
  );
}
