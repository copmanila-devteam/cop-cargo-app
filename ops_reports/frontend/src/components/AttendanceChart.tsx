import { useReports } from '../state/ReportsContext';
import { buckets, pLabel, prevPeriod } from '../lib/dataset';
import { num } from '../lib/format';
import type { Trip } from '../lib/types';

const W = 720, H = 250, L = 44, R = 34, T = 28, B = 30;

export function AttendanceChart() {
  const { dataset, ui, setUi, currentTrips: cur, previousTrips: prev, go } = useReports();
  /** Month and week points drill down (year → month → week); day points open that day's records. */
  const open = (index: number) => { const bucket = bk[index]; if (bucket.drill) setUi({ period: bucket.drill, page: 1 }); else go('records', {}, bucket.dr); };
  const bk = buckets(dataset, ui.period);
  const pp = prevPeriod(dataset, ui.period);
  const pb = prev && pp ? buckets(dataset, pp) : null;
  const sum = (trips: Trip[], test: (trip: Trip) => boolean) => trips.filter(test).reduce((s, trip) => s + trip.memberCount, 0);
  const c = bk.map(bucket => sum(cur, bucket.test));
  const p = pb && prev ? bk.map((_, index) => (pb[index] ? sum(prev, pb[index].test) : 0)) : null;
  const mx = Math.max(1, ...c, ...(p ?? []));
  const step = [5, 10, 20, 50, 100, 250, 500, 1000, 2500].find(s => mx / s <= 4) ?? 5000;
  const top = Math.ceil(mx / step) * step, n = bk.length;
  const x = (index: number) => (n > 1 ? L + (index * (W - L - R)) / (n - 1) : W / 2);
  const y = (value: number) => T + (1 - value / top) * (H - T - B);
  const path = (a: number[]) => a.map((value, index) => (index ? 'L' : 'M') + x(index).toFixed(1) + ' ' + y(value).toFixed(1)).join(' ');
  const grid: number[] = [];
  for (let value = 0; value <= top; value += step) grid.push(value);
  const hi = c.indexOf(Math.max(...c));
  const bw = Math.min(60, (W - L - R) / Math.max(1, n - 1));

  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label={`Attendees over ${pLabel(dataset, ui.period)}`}>
      {grid.map(value => (
        <g key={value}>
          <line x1={L} x2={W - R} y1={y(value)} y2={y(value)} stroke="var(--line)" />
          <text x={L - 8} y={y(value) + 4} textAnchor="end">{num(value)}</text>
        </g>
      ))}
      {n ? <path d={`${path(c)} L${x(n - 1)} ${y(0)} L${x(0)} ${y(0)} Z`} fill="var(--accent)" opacity=".08" /> : null}
      {p ? <path d={path(p)} fill="none" stroke="var(--muted)" strokeWidth="1.5" strokeDasharray="5 4" opacity=".6" /> : null}
      <path d={path(c)} fill="none" stroke="var(--accent)" strokeWidth="2.5" strokeLinejoin="round" />
      {c.map((value, index) => (
        <g key={index} className="pt" tabIndex={0} role="button" aria-label={`${bk[index].label}: ${value} attendees, ${bk[index].drill ? 'drill down' : 'show records'}`}
          onClick={() => open(index)}
          onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); open(index); } }}>
          <rect x={x(index) - bw / 2} y={T - 20} width={bw} height={H - T - B + 20} rx="6" />
          <circle cx={x(index)} cy={y(value)} r={index === hi ? 5 : 3.5} fill="var(--accent)" stroke="#fff" strokeWidth="1.5" />
          <text x={x(index)} y={y(value) - 10} textAnchor="middle">{num(value)}</text>
          <text x={x(index)} y={H - 8} textAnchor="middle" style={{ fill: 'var(--muted)', fontWeight: 400 }}>{bk[index].label}</text>
        </g>
      ))}
    </svg>
  );
}
