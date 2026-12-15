import { useState } from 'react';
import { useTable } from '../lib/useTable';
import type { Trip } from '../lib/types';
import { VIEWER } from '../lib/api';
import { pLabel } from '../lib/dataset';
import { dateLabel, num, pct, peso } from '../lib/format';
import { roleFromViewer, type RoleKey } from '../lib/roles';
import { shortfallOf, tierOf, type Tier } from '../lib/metrics';
import { useReports } from '../state/ReportsContext';

/** Roles that see amounts and reconcile what was disbursed. Pastors do not see subsidy amounts. */
export const DISBURSEMENT_ROLES: RoleKey[] = ['cashier', 'accounting', 'management', 'admin'];

const TIERS: { tier: Tier; k: string; title: string; why: string; cls: string }[] = [
  { tier: 'late', k: '2a', title: 'Late · 0% released', why: 'with a LATE remark and nothing released', cls: 'l' },
  { tier: 'absent', k: '2b', title: 'Absent · 0% released', why: 'on time with nothing released', cls: 's' },
  { tier: 'partial', k: '2c', title: 'Partly released · 30%', why: 'on time but below the 50% entitlement (fewer registered members than the vehicle)', cls: 'p' },
];

/** The trips behind one tier: filter, sort and page through them. */
function TierList({ rows, tier }: { rows: Trip[]; tier: Tier }) {
  const { go } = useReports();
  const table = useTable(rows, { pageSize: 6, text: trip => `${trip.driverName} ${trip.campus} ${trip.date}`, placeholder: 'Filter by leader or campus',
    filters: [{ key: 'leader', label: 'Leader', value: trip => trip.driverName }, { key: 'campus', label: 'Campus', value: trip => trip.campus }],
    initial: { k: 'date', d: -1 }, get: (trip, columnKey) => (columnKey === 'leader' ? trip.driverName : columnKey === 'fare' ? trip.subsidyAmount : columnKey === 'released' ? trip.releasedAmount : columnKey === 'short' ? shortfallOf(trip) : (trip as unknown as Record<string, unknown>)[columnKey]) });
  return (
    <div className="disb-list">
      {table.search}
      <div className="scroll"><table><thead><tr><table.Th k="date" first={-1}>Date</table.Th><table.Th k="leader">Leader</table.Th><table.Th k="campus">Campus</table.Th><table.Th k="fare" first={-1}>Fare</table.Th><table.Th k="released" first={-1}>Released</table.Th><table.Th k="short" first={-1}>Not claimed</table.Th></tr></thead><tbody>
        {table.items.map(trip => (
          <tr key={trip.id}><td>{dateLabel(trip.date)}</td><td><b>{trip.driverName || '(No name)'}</b></td><td>{trip.campus}</td>
            <td>{peso(trip.subsidyAmount)}</td><td>{peso(trip.releasedAmount)}</td><td className="w">{peso(shortfallOf(trip))}</td></tr>))}
      </tbody></table></div>
      {table.pager}
      <div className="disb-open"><button className="btn ghost" onClick={() => go('records', { flag: tier === 'late' ? 'lateunpaid' : tier })}>Open in Cashier records</button></div>
    </div>
  );
}

/**
 * Of the subsidy the CarGo rule entitles leaders to (50% of the fare), how much was reimbursed and how much was
 * not claimed. "Not claimed" is an accordion: open it for late, absent and partly released, and open any of those
 * to see the trips behind it on this page. Amounts and counts use the same tiers as the Records drill-down.
 */
export function DisbursementPanel() {
  const { currentTotals: totals, currentTrips: cur, dataset, ui } = useReports();
  const [open, setOpen] = useState(false);
  const [sel, setSel] = useState<Tier | null>(null);
  if (!DISBURSEMENT_ROLES.includes(roleFromViewer(VIEWER))) return null;
  const amount: Record<Tier, number> = { late: totals.notClaimedLate, absent: totals.notClaimedAbsent, partial: totals.notClaimedPartial };
  const trips = (tier: Tier) => cur.filter(trip => tierOf(trip) === tier);
  const count: Record<Tier, number> = { late: trips('late').length, absent: trips('absent').length, partial: trips('partial').length };
  const total = count.late + count.absent + count.partial;
  const entitled = totals.reimbursed + totals.notClaimed;
  const share = (amount: number) => (entitled ? Math.max(0, Math.min(100, (amount / entitled) * 100)) : 0);
  const tripsLabel = (count: number) => `${num(count)} trip${count === 1 ? '' : 's'}`;
  const list = sel ? trips(sel).sort((trip, otherTrip) => (trip.timestamp < otherTrip.timestamp ? 1 : -1)) : [];
  return (
    <section className="card disb" aria-label="Disbursement breakdown">
      <div className="hd"><div><h2>Where the {ui.period === 'all' ? 'year-to-date ' : ''}subsidy went</h2>
        <p className="sub">{pLabel(dataset, ui.period)} · entitlement is 50% of the fare; the rest is not claimed</p></div>
        <div className="disb-total"><span>Total disbursed (released)</span><b>{peso(totals.released)}</b></div></div>
      <div className="disb-bar" role="img" aria-label="Reimbursed versus not claimed">
        <i className="r" style={{ width: share(totals.reimbursed) + '%' }} />
        <i className="l" style={{ width: share(totals.notClaimedLate) + '%' }} />
        <i className="s" style={{ width: share(totals.notClaimedAbsent) + '%' }} />
        <i className="p" style={{ width: share(totals.notClaimedPartial) + '%' }} />
      </div>
      <div className="disb-rows">
        <div className="row r"><span className="k">1</span><div><b>Amount actually reimbursed to leaders</b><em>Everything released, including manual and rental amounts</em></div><strong>{peso(totals.reimbursed)}</strong><span className="pc">{pct(totals.reimbursed, entitled)}</span></div>
        <button className="row n" aria-expanded={open} onClick={() => { setOpen(!open); if (open) setSel(null); }}>
          <span className="k">2</span><div><b>Amount not claimed by the leader or group <span className="chev" aria-hidden="true">{open ? '▾' : '▸'}</span></b><em>{tripsLabel(total)} · below the 50% entitlement · {open ? 'click to close' : 'click to open'}</em></div>
          <strong>{peso(totals.notClaimed)}</strong><span className="pc">{pct(totals.notClaimed, entitled)}</span></button>
        {open ? TIERS.map(tierInfo => (
          <div key={tierInfo.tier} className="sub-wrap">
            <button className={`row sub ${tierInfo.cls}`} aria-expanded={sel === tierInfo.tier} onClick={() => setSel(sel === tierInfo.tier ? null : tierInfo.tier)}>
              <span className="k">{tierInfo.k}</span><div><b>{tierInfo.title}</b><em>{tripsLabel(count[tierInfo.tier])} {tierInfo.why}</em></div>
              <strong>{peso(amount[tierInfo.tier])}</strong><span className="pc">{pct(amount[tierInfo.tier], entitled)}</span></button>
            {sel === tierInfo.tier ? (
              <TierList rows={list} tier={tierInfo.tier} />
) : null}
          </div>)) : null}
      </div>
      <details className="disb-how"><summary>How this is calculated</summary><p className="sub disb-note">Rule: on time with enough registered members releases 50% of the fare; fewer registered members releases 30%; late without a valid reason or absent releases 0%. Late and absent entries are saved with no fare, so their peso amount shows only what the record holds; the trip counts are exact. Percentages are of reimbursed plus not claimed. "Unpaid subsidy" in the key figures is measured differently: it counts what was released below the booking's full Subsidy Amount, not below the 50% entitlement.</p></details>
    </section>
  );
}
