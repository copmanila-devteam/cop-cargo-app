import type { Agg } from '../lib/types';
import type { Comparison } from '../lib/metrics';
import { isWeekly } from '../lib/dataset';
import { useReports } from '../state/ReportsContext';

export interface DeltaOpts { bad?: boolean; pp?: boolean; abs?: (value: number) => string }

/** Change badge used under KPIs: "↑ 12.0% WoW". */
export function Delta({ current, previous, tag, options = {} }: { current: number; previous: number | null; tag: string; options?: DeltaOpts }) {
  if (previous == null) return <span className="d flat">– {tag}</span>;
  const difference = current - previous;
  if (difference === 0) return <span className="d flat">→ No change {tag}</span>;
  const direction = (difference > 0) !== !!options.bad ? 'up' : 'bad';
  const arrow = difference > 0 ? '↑' : '↓';
  if (options.pp) return <span className={`d ${direction}`}>{arrow} {Math.abs(difference).toFixed(1)} pp {tag}</span>;
  if (options.abs) return <span className={`d ${direction}`}>{arrow} {options.abs(Math.abs(difference))} {tag}</span>;
  if (!previous) return current ? <span className={`d ${options.bad ? 'bad' : 'up'}`}>↑ New {tag}</span> : <span className="d flat">→ 0 {tag}</span>;
  return <span className={`d ${direction}`}>{arrow} {Math.abs((difference / previous) * 100).toFixed(1)}% {tag}</span>;
}

/** WoW + MoM badges for one metric. */
/** MoM is hidden when a single week is selected (weekly drill-down shows WoW only). */
export function Both({ comparison, metric, options }: { comparison: Comparison; metric: keyof Agg | ((totals: Agg) => number); options?: DeltaOpts }) {
  const { ui } = useReports();
  const valueOf = (totals: Agg | null) => (totals ? (typeof metric === 'function' ? metric(totals) : totals[metric]) : null);
  return (
    <div className="dd">
      <Delta current={valueOf(comparison.w[0])!} previous={valueOf(comparison.w[1])} tag="WoW" options={options} />
      {isWeekly(ui.period) ? null : <Delta current={valueOf(comparison.m[0])!} previous={comparison.m[1] ? valueOf(comparison.m[1]) : null} tag="MoM" options={options} />}
    </div>
  );
}

/** Current vs previous period badge in the chart legend. */
export function PeriodDelta({ current, previous, tag }: { current: number; previous: number | null; tag: string }) {
  if (previous == null) return null;
  const difference = current - previous;
  if (!previous) return current ? <span className="difference up">New this period</span> : null;
  if (difference === 0) return <span className="difference flat">→ No change {tag}</span>;
  return <span className={`difference ${difference > 0 ? 'up' : 'down'}`}>{difference > 0 ? '↑' : '↓'} {Math.abs((difference / previous) * 100).toFixed(1)}% {tag}</span>;
}
