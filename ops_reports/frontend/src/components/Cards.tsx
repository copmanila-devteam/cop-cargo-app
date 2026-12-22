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
  const { currentTotals: totals, previousTotals, comparison, dataset, ui, settings, scope } = useReports();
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
      <Tile l="CarGo groups / trips" n={num(totals.trips)} d={<Both comparison={comparison} metric="trips" />}
        s={(previousTotals ? num(previousTotals.trips) + ' previous · ' : '') + campusCount + ' campuses'} view="records" st={trend(comparison.w[0].trips, comparison.w[1].trips)} />
      <Tile l="Total attendees" n={num(totals.att)} d={<Both comparison={comparison} metric="att" />}
        s={previousTotals ? num(previousTotals.att) + ' previous · ' + (totals.att >= previousTotals.att ? '+' : '') + num(totals.att - previousTotals.att) + ' people' : 'members transported'}
        view="campuses" st={trend(comparison.w[0].att, comparison.w[1].att)} />
      {money ? <Tile l="Subsidy paid" n={peso(totals.released)} d={<Both comparison={comparison} metric="released" />}
        s={totals.paidN + ' payouts · of ' + totals.trips + ' requested'} view="payouts" st={tone(totals.trips ? payRate(totals) : 100)} /> : null}
      {money ? <Tile l="Unpaid subsidy" n={<span className="w">{peso(totals.unpaidAmt)}</span>} d={<Both comparison={comparison} metric="unpaidAmt" options={{ bad: true }} />}
        s={totals.unpaidN + (unpaidRuleIsShort ? ' payouts released below the subsidy amount' : ' payouts with nothing released')}
        view="records" f={{ flag: unpaidRuleIsShort ? 'short' : 'zero' }} st={gapTone(gapRate(totals))} /> : null}
      <Tile l="Leaders attending" n={num(totals.leaders)} d={<Both comparison={comparison} metric="leaders" />}
        s={(previousTotals ? previousTotals.leaders + ' previous · ' : '') + dataset.services.length + ' services'} view="leaders" st={trend(comparison.w[0].leaders, comparison.w[1].leaders)} />
      <Tile l="Booking approvals" n={num(approvalTotals.approved)} d={apPrev ? <PeriodDelta current={approvalTotals.approved} previous={apPrev.approved} tag={ui.period[0] === 'w' ? 'WoW' : 'MoM'} /> : null}
        s={approvalTotals.known ? `${num(approvalTotals.pending)} pending · ${num(approvalTotals.rejected)} rejected · ${approvalTotals.rate.toFixed(0)}% approved` : 'Pending and rejected are not in this export'}
        view="records" st={approvalTotals.known && approvalTotals.submitted ? tone(approvalTotals.rate) : 'flat'} />
    </Carousel>
  );
}

/* ---------- Ratio strip ---------- */
export function Strip() {
  const { currentTotals, comparison, go, currentTrips } = useReports();
  const seats = seatUse(currentTrips);
  const releasedPerMember = (totals: Agg) => (totals.att ? totals.released / totals.att : 0);
  const requestedPerMember = (totals: Agg) => (totals.att ? totals.requested / totals.att : 0);
  const membersPerTrip = (totals: Agg) => (totals.trips ? totals.att / totals.trips : 0);
  const money = canSeeAmounts(VIEWER);
  return (
    <Carousel label="Ratios">
      {seats.known
        ? <button className="card stat" onClick={() => go('vehicles')}><span>Seat utilization</span><b className={`t-${tone(seats.rate)}`}>{seats.rate.toFixed(1)}%</b><em>{num(seats.filled)} of {num(seats.offered)} seats filled</em></button>
        : <button className="card stat" onClick={() => go('campuses')}><span>Attendees / trip</span><b>{membersPerTrip(currentTotals).toFixed(1)}</b><Both comparison={comparison} metric={membersPerTrip} options={{ abs: value => value.toFixed(1) }} /></button>}
      {money ? <button className="card stat" onClick={() => go('records', { flag: 'paid' })}><span>Payment rate</span><b className={`t-${tone(payRate(currentTotals))}`}>{pct(currentTotals.paidN, currentTotals.trips)}</b><Both comparison={comparison} metric={payRate} options={{ pp: true }} /></button> : null}
      {money ? <button className="card stat" onClick={() => go('campuses')}><span>Released / attendee</span><b>{peso2(releasedPerMember(currentTotals))}</b><Both comparison={comparison} metric={releasedPerMember} options={{ abs: peso2 }} /></button> : null}
      {money ? <button className="card stat" onClick={() => go('campuses')}><span>Requested / attendee</span><b>{peso2(requestedPerMember(currentTotals))}</b><Both comparison={comparison} metric={requestedPerMember} options={{ abs: peso2 }} /></button> : null}
      {money ? <button className="card stat" onClick={() => go('records', { flag: 'zero' })}><span>Unreleased gap</span><b className={`t-${gapTone(gapRate(currentTotals))}`}>{peso(currentTotals.unpaidAmt)}</b>
        <em className="w">{pct(currentTotals.unpaidAmt, currentTotals.requested)} of requested</em><Both comparison={comparison} metric="unpaidAmt" options={{ bad: true, abs: peso }} /></button> : null}
    </Carousel>
  );
}

/* ---------- Vehicles ---------- */
const STACK_OPACITY = [1, 0.62, 0.4, 0.25, 0.16, 0.1];
export function VehicleCard() {
  const { currentTrips, dataset, go } = useReports();
  const grandTotals = currentTrips.length || 1;
  const att = sumMembers(currentTrips);
  const seats = seatUse(currentTrips);
  const rows = dataset.vehicles.map(value => [value, currentTrips.filter(trip => trip.vehicle === value).length] as const).filter(([, tripCount]) => tripCount).sort((first, second) => second[1] - first[1]);
  return (
    <div className="card">
      <div className="hd"><div><h2>How campuses get there</h2><p className="sub">{currentTrips.length} vehicle bookings / rentals · one booking per trip</p></div>
        <button className="go up" onClick={() => go('vehicles')}>By campus</button></div>
      <div className="stack">{rows.map(([value, tripCount], index) => <i key={value} style={{ flex: tripCount, opacity: STACK_OPACITY[index] ?? 0.1 }} />)}</div>
      <div className="vl">{rows.map(([value, tripCount], index) => (
        <button key={value} onClick={() => go('records', { vehicle: value })}>
          <span><i style={{ opacity: STACK_OPACITY[index] ?? 0.1 }} />{value} {index ? null : <span className="pill">Most used</span>}</span>
          <span>{tripCount} bookings</span><span className="m">{Math.round((tripCount / grandTotals) * 100)}%</span>
        </button>
      ))}</div>
      <div className="note"><span>{seats.known ? `${num(seats.filled)} attendees / ${num(seats.offered)} offered seats` : `${num(att)} attendees across ${currentTrips.length} bookings`}</span><b>{seats.known ? `${seats.rate.toFixed(0)}% utilized · ${num(seats.empty)} seats unfilled` : `${currentTrips.length ? (att / currentTrips.length).toFixed(1) : '0'} per booking`}</b></div>
    </div>
  );
}

/* ---------- Leaders per service ---------- */
export function ServiceCard() {
  const { currentTrips, previousTrips, dataset, ui, currentTotals, go } = useReports();
  const leaderCount = (trips: Trip[]) => new Set(trips.map(trip => trip.driverName)).size;
  const rows = dataset.services
    .map(service => [service, leaderCount(currentTrips.filter(trip => trip.serviceCode === service)), previousTrips ? leaderCount(previousTrips.filter(trip => trip.serviceCode === service)) : null] as const)
    .filter(row => row[1] || row[2]).sort((first, second) => second[1] - first[1]);
  const mostLeaders = Math.max(1, ...rows.map(row => Math.max(row[1], row[2] ?? 0)));
  const top = rows[0];
  const previousPeriod = prevPeriod(dataset, ui.period);
  return (
    <div className="card">
      <div className="hd"><div><h2>Leaders showing up</h2><p className="sub">{currentTotals.leaders} leaders attending · counted once per service</p></div>
        <button className="go up" onClick={() => go('leaders')}>By leader</button></div>
      <div className="lg"><span><i />{pLabel(dataset, ui.period)}</span>{previousTrips && previousPeriod ? <span><i className="p" />{pLabel(dataset, previousPeriod)}</span> : null}</div>
      <div className="sv">{rows.map(([service, leadersNow, leadersBefore]) => (
        <button key={service} onClick={() => go('records', { service })}>
          <span>{service}</span>
          <span className="bars"><i style={{ width: (leadersNow / mostLeaders) * 100 + '%' }} />{leadersBefore != null ? <i className="p" style={{ width: (leadersBefore / mostLeaders) * 100 + '%' }} /> : null}</span>
          <span className="v"><b>{leadersNow}{leadersBefore != null ? ' / ' + leadersBefore : ''}</b>
            {leadersBefore ? <em className={leadersNow > leadersBefore ? 'up' : leadersNow < leadersBefore ? 'down' : ''}>{leadersNow >= leadersBefore ? '+' : ''}{(((leadersNow - leadersBefore) / leadersBefore) * 100).toFixed(1)}%</em> : null}</span>
        </button>
      ))}</div>
      {top ? <div className="note ok"><span>↗ {top[0]} leads with {top[1]} leaders{top[2] != null ? ` · ${top[1] >= top[2] ? '+' : ''}${top[1] - top[2]} vs. previous` : ''}</span></div> : null}
    </div>
  );
}
