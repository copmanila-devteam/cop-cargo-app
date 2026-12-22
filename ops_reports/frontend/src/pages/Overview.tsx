import { useReports } from '../state/ReportsContext';
import { agg } from '../lib/metrics';
import { pLabel, prevPeriod } from '../lib/dataset';
import { dateLabel, num, pct, peso } from '../lib/format';
import { VIEWER } from '../lib/api';
import { canSeeAmounts, roleFromViewer } from '../lib/roles';
import { Kpis, ServiceCard, Strip, VehicleCard } from '../components/Cards';
import { AttendanceChart } from '../components/AttendanceChart';
import { CampusTable } from '../components/CampusTable';
import { PeriodDelta } from '../components/Deltas';
import { ApprovalsPanel } from '../components/ApprovalsPanel';
import { ArrivalsPanel } from '../components/ArrivalsPanel';
import { DisbursementPanel } from '../components/DisbursementPanel';
import { WeeklyTrend } from '../components/WeeklyTrend';
import { WeeklyReportPanel } from '../components/WeeklyReportPanel';
import { Recommendations } from '../components/Recommendations';

export function Overview() {
  const { dataset, ui, currentTrips: cur, previousTrips: prev, currentTotals: totals, previousTotals, settings, go } = useReports();
  const rule = settings.unpaid;
  const money = canSeeAmounts(VIEWER);
  const role = roleFromViewer(VIEWER);
  const camps = dataset.campuses.map(campus => [campus, agg(cur.filter(trip => trip.campus === campus), rule)] as const).filter(([, totals]) => totals.trips);
  const topA = [...camps].sort((first, second) => second[1].att - first[1].att)[0];
  const topP = [...camps].sort((first, second) => second[1].released - first[1].released)[0];
  const topAPrev = topA && prev ? agg(prev.filter(trip => trip.campus === topA[0]), rule) : null;
  const attendanceIsUp = previousTotals && totals.att > previousTotals.att;
  const tag = ui.period[0] === 'w' ? 'WoW' : 'MoM';
  const previousPeriod = prevPeriod(dataset, ui.period);

  const attendance = (
    <>
        <div className="grid g21">
          <div className="card">
            <div className="hd"><div><h2>{attendanceIsUp ? 'Attendance is building momentum' : 'Attendance over the period'}</h2>
              <p className="sub">{ui.period === 'all' ? 'Monthly' : ui.period[0] === 'm' ? 'Weekly' : 'Daily'} attendees · {ui.campus === 'All' ? 'all campuses' : ui.campus} and {ui.service === 'All' ? 'all services' : ui.service}</p></div>
              <button className="go up" onClick={() => go('campuses')}>View report</button></div>
            <div className="lg"><span><i className="dot" />{pLabel(dataset, ui.period)} · {num(totals.att)}</span>
              {previousTotals && previousPeriod ? <><span><i className="p" />{pLabel(dataset, previousPeriod)} · {num(previousTotals.att)}</span><span><PeriodDelta current={totals.att} previous={previousTotals.att} tag={tag} /></span></> : null}</div>
            <AttendanceChart />
          </div>
          <div className="card lead"><div className="hd"><h2>Leading the way</h2></div>
            {topA ? <>
              <h6>🏆 Most campus attendees</h6>
              <div className="big"><span>{topA[0]} campus</span><b>{num(topA[1].att)}</b></div>
              <p className="sub">{pct(topA[1].att, totals.att)} of all attendees
                {topAPrev && topAPrev.att ? ` · ${topA[1].att >= topAPrev.att ? '+' : ''}${(((topA[1].att - topAPrev.att) / topAPrev.att) * 100).toFixed(1)}% ${tag}` : ''}</p>
              {money ? <>
                <hr />
                <h6>Highest subsidy paid</h6>
                <div className="big"><span>{topP[0]} campus</span><b style={{ color: 'var(--accent)' }}>{peso(topP[1].released)}</b></div>
                <p className="sub">{topP[1].paidN} payouts · {pct(topP[1].paidN, topP[1].trips)} payment rate</p>
              </> : null}
            </> : <p className="sub">No records in this selection.</p>}
          </div>
        </div>
    </>
  );
  const readMe = (
    <>
        <div className="card">
          <div className="hd" style={{ marginBottom: 8 }}><h3 style={{ margin: 0, fontSize: 14 }}>ⓘ How to read this dashboard <span className="pill" style={{ marginLeft: 6 }}>From the cashier data</span></h3></div>
          <div className="legend">
            <span><i className="lg-good" />Good · improving, payment rate 90%+, unpaid ≤10% of requested</span>
            <span><i className="lg-warn" />Watch · payment rate 75–90%, unpaid 10–25%</span>
            <span><i className="lg-bad" />Needs action · worsening, payment rate under 75%, unpaid over 25%</span>
            <span><i className="lg-flat" />No change or no comparison</span>
          </div>
          <div className="grid g3 how">
            <div><b>Groups, people and bookings</b><p>CarGo = a campus transport group / trip, not freight. One cashier record is one trip with one vehicle booking. Attendees are the Number of Members on the record. Leaders are counted once per period.</p></div>
            <div><b>Requested ≠ released</b><p>Requested is the Subsidy Amount column and paid is the Amount Released column; they are recorded independently. Unpaid is the part of a Subsidy Amount not covered by the Amount Released on the same record. Payment rate is records with any release over all records.</p></div>
            <div><b>Scope and comparisons</b><p>Figures cover {num(dataset.rows.length)} cashier entries from {dateLabel(dataset.dmin)} to {dateLabel(dataset.dmax)}. WoW and MoM compare the chosen week or month with the one before; pp means percentage points. Seat utilization counts attendees up to each vehicle's offered seats; voucher gaps are released payouts with no voucher code saved.</p></div>
          </div>
        </div>
    </>
  );
  const more = (
    <details className="more">
      <summary>More detail: weekly trend, services, vehicles and how to read the figures</summary>
      <div>
        <WeeklyTrend />
        <Strip />
        <div className="grid g2"><VehicleCard /><ServiceCard /></div>
        {readMe}
      </div>
    </details>
  );
  /** Operations Admin and Admin read the wireframe's overview in its order, with the weekly report block that replaces the separate weekly submission. */
  const opsAdminOverview = (
    <>
      <div className="grid g2 attention"><ApprovalsPanel /><ArrivalsPanel compact /></div>
      <Kpis />
      <Strip />
      <WeeklyReportPanel />
      {attendance}
      <CampusTable />
      <div className="grid g2"><VehicleCard /><ServiceCard /></div>
      <DisbursementPanel />
      <Recommendations />
      {readMe}
    </>
  );

  /** One layout per role, so each person sees only what their job needs, in the order they need it. */
  switch (role) {
    case 'pastor':
      return <><ApprovalsPanel /><ArrivalsPanel /><Kpis />{attendance}<CampusTable /><Recommendations />{more}</>;
    case 'cashier':
      return <><Kpis /><DisbursementPanel /><CampusTable /><Recommendations />{more}</>;
    case 'accounting':
      return <><DisbursementPanel /><Kpis /><CampusTable /><Recommendations />{more}</>;
    default:
      return opsAdminOverview;
  }
}
