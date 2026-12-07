import { useReports } from '../state/ReportsContext';
import { buckets, pLabel, prevPeriod } from '../lib/dataset';
import { num } from '../lib/format';
import type { Trip } from '../lib/types';

const W = 720, H = 250, L = 44, R = 34, T = 28, B = 30;

export function AttendanceChart() {
  const { ds, ui, setUi, cur, prev, go } = useReports();
  /** Month and week points drill down (year → month → week); day points open that day's records. */
  const open = (i: number) => { const b = bk[i]; if (b.drill) setUi({ period: b.drill, page: 1 }); else go('records', {}, b.dr); };
  const bk = buckets(ds, ui.period);
  const pp = prevPeriod(ds, ui.period);
  const pb = prev && pp ? buckets(ds, pp) : null;
  const sum = (l: Trip[], test: (t: Trip) => boolean) => l.filter(test).reduce((s, t) => s + t.memberCount, 0);
  const c = bk.map(b => sum(cur, b.test));
  const p = pb && prev ? bk.map((_, i) => (pb[i] ? sum(prev, pb[i].test) : 0)) : null;
  const mx = Math.max(1, ...c, ...(p ?? []));
  const step = [5, 10, 20, 50, 100, 250, 500, 1000, 2500].find(s => mx / s <= 4) ?? 5000;
  const top = Math.ceil(mx / step) * step, n = bk.length;
  const x = (i: number) => (n > 1 ? L + (i * (W - L - R)) / (n - 1) : W / 2);
  const y = (v: number) => T + (1 - v / top) * (H - T - B);
  const path = (a: number[]) => a.map((v, i) => (i ? 'L' : 'M') + x(i).toFixed(1) + ' ' + y(v).toFixed(1)).join(' ');
  const grid: number[] = [];
  for (let v = 0; v <= top; v += step) grid.push(v);
  const hi = c.indexOf(Math.max(...c));
  const bw = Math.min(60, (W - L - R) / Math.max(1, n - 1));

  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={`Attendees over ${pLabel(ds, ui.period)}`}>
      {grid.map(v => (
        <g key={v}>
          <line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke="var(--line)" />
          <text x={L - 8} y={y(v) + 4} textAnchor="end">{num(v)}</text>
        </g>
      ))}
      {n ? <path d={`${path(c)} L${x(n - 1)} ${y(0)} L${x(0)} ${y(0)} Z`} fill="var(--accent)" opacity=".08" /> : null}
      {p ? <path d={path(p)} fill="none" stroke="var(--muted)" strokeWidth="1.5" strokeDasharray="5 4" opacity=".6" /> : null}
      <path d={path(c)} fill="none" stroke="var(--accent)" strokeWidth="2.5" strokeLinejoin="round" />
      {c.map((v, i) => (
        <g key={i} className="pt" tabIndex={0} role="button" aria-label={`${bk[i].label}: ${v} attendees, ${bk[i].drill ? 'drill down' : 'show records'}`}
          onClick={() => open(i)}
          onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(i); } }}>
          <rect x={x(i) - bw / 2} y={T - 20} width={bw} height={H - T - B + 20} rx="6" />
          <circle cx={x(i)} cy={y(v)} r={i === hi ? 5 : 3.5} fill="var(--accent)" stroke="#fff" strokeWidth="1.5" />
          <text x={x(i)} y={y(v) - 10} textAnchor="middle">{num(v)}</text>
          <text x={x(i)} y={H - 8} textAnchor="middle" style={{ fill: 'var(--muted)', fontWeight: 400 }}>{bk[i].label}</text>
        </g>
      ))}
    </svg>
  );
}
