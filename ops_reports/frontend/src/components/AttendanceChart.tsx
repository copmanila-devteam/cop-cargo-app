import { useReports } from '../state/ReportsContext';
import { buckets, pLabel, prevPeriod } from '../lib/dataset';
import { num } from '../lib/format';
import type { Trip } from '../lib/types';

const CHART_WIDTH = 720, CHART_HEIGHT = 250, PAD_LEFT = 44, PAD_RIGHT = 34, PAD_TOP = 28, PAD_BOTTOM = 30;

export function AttendanceChart() {
  const { dataset, ui, setUi, currentTrips: cur, previousTrips: prev, go } = useReports();
  /** Month and week points drill down (year → month → week); day points open that day's records. */
  const open = (index: number) => { const bucket = periodBuckets[index]; if (bucket.drill) setUi({ period: bucket.drill, page: 1 }); else go('records', {}, bucket.dr); };
  const periodBuckets = buckets(dataset, ui.period);
  const previousPeriod = prevPeriod(dataset, ui.period);
  const previousBuckets = prev && previousPeriod ? buckets(dataset, previousPeriod) : null;
  const sum = (trips: Trip[], test: (trip: Trip) => boolean) => trips.filter(test).reduce((total, trip) => total + trip.memberCount, 0);
  const currentValues = periodBuckets.map(bucket => sum(cur, bucket.test));
  const previousValues = previousBuckets && prev ? periodBuckets.map((_, index) => (previousBuckets[index] ? sum(prev, previousBuckets[index].test) : 0)) : null;
  const largest = Math.max(1, ...currentValues, ...(previousValues ?? []));
  const step = [5, 10, 20, 50, 100, 250, 500, 1000, 2500].find(candidate => largest / candidate <= 4) ?? 5000;
  const top = Math.ceil(largest / step) * step, bucketCount = periodBuckets.length;
  const xOf = (index: number) => (bucketCount > 1 ? PAD_LEFT + (index * (CHART_WIDTH - PAD_LEFT - PAD_RIGHT)) / (bucketCount - 1) : CHART_WIDTH / 2);
  const yOf = (value: number) => PAD_TOP + (1 - value / top) * (CHART_HEIGHT - PAD_TOP - PAD_BOTTOM);
  const path = (values: number[]) => values.map((value, index) => (index ? 'L' : 'M') + xOf(index).toFixed(1) + ' ' + yOf(value).toFixed(1)).join(' ');
  const grid: number[] = [];
  for (let value = 0; value <= top; value += step) grid.push(value);
  const peakIndex = currentValues.indexOf(Math.max(...currentValues));
  const bandWidth = Math.min(60, (CHART_WIDTH - PAD_LEFT - PAD_RIGHT) / Math.max(1, bucketCount - 1));

  return (
    <>
    <svg viewBox={`0 0 ${CHART_WIDTH} ${CHART_HEIGHT}`} width="100%" role="img" aria-label={`Attendees over ${pLabel(dataset, ui.period)}`}>
      {grid.map(value => (
        <g key={value}>
          <line x1={PAD_LEFT} x2={CHART_WIDTH - PAD_RIGHT} y1={yOf(value)} y2={yOf(value)} stroke="var(--line)" />
          <text x={PAD_LEFT - 8} y={yOf(value) + 4} textAnchor="end">{num(value)}</text>
        </g>
      ))}
      {bucketCount ? <path d={`${path(currentValues)} L${xOf(bucketCount - 1)} ${yOf(0)} L${xOf(0)} ${yOf(0)} Z`} fill="var(--accent)" opacity=".08" /> : null}
      {previousValues ? <path d={path(previousValues)} fill="none" stroke="var(--muted)" strokeWidth="1.5" strokeDasharray="5 4" opacity=".6" /> : null}
      <path d={path(currentValues)} fill="none" stroke="var(--accent)" strokeWidth="2.5" strokeLinejoin="round" />
      {currentValues.map((value, index) => (
        <g key={index} className="pt" tabIndex={0} role="button" aria-label={`${periodBuckets[index].label}: ${value} attendees, ${periodBuckets[index].drill ? 'drill down' : 'show records'}`}
          onClick={() => open(index)}
          onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); open(index); } }}>
          <rect x={xOf(index) - bandWidth / 2} y={PAD_TOP - 20} width={bandWidth} height={CHART_HEIGHT - PAD_TOP - PAD_BOTTOM + 20} rx="6" />
          <circle cx={xOf(index)} cy={yOf(value)} r={index === peakIndex ? 5 : 3.5} fill="var(--accent)" stroke="#fff" strokeWidth="1.5" />
          <text x={xOf(index)} y={yOf(value) - 10} textAnchor="middle">{num(value)}</text>
          <text x={xOf(index)} y={CHART_HEIGHT - 8} textAnchor="middle" style={{ fill: 'var(--muted)', fontWeight: 400 }}>{periodBuckets[index].label}</text>
        </g>
      ))}
    </svg>
    <button type="button" className="full-screen-button" data-full-screen="previous">Full screen</button>
    </>
  );
}
