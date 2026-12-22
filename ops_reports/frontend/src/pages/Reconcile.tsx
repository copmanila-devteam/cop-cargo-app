import { useState } from 'react';
import { useReports } from '../state/ReportsContext';
import { dateLabel, num, peso } from '../lib/format';
import { entitledOf, remarkCountOf } from '../lib/metrics';
import type { Trip } from '../lib/types';
import { Carousel } from '../components/Carousel';
import { useTable } from '../lib/useTable';

type Status = 'matched' | 'above' | 'below' | 'nofare';
const LABEL: Record<Status, string> = { matched: 'Matched', above: 'Above entitlement', below: 'Below entitlement', nofare: 'No fare saved' };
/** Share of the fare that was actually released, e.g. 50% on time, 30% under capacity, 0% late or absent. */
const rateAppliedOf = (trip: Trip) => (trip.subsidyAmount ? (trip.releasedAmount / trip.subsidyAmount) * 100 : null);
const rateLabel = (trip: Trip) => { const rate = rateAppliedOf(trip); return rate === null ? '—' : `${Math.round(rate)}%`; };
const statusOf = (trip: Trip): Status => {
  if (!trip.subsidyAmount) return 'nofare';
  const difference = trip.releasedAmount - entitledOf(trip);
  return Math.abs(difference) <= 0.5 ? 'matched' : difference > 0 ? 'above' : 'below';
};

/** Compares what was released with the 50% entitlement on each record in the selected period. */
export function Reconcile() {
  const { currentTrips: cur, setUi } = useReports();
  /** Opens the record's side panel, on its details or on its remarks, the same way the records page does. */
  const openRecord = (recordId: number, panelMode: 'view' | 'rem') => setUi({ open: recordId, mode: panelMode });
  const [state, setSt] = useState<Status | 'all'>('all');
  const rows = cur.map(trip => ({ trip, status: statusOf(trip) }));
  const countWithStatus = (status: Status) => rows.filter(row => row.status === status).length;
  const shown = rows.filter(row => state === 'all' || row.status === state).sort((first, second) => (first.trip.timestamp < second.trip.timestamp ? 1 : -1));
  const table = useTable(shown, {
    text: ({ trip, status }) => `${trip.driverName} ${trip.date} ${LABEL[status]} ${trip.remarks} ${Object.values(trip.roleRemarks).map(roleRemark => roleRemark?.text ?? '').join(' ')}`, placeholder: 'Filter by leader, date, status or remark',
    filters: [{ key: 'leader', label: 'Leader', value: ({ trip }) => trip.driverName }, { key: 'status', label: 'Status', value: ({ status }) => LABEL[status] }],
    get: ({ trip, status }, key) => ({ date: trip.timestamp, leader: trip.driverName, fare: trip.subsidyAmount, entitled: entitledOf(trip), released: trip.releasedAmount, diff: trip.releasedAmount - entitledOf(trip), rate: rateAppliedOf(trip) ?? -1, status: LABEL[status] } as Record<string, unknown>)[key],
  });
  return (
    <section className="sec">
      <div className="hd"><div><h2>Reconcile</h2><p className="sub">Each record's release against its 50% entitlement, with the rate applied to the fare and the remark that explains it (late arrivals release 0%). Click a figure to filter the list.</p></div></div>
      <Carousel label="Reconciliation figures">{(['matched', 'above', 'below', 'nofare'] as Status[]).map(status => (
        <button key={status} className={'card stat' + (state === status ? ' on' : '')} onClick={() => { setSt(state === status ? 'all' : status); }}>
          <span>{LABEL[status]}</span><b>{num(countWithStatus(status))}</b><em>{status === 'nofare' ? 'late or absent entries' : 'records'}</em></button>))}</Carousel>
      {table.search}
      <div className="card flush">
        <div className="scroll"><table><thead><tr><table.Th k="date" first={-1}>Date</table.Th><table.Th k="leader">Leader</table.Th><table.Th k="fare" first={-1}>Fare / subsidy amount</table.Th><table.Th k="entitled" first={-1}>Entitled (50%)</table.Th><table.Th k="released" first={-1}>Released</table.Th><table.Th k="rate" first={-1}>Rate applied</table.Th><table.Th k="diff">Difference</table.Th><table.Th k="status">Status</table.Th><th className="l">Actions</th></tr></thead><tbody>
          {table.items.map(({ trip, status }) => (
            <tr key={trip.id} className="row" tabIndex={0} role="button" onClick={() => openRecord(trip.id, 'view')}
              onKeyDown={event => { if ((event.key === 'Enter' || event.key === ' ') && event.target === event.currentTarget) { event.preventDefault(); openRecord(trip.id, 'view'); } }}>
              <td>{dateLabel(trip.date)}</td><td><b>{trip.driverName || '(No name)'}</b></td><td>{peso(trip.subsidyAmount)}</td><td>{peso(entitledOf(trip))}</td>
              <td>{peso(trip.releasedAmount)}</td><td><b>{rateLabel(trip)}</b></td><td className={status === 'below' ? 'w' : ''}>{peso(trip.releasedAmount - entitledOf(trip))}</td><td>{LABEL[status]}{trip.lateMinutes !== null ? <><br /><span className="pill w">{trip.remarks}</span></> : null}</td>
              <td className="l"><span className="acts">
                <button className="a-view" onClick={event => { event.stopPropagation(); openRecord(trip.id, 'view'); }}>Expand</button>
                <button className={`a-rem ${remarkCountOf(trip) ? '' : 'none'}`} onClick={event => { event.stopPropagation(); openRecord(trip.id, 'rem'); }}>Remarks <i>{remarkCountOf(trip)}</i></button>
              </span></td></tr>))}
        </tbody></table></div>
        {table.pager}
      </div>
    </section>
  );
}
