import { useState } from 'react';
import { useReports } from '../state/ReportsContext';
import { dateLabel, num, peso } from '../lib/format';
import { entitledOf } from '../lib/metrics';
import type { Trip } from '../lib/types';
import { Carousel } from '../components/Carousel';
import { NeedsBackend } from '../components/NeedsBackend';
import { useTable } from '../lib/useTable';
import { VIEWER } from '../lib/api';
import { portalLinkFor } from '../lib/roles';

type Status = 'matched' | 'above' | 'below' | 'nofare';
const LABEL: Record<Status, string> = { matched: 'Matched', above: 'Above entitlement', below: 'Below entitlement', nofare: 'No fare saved' };
/** Share of the fare that was actually released, e.g. 50% on time, 30% under capacity, 0% late or absent. */
const rateAppliedOf = (t: Trip) => (t.subsidyAmount ? (t.releasedAmount / t.subsidyAmount) * 100 : null);
const rateLabel = (t: Trip) => { const rate = rateAppliedOf(t); return rate === null ? '—' : `${Math.round(rate)}%`; };
const statusOf = (t: Trip): Status => {
  if (!t.subsidyAmount) return 'nofare';
  const d = t.releasedAmount - entitledOf(t);
  return Math.abs(d) <= 0.5 ? 'matched' : d > 0 ? 'above' : 'below';
};

/** Compares what was released with the 50% entitlement on each record in the selected period. */
export function Reconcile() {
  const { cur, go } = useReports();
  const portal = portalLinkFor(VIEWER);
  const [st, setSt] = useState<Status | 'all'>('all');
  const rows = cur.map(t => ({ t, s: statusOf(t) }));
  const n = (s: Status) => rows.filter(r => r.s === s).length;
  const shown = rows.filter(r => st === 'all' || r.s === st).sort((a, b) => (a.t.timestamp < b.t.timestamp ? 1 : -1));
  const table = useTable(shown, {
    text: ({ t, s }) => `${t.driverName} ${t.date} ${LABEL[s]} ${t.remarks}`, placeholder: 'Filter by leader, date, status or remark',
    filters: [{ key: 'leader', label: 'Leader', value: ({ t }) => t.driverName }, { key: 'status', label: 'Status', value: ({ s }) => LABEL[s] }],
    get: ({ t, s }, k) => ({ date: t.timestamp, leader: t.driverName, fare: t.subsidyAmount, entitled: entitledOf(t), released: t.releasedAmount, diff: t.releasedAmount - entitledOf(t), rate: rateAppliedOf(t) ?? -1, remarks: t.remarks, status: LABEL[s] } as Record<string, unknown>)[k],
  });
  return (
    <section className="sec">
      <div className="hd"><div><h2>Reconcile</h2><p className="sub">Each record's release against its 50% entitlement, with the rate applied to the fare and the remark that explains it (late arrivals release 0%). Click a figure to filter the list.</p></div>
        {portal ? <a className="btn" href={portal.url}>{portal.label}</a> : null}</div>
      <Carousel label="Reconciliation figures">{(['matched', 'above', 'below', 'nofare'] as Status[]).map(s => (
        <button key={s} className={'card stat' + (st === s ? ' on' : '')} onClick={() => { setSt(st === s ? 'all' : s); }}>
          <span>{LABEL[s]}</span><b>{num(n(s))}</b><em>{s === 'nofare' ? 'late or absent entries' : 'records'}</em></button>))}</Carousel>
      {table.search}
      <div className="card flush">
        <div className="scroll"><table><thead><tr><table.Th k="date" first={-1}>Date</table.Th><table.Th k="leader">Leader</table.Th><table.Th k="fare" first={-1}>Fare / subsidy amount</table.Th><table.Th k="entitled" first={-1}>Entitled (50%)</table.Th><table.Th k="released" first={-1}>Released</table.Th><table.Th k="rate" first={-1}>Rate applied</table.Th><table.Th k="diff">Difference</table.Th><table.Th k="status">Status</table.Th><table.Th k="remarks">Remarks</table.Th></tr></thead><tbody>
          {table.items.map(({ t, s }) => (
            <tr key={t.id} onClick={() => go('records', { leader: t.driverName })} style={{ cursor: 'pointer' }}>
              <td>{dateLabel(t.date)}</td><td><b>{t.driverName || '(No name)'}</b></td><td>{peso(t.subsidyAmount)}</td><td>{peso(entitledOf(t))}</td>
              <td>{peso(t.releasedAmount)}</td><td><b>{rateLabel(t)}</b></td><td className={s === 'below' ? 'w' : ''}>{peso(t.releasedAmount - entitledOf(t))}</td><td>{LABEL[s]}</td>
              <td className="l">{t.remarks ? <span className={t.lateMinutes !== null ? 'pill w' : ''}>{t.remarks}</span> : <span className="na">None</span>}</td></tr>))}
        </tbody></table></div>
        {table.pager}
      </div>
      <NeedsBackend items={[
        { what: 'Mark payout as paid in this view', needs: 'A write endpoint on the cashier record (set amount released and paid date) with a CSRF-protected POST. Until then, use the Portal button above.' },
        { what: 'Match against the app (leader bookings)', needs: 'A reference from each cashier record to the leader booking it came from. Today the link is by leader, date and service only.' },
      ]} />
    </section>
  );
}
