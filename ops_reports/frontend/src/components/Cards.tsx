import { useReports } from '../state/ReportsContext';
import type { Agg, RecordFilter, Trip, View } from '../lib/types';
import { approvalCounts, gapRate, gapTone, payRate, seatUse, sumMembers, tone, trend } from '../lib/metrics';
import { num, pct, peso, peso2 } from '../lib/format';
import { VIEWER } from '../lib/api';
import { canSeeAmounts } from '../lib/roles';
import { pLabel, prevPeriod } from '../lib/dataset';
import { Both, PeriodDelta } from './Deltas';
import { Carousel } from './Carousel';

/* ---------- KPI row ---------- */
/**
 * Props for a KPI Tile component.
 * Single-letter prop names preserved for backward compatibility,
 * but documented for better readability.
 */
interface TileProps {
  /** Display label shown above the KPI value */
  l: string;
  /** The main numeric value or React node to display */
  n: React.ReactNode;
  /** Additional details shown below the number (often a React component) */
  d: React.ReactNode;
  /** Subtitle text shown below the number for additional context */
  s: string;
  /** Target view to navigate to when the tile is clicked */
  view: View;
  /** Optional filter to apply (e.g., for unpaid flag filtering) */
  f?: RecordFilter;
  /** CSS class for status styling (trend direction, good/warn/bad) */
  st: string;
}
/** Tile component that displays a key performance indicator */
function Tile(props: TileProps) {
  const { go } = useReports();
  return (
    <button className={`card kpi ${props.st}`} onClick={() => go(props.view, props.f)}>
      <div className="l">{props.l}<i>View</i></div>
      <div className="n">{props.n}</div>
      {props.d}
      <div className="s">{props.s}</div>
    </button>
  );
}

export function Kpis() {
  /** Aggregated trip/attendance data from the cashier system */
  const { currentTotals: totals, previousTotals: p, comparison: C, dataset, ui, settings, scope } = useReports();
  /** Whether the unpaid rule is set to 'short' (released below subsidy) */
  const unpaidRuleIsShort = settings.unpaid === 'short';
  const money = canSeeAmounts(VIEWER);
  /** Approval counts for the current period and scope */
  const approvalTotals = approvalCounts(dataset, ui.period, scope);
  /** Previous period info */
  const previousPeriodInfo = prevPeriod(dataset, ui.period);
  /** Approval counts for the previous period */
  const apPrev = previousPeriodInfo ? approvalCounts(dataset, previousPeriodInfo, scope) : null;
  /** Number of campuses within the current filter */
  const campusCount = dataset.campuses.filter(campus => ui.campus === 'All' || campus === ui.campus).length;

  return (
    <Carousel label="Key figures">
      <Tile l="CarGo groups / trips" n={num(totals.trips)} d={<Both C={C} k="trips" />}
        s={(p ? num(p.trips) + ' previous · ' : '') + campusCount + ' campuses'} view="records" st={trend(C.w[0].trips, C.w[1].trips)} />
      <Tile l="Total attendees" n={num(totals.att)} d={<Both C={C} k="att" />}
        s={p ? num(p.att) + ' previous · ' + (totals.att >= p.att ? '+' : '') + num(totals.att - p.att) + ' people' : 'members transported'}
        view="campuses" st={trend(C.w[0].att, C.w[1].att)} />
      {money ? <Tile l="Subsidy paid" n={peso(totals.released)} d={<Both C={C} k="released" />}
        s={totals.paidN + ' payouts · of ' + totals.trips + ' requested'} view="payouts" st={tone(totals.trips ? payRate(totals) : 100)} /> : null}
      {money ? <Tile l="Unpaid subsidy" n={<span className="w">{peso(totals.unpaidAmt)}</span>} d={<Both C={C} k="unpaidAmt" o={{ bad: true }} />}
        s={totals.unpaidN + (unpaidRuleIsShort ? ' payouts released below the subsidy amount' : ' payouts with nothing released')}
        view="records" f={{ flag: unpaidRuleIsShort ? 'short' : 'zero' }} st={gapTone(gapRate(totals))} /> : null}
      <Tile l="Leaders attending" n={num(totals.leaders)} d={<Both C={C} k="leaders" />}
        s={(p ? p.leaders + ' previous · ' : '') + dataset.services.length + ' services'} view="leaders" st={trend(C.w[0].leaders, C.w[1].leaders)} />
      <Tile l="Booking approvals" n={num(approvalTotals.approved)} d={apPrev ? <PeriodDelta c={approvalTotals.approved} p={apPrev.approved} tag={ui.period[0] === 'w' ? 'WoW' : 'MoM'} /> : null}
        s={approvalTotals.known ? `${num(approvalTotals.pending)} pending · ${num(approvalTotals.rejected)} rejected · ${approvalTotals.rate.toFixed(0)}% approved` : 'Pending and rejected are not in this export'}
        view="records" st={approvalTotals.known && approvalTotals.submitted ? tone(approvalTotals.rate) : 'flat'} />
    </Carousel>
  );
}

/* ---------- Ratio strip ---------- */
export function Strip() {
  const { currentTotals: a, comparison: C, go, currentTrips: cur } = useReports();
  const seats = seatUse(cur);
  const pa = (totals: Agg) => (totals.att ? totals.released / totals.att : 0);
  const qa = (totals: Agg) => (totals.att ? totals.requested / totals.att : 0);
  const mt = (totals: Agg) => (totals.trips ? totals.att / totals.trips : 0);
  const money = canSeeAmounts(VIEWER);
  return (
    <Carousel label="Ratios">
      {seats.known
        ? <button className="card stat" onClick={() => go('vehicles')}><span>Seat utilization</span><b className={`t-${tone(seats.rate)}`}>{seats.rate.toFixed(1)}%</b><em>{num(seats.filled)} of {num(seats.offered)} seats filled</em></button>
        : <button className="card stat" onClick={() => go('campuses')}><span>Attendees / trip</span><b>{mt(a).toFixed(1)}</b><Both C={C} k={mt} o={{ abs: value => value.toFixed(1) }} /></button>}
      {money ? <button className="card stat" onClick={() => go('records', { flag: 'paid' })}><span>Payment rate</span><b className={`t-${tone(payRate(a))}`}>{pct(a.paidN, a.trips)}</b><Both C={C} k={payRate} o={{ pp: true }} /></button> : null}
      {money ? <button className="card stat" onClick={() => go('campuses')}><span>Released / attendee</span><b>{peso2(pa(a))}</b><Both C={C} k={pa} o={{ abs: peso2 }} /></button> : null}
      {money ? <button className="card stat" onClick={() => go('campuses')}><span>Requested / attendee</span><b>{peso2(qa(a))}</b><Both C={C} k={qa} o={{ abs: peso2 }} /></button> : null}
      {money ? <button className="card stat" onClick={() => go('records', { flag: 'zero' })}><span>Unreleased gap</span><b className={`t-${gapTone(gapRate(a))}`}>{peso(a.unpaidAmt)}</b>
        <em className="w">{pct(a.unpaidAmt, a.requested)} of requested</em><Both C={C} k="unpaidAmt" o={{ bad: true, abs: peso }} /></button> : null}
    </Carousel>
  );
}

/* ---------- Vehicles ---------- */
const OP = [1, 0.62, 0.4, 0.25, 0.16, 0.1];
export function VehicleCard() {
  const { currentTrips: cur, dataset, go } = useReports();
  const grandTotals = cur.length || 1;
  const att = sumMembers(cur);
  const seats = seatUse(cur);
  const rows = dataset.vehicles.map(value => [value, cur.filter(trip => trip.vehicle === value).length] as const).filter(x => x[1]).sort((first, second) => second[1] - first[1]);
  return (
    <div className="card">
      <div className="hd"><div><h2>How campuses get there</h2><p className="sub">{cur.length} vehicle bookings / rentals · one booking per trip</p></div>
        <button className="go up" onClick={() => go('vehicles')}>By campus</button></div>
      <div className="stack">{rows.map(([value, n], index) => <i key={value} style={{ flex: n, opacity: OP[index] ?? 0.1 }} />)}</div>
      <div className="vl">{rows.map(([value, n], index) => (
        <button key={value} onClick={() => go('records', { vehicle: value })}>
          <span><i style={{ opacity: OP[index] ?? 0.1 }} />{value} {index ? null : <span className="pill">Most used</span>}</span>
          <span>{n} bookings</span><span className="m">{Math.round((n / grandTotals) * 100)}%</span>
        </button>
      ))}</div>
      <div className="note"><span>{seats.known ? `${num(seats.filled)} attendees / ${num(seats.offered)} offered seats` : `${num(att)} attendees across ${cur.length} bookings`}</span><b>{seats.known ? `${seats.rate.toFixed(0)}% utilized · ${num(seats.empty)} seats unfilled` : `${cur.length ? (att / cur.length).toFixed(1) : '0'} per booking`}</b></div>
    </div>
  );
}

/* ---------- Leaders per service ---------- */
export function ServiceCard() {
  const { currentTrips: cur, previousTrips: prev, dataset, ui, currentTotals: totals, go } = useReports();
  const L = (trips: Trip[]) => new Set(trips.map(trip => trip.driverName)).size;
  const rows = dataset.services
    .map(s => [s, L(cur.filter(trip => trip.serviceCode === s)), prev ? L(prev.filter(trip => trip.serviceCode === s)) : null] as const)
    .filter(x => x[1] || x[2]).sort((first, second) => second[1] - first[1]);
  const mx = Math.max(1, ...rows.map(r => Math.max(r[1], r[2] ?? 0)));
  const top = rows[0];
  const pp = prevPeriod(dataset, ui.period);
  return (
    <div className="card">
      <div className="hd"><div><h2>Leaders showing up</h2><p className="sub">{totals.leaders} leaders attending · counted once per service</p></div>
        <button className="go up" onClick={() => go('leaders')}>By leader</button></div>
      <div className="lg"><span><i />{pLabel(dataset, ui.period)}</span>{prev && pp ? <span><i className="p" />{pLabel(dataset, pp)}</span> : null}</div>
      <div className="sv">{rows.map(([s, c, p]) => (
        <button key={s} onClick={() => go('records', { service: s })}>
          <span>{s}</span>
          <span className="bars"><i style={{ width: (c / mx) * 100 + '%' }} />{p != null ? <i className="p" style={{ width: (p / mx) * 100 + '%' }} /> : null}</span>
          <span className="v"><b>{c}{p != null ? ' / ' + p : ''}</b>
            {p ? <em className={c > p ? 'up' : c < p ? 'down' : ''}>{c >= p ? '+' : ''}{(((c - p) / p) * 100).toFixed(1)}%</em> : null}</span>
        </button>
      ))}</div>
      {top ? <div className="note ok"><span>↗ {top[0]} leads with {top[1]} leaders{top[2] != null ? ` · ${top[1] >= top[2] ? '+' : ''}${top[1] - top[2]} vs. previous` : ''}</span></div> : null}
    </div>
  );
}
