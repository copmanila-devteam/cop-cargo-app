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
  const d = trip.releasedAmount - entitledOf(trip);
  return Math.abs(d) <= 0.5 ? 'matched' : d > 0 ? 'above' : 'below';
};

/** Compares what was released with the 50% entitlement on each record in the selected period. */
export function Reconcile() {
  const { currentTrips: cur, setUi } = useReports();
  /** Opens the record's side panel, on its details or on its remarks, the same way the records page does. */
  const openRecord = (recordId: number, panelMode: 'view' | 'rem') => setUi({ open: recordId, mode: panelMode });
  const [state, setSt] = useState<Status | 'all'>('all');
  const rows = cur.map(trip => ({ t: trip, s: statusOf(trip) }));
  const n = (s: Status) => rows.filter(r => r.s === s).length;
  const shown = rows.filter(r => state === 'all' || r.s === state).sort((first, second) => (first.t.timestamp < second.t.timestamp ? 1 : -1));
  const table = useTable(shown, {
    text: ({ t, s }) => `${t.driverName} ${t.date} ${LABEL[s]} ${t.remarks} ${Object.values(t.roleRemarks).map(roleRemark => roleRemark?.text ?? '').join(' ')}`, placeholder: 'Filter by leader, date, status or remark',
    filters: [{ key: 'leader', label: 'Leader', value: ({ t }) => t.driverName }, { key: 'status', label: 'Status', value: ({ s }) => LABEL[s] }],
    get: ({ t, s }, key) => ({ date: t.timestamp, leader: t.driverName, fare: t.subsidyAmount, entitled: entitledOf(t), released: t.releasedAmount, diff: t.releasedAmount - entitledOf(t), rate: rateAppliedOf(t) ?? -1, status: LABEL[s] } as Record<string, unknown>)[key],
  });
  return (
    <section className="sec">
      <div className="hd"><div><h2>Reconcile</h2><p className="sub">Each record's release against its 50% entitlement, with the rate applied to the fare and the remark that explains it (late arrivals release 0%). Click a figure to filter the list.</p></div></div>
      <Carousel label="Reconciliation figures">{(['matched', 'above', 'below', 'nofare'] as Status[]).map(s => (
        <button key={s} className={'card stat' + (state === s ? ' on' : '')} onClick={() => { setSt(state === s ? 'all' : s); }}>
          <span>{LABEL[s]}</span><b>{num(n(s))}</b><em>{s === 'nofare' ? 'late or absent entries' : 'records'}</em></button>))}</Carousel>
      {table.search}
      <div className="card flush">
        <div className="scroll"><table><thead><tr><table.Th k="date" first={-1}>Date</table.Th><table.Th k="leader">Leader</table.Th><table.Th k="fare" first={-1}>Fare / subsidy amount</table.Th><table.Th k="entitled" first={-1}>Entitled (50%)</table.Th><table.Th k="released" first={-1}>Released</table.Th><table.Th k="rate" first={-1}>Rate applied</table.Th><table.Th k="diff">Difference</table.Th><table.Th k="status">Status</table.Th><th className="l">Actions</th></tr></thead><tbody>
          {table.items.map(({ t, s }) => (
            <tr key={t.id} className="row" tabIndex={0} role="button" onClick={() => openRecord(t.id, 'view')}
              onKeyDown={event => { if ((event.key === 'Enter' || event.key === ' ') && event.target === event.currentTarget) { event.preventDefault(); openRecord(t.id, 'view'); } }}>
              <td>{dateLabel(t.date)}</td><td><b>{t.driverName || '(No name)'}</b></td><td>{peso(t.subsidyAmount)}</td><td>{peso(entitledOf(t))}</td>
              <td>{peso(t.releasedAmount)}</td><td><b>{rateLabel(t)}</b></td><td className={s === 'below' ? 'w' : ''}>{peso(t.releasedAmount - entitledOf(t))}</td><td>{LABEL[s]}{t.lateMinutes !== null ? <><br /><span className="pill w">{t.remarks}</span></> : null}</td>
              <td className="l"><span className="acts">
                <button className="a-view" onClick={event => { event.stopPropagation(); openRecord(t.id, 'view'); }}>View</button>
                <button className={`a-rem ${remarkCountOf(t) ? '' : 'none'}`} onClick={event => { event.stopPropagation(); openRecord(t.id, 'rem'); }}>Remarks <i>{remarkCountOf(t)}</i></button>
              </span></td></tr>))}
        </tbody></table></div>
        {table.pager}
      </div>
    </section>
  );
}
