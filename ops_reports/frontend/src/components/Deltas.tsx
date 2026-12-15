import type { Agg } from '../lib/types';
import type { Comparison } from '../lib/metrics';
import { isWeekly } from '../lib/dataset';
import { useReports } from '../state/ReportsContext';

export interface DeltaOpts { bad?: boolean; pp?: boolean; abs?: (value: number) => string }

/** Change badge used under KPIs: "↑ 12.0% WoW". */
export function Delta({ c, p, tag, o = {} }: { c: number; p: number | null; tag: string; o?: DeltaOpts }) {
  if (p == null) return <span className="d flat">– {tag}</span>;
  const d = c - p;
  if (d === 0) return <span className="d flat">→ No change {tag}</span>;
  const g = (d > 0) !== !!o.bad ? 'up' : 'bad';
  const arrow = d > 0 ? '↑' : '↓';
  if (o.pp) return <span className={`d ${g}`}>{arrow} {Math.abs(d).toFixed(1)} pp {tag}</span>;
  if (o.abs) return <span className={`d ${g}`}>{arrow} {o.abs(Math.abs(d))} {tag}</span>;
  if (!p) return c ? <span className={`d ${o.bad ? 'bad' : 'up'}`}>↑ New {tag}</span> : <span className="d flat">→ 0 {tag}</span>;
  return <span className={`d ${g}`}>{arrow} {Math.abs((d / p) * 100).toFixed(1)}% {tag}</span>;
}

/** WoW + MoM badges for one metric. */
/** MoM is hidden when a single week is selected (weekly drill-down shows WoW only). */
export function Both({ C, k, o }: { C: Comparison; k: keyof Agg | ((totals: Agg) => number); o?: DeltaOpts }) {
  const { ui } = useReports();
  const g = (x: Agg | null) => (x ? (typeof k === 'function' ? k(x) : x[k]) : null);
  return (
    <div className="dd">
      <Delta c={g(C.w[0])!} p={g(C.w[1])} tag="WoW" o={o} />
      {isWeekly(ui.period) ? null : <Delta c={g(C.m[0])!} p={C.m[1] ? g(C.m[1]) : null} tag="MoM" o={o} />}
    </div>
  );
}

/** Current vs previous period badge in the chart legend. */
export function PeriodDelta({ c, p, tag }: { c: number; p: number | null; tag: string }) {
  if (p == null) return null;
  const d = c - p;
  if (!p) return c ? <span className="d up">New this period</span> : null;
  if (d === 0) return <span className="d flat">→ No change {tag}</span>;
  return <span className={`d ${d > 0 ? 'up' : 'down'}`}>{d > 0 ? '↑' : '↓'} {Math.abs((d / p) * 100).toFixed(1)}% {tag}</span>;
}
