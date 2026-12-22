import type { SignInGraph, SignInShare } from '../lib/api';
import { num } from '../lib/format';
import { dayBars, shortDay } from '../lib/signInChart';

const CHART_WIDTH = 720;
const CHART_HEIGHT = 220;
const LEFT_ROOM = 36;
const BOTTOM_ROOM = 24;
const TOP_ROOM = 8;
const PLOT_WIDTH = CHART_WIDTH - LEFT_ROOM;
const PLOT_HEIGHT = CHART_HEIGHT - BOTTOM_ROOM - TOP_ROOM;
/** A date label under every fifth bar keeps the labels from touching. */
const DAY_LABEL_EVERY = 5;

/** Sign-ins and failed tries for each day. Failed tries are hatched as well as coloured, so they can be told apart without colour. */
function DailyChart({ graph, recentDays }: { graph: SignInGraph; recentDays: number }) {
  const { bars, top } = dayBars(graph.daily, PLOT_WIDTH, PLOT_HEIGHT);
  const signedInTotal = graph.daily.reduce((total, day) => total + day.signed_in, 0);
  const failedTotal = graph.daily.reduce((total, day) => total + day.failed, 0);
  if (!signedInTotal && !failedTotal) return <div className="empty">No sign-in tries in the last {recentDays} days.</div>;
  return (
    <>
      <svg className="signin-chart" viewBox={`0 0 ${CHART_WIDTH} ${CHART_HEIGHT}`} role="img"
        aria-label={`Sign-ins for each of the last ${recentDays} days: ${num(signedInTotal)} signed in, ${num(failedTotal)} failed. The numbers are in the table below.`}>
        <defs><pattern id="failed-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
          <rect width="6" height="6" className="failed-fill" /><line x1="0" y1="0" x2="0" y2="6" className="failed-line" /></pattern></defs>
        {[0, top / 2, top].map(gridValue => {
          const y = TOP_ROOM + PLOT_HEIGHT - (gridValue / top) * PLOT_HEIGHT;
          return <g key={gridValue}><line x1={LEFT_ROOM} x2={CHART_WIDTH} y1={y} y2={y} className="grid-line" /><text x={LEFT_ROOM - 6} y={y + 4} textAnchor="end" className="axis-text">{num(gridValue)}</text></g>;
        })}
        {bars.map((bar, index) => (
          <g key={bar.day} transform={`translate(${LEFT_ROOM},${TOP_ROOM})`}>
            <title>{`${shortDay(bar.day)}: ${num(bar.signedIn)} signed in, ${num(bar.failed)} failed`}</title>
            {/* A see-through full-height area, so the day is easy to point at even when its bar is short. */}
            <rect x={bar.x - 2} y={0} width={bar.width + 4} height={PLOT_HEIGHT} fill="transparent" />
            {bar.signedIn ? <rect x={bar.x} y={bar.signedInY} width={bar.width} height={bar.signedInHeight} rx={2} className="signed-in-bar" /> : null}
            {bar.failed ? <rect x={bar.x} y={bar.failedY} width={bar.width} height={bar.failedHeight} rx={2} fill="url(#failed-hatch)" /> : null}
            {index % DAY_LABEL_EVERY === 0 ? <text x={bar.x + bar.width / 2} y={PLOT_HEIGHT + 16} textAnchor="middle" className="axis-text">{shortDay(bar.day)}</text> : null}
          </g>))}
      </svg>
      <button type="button" className="full-screen-button" data-full-screen="previous">Full screen</button>
      <div className="chart-legend"><span><i className="swatch signed-in" />Signed in · {num(signedInTotal)}</span><span><i className="swatch failed" />Failed · {num(failedTotal)}</span></div>
      <details className="chart-numbers"><summary>Show the numbers</summary>
        <div className="scroll"><table data-row-details="off"><thead><tr><th className="l">Day</th><th>Signed in</th><th>Failed</th></tr></thead><tbody>
          {graph.daily.filter(day => day.signed_in || day.failed).map(day => <tr key={day.day}><td className="l">{shortDay(day.day)}</td><td>{num(day.signed_in)}</td><td>{num(day.failed)}</td></tr>)}
        </tbody></table></div></details>
    </>
  );
}

/** One list of bars: what share of the sign-ins each browser, system or device had. The count is written beside every bar. */
function ShareBars({ title, rows }: { title: string; rows: SignInShare[] }) {
  const total = rows.reduce((sum, row) => sum + row.count, 0);
  const biggest = Math.max(1, ...rows.map(row => row.count));
  return (
    <div className="card">
      <div className="hd"><div><h2>{title}</h2></div></div>
      {rows.length ? <ul className="share-bars">{rows.map(row => (
        <li key={row.name} title={`${row.name}: ${num(row.count)} of ${num(total)} sign-ins`}>
          <span className="share-name">{row.name}</span>
          <span className="share-count">{num(row.count)} · {Math.round((row.count / total) * 100)}%</span>
          <span className="share-track"><i style={{ width: `${(row.count / biggest) * 100}%` }} /></span>
        </li>))}</ul> : <div className="empty">Nothing recorded yet.</div>}
    </div>
  );
}

/** The graphs at the top of the Sign-ins page. */
export function SignInCharts({ graph, recentDays }: { graph: SignInGraph; recentDays: number }) {
  return (
    <>
      <div className="card">
        <div className="hd"><div><h2>Sign-ins each day</h2><p className="sub">The last {recentDays} days. Point at a bar to see that day.</p></div></div>
        <DailyChart graph={graph} recentDays={recentDays} />
      </div>
      <div className="grid g3">
        <ShareBars title="Browsers" rows={graph.browsers} />
        <ShareBars title="Systems" rows={graph.systems} />
        <ShareBars title="Devices" rows={graph.devices} />
      </div>
    </>
  );
}
