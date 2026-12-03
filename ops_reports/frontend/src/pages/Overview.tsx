import { useReports } from '../state/ReportsContext';
import { agg } from '../lib/metrics';
import { pLabel, prevPeriod } from '../lib/dataset';
import { dateLabel, num, pct, peso } from '../lib/format';
import type { View } from '../lib/types';
import { Kpis, ServiceCard, Strip, VehicleCard } from '../components/Cards';
import { AttendanceChart } from '../components/AttendanceChart';
import { CampusTable } from '../components/CampusTable';
import { PeriodDelta } from '../components/Deltas';
import { Insights } from '../components/Insights';

export function Overview() {
  const { ds, ui, cur, prev, a, p, settings, go } = useReports();
  const rule = settings.unpaid;
  const camps = ds.campuses.map(c => [c, agg(cur.filter(t => t.campus === c), rule)] as const).filter(x => x[1].trips);
  const topA = [...camps].sort((x, y) => y[1].att - x[1].att)[0];
  const topP = [...camps].sort((x, y) => y[1].released - x[1].released)[0];
  const owe = [...camps].sort((x, y) => y[1].unpaidN - x[1].unpaidN).filter(x => x[1].unpaidN).slice(0, 2);
  const topAPrev = topA && prev ? agg(prev.filter(t => t.campus === topA[0]), rule) : null;
  const up = p && a.att > p.att;
  const tag = ui.period[0] === 'w' ? 'WoW' : 'MoM';
  const pp = prevPeriod(ds, ui.period);
  const unpaidFlag = rule === 'short' ? 'short' : 'zero';
  const Jump = ({ view, t, s }: { view: View; t: string; s: string }) => <button onClick={() => go(view)}><b>{t}</b><span>{s}</span></button>;

  return (
    <>
      <div className="card jump"><h6>Go to a page</h6><div>
        <Jump view="campuses" t="Campus reports" s={camps.length + ' campuses'} />
        <Jump view="payouts" t="Subsidy payouts" s={peso(a.released) + ' released'} />
        <Jump view="leaders" t="Leader attendance" s={a.leaders + ' leaders'} />
        <Jump view="vehicles" t="Vehicle bookings" s={a.trips + ' bookings'} />
        <Jump view="records" t="Cashier records" s={num(a.trips) + ' records'} />
      </div></div>
      <Kpis />
      <Strip />
      <div className="card strip" aria-label="Disbursed breakdown">
        <div><span>Total disbursed · {pLabel(ds, ui.period)}</span><b>{peso(a.released)}</b></div>
        <div><span>Reimbursed to leaders</span><b className="t-good">{peso(a.reimbursed)}</b><em>{pct(a.reimbursed, a.released)} of disbursed</em></div>
        <div><span>Not claimed (late or absent)</span><b className="t-warn">{peso(a.notClaimed)}</b><em className="w">{pct(a.notClaimed, a.released)} of disbursed</em></div>
        <div><span>of which late trips</span><b>{peso(a.notClaimedLate)}</b></div>
        <div><span>of which absences / partial</span><b>{peso(a.notClaimedShort)}</b></div>
      </div>
      <div className="grid g21">
        <div className="card">
          <div className="hd"><div><h2>{up ? 'Attendance is building momentum' : 'Attendance over the period'}</h2>
            <p className="sub">{ui.period === 'all' ? 'Monthly' : ui.period[0] === 'm' ? 'Weekly' : 'Daily'} attendees · {ui.campus === 'All' ? 'all campuses' : ui.campus} and {ui.service === 'All' ? 'all services' : ui.service}</p></div>
            <button className="go up" onClick={() => go('campuses')}>View report</button></div>
          <div className="lg"><span><i className="dot" />{pLabel(ds, ui.period)} · {num(a.att)}</span>
            {p && pp ? <><span><i className="p" />{pLabel(ds, pp)} · {num(p.att)}</span><span><PeriodDelta c={a.att} p={p.att} tag={tag} /></span></> : null}</div>
          <AttendanceChart />
        </div>
        <div className="card lead"><div className="hd"><h2>Leading the way</h2></div>
          {topA ? <>
            <h6>🏆 Most campus attendees</h6>
            <div className="big"><span>{topA[0]} campus</span><b>{num(topA[1].att)}</b></div>
            <p className="sub">{pct(topA[1].att, a.att)} of all attendees
              {topAPrev && topAPrev.att ? ` · ${topA[1].att >= topAPrev.att ? '+' : ''}${(((topA[1].att - topAPrev.att) / topAPrev.att) * 100).toFixed(1)}% ${tag}` : ''}</p>
            <hr />
            <h6>Highest subsidy paid</h6>
            <div className="big"><span>{topP[0]} campus</span><b style={{ color: 'var(--accent)' }}>{peso(topP[1].released)}</b></div>
            <p className="sub">{topP[1].paidN} payouts · {pct(topP[1].paidN, topP[1].trips)} payment rate</p>
          </> : <p className="sub">No records in this selection.</p>}
        </div>
      </div>
      <CampusTable />
      <div className="grid g2"><VehicleCard /><ServiceCard /></div>
      <div><h2>Turn this period's signals into action</h2><p className="sub">Recommendations based on the cashier data, not live operational alerts</p></div>
      <!-- <div className="grid g3">
        <button className="card act" onClick={() => go('records', { flag: unpaidFlag })}>
          <span className="pill w">{a.unpaidN} unpaid · {peso(a.unpaidAmt)}</span>
          <h3>{owe.length ? 'Prioritize ' + owe.map(x => x[0]).join(' and ') + ' payouts' : 'No unpaid payouts'}</h3>
          <p>{owe.length
            ? `${owe.length > 1 ? 'Together, they hold' : 'It holds'} ${owe.reduce((s, x) => s + x[1].unpaidN, 0)} records ${rule === 'short' ? 'released below the subsidy amount, short by' : 'with nothing released, worth'} ${peso(owe.reduce((s, x) => s + x[1].unpaidAmt, 0))}.`
            : 'No record in this selection is unpaid.'}</p>
          <span className="go">Review unpaid subsidies</span>
        </button>
        <button className="card act" onClick={() => go('records', { flag: 'late' })}>
          <span className="pill w">{a.late} late remarks</span><h3>Close the documentation loop</h3>
          <p>{a.late} records carry a LATE remark. Verify proof of arrival before the next close.</p><span className="go">Open reconciliation queue</span>
        </button>
        <button className="card act" onClick={() => go('records', { flag: 'small' })}>
          <span className="pill">{a.small} small groups</span><h3>Right-size the next bookings</h3>
          <p>{a.small} trips carried fewer than 10 members. Review them before booking larger vehicles.</p><span className="go">Review vehicle allocation</span>
        </button>
      </div> -->
      <Insights />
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
          <div><b>Scope and comparisons</b><p>Figures cover {num(ds.rows.length)} cashier entries from {dateLabel(ds.dmin)} to {dateLabel(ds.dmax)}. WoW and MoM compare the chosen week or month with the one before; pp means percentage points. There are no seat or voucher fields, so seat utilization and voucher gaps are not shown.</p></div>
        </div>
      </div>
    </>
  );
}
