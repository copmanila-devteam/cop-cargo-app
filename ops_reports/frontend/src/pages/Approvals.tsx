import { useTable } from '../lib/useTable';
import { useReports } from '../state/ReportsContext';
import { approvalCounts, inScope } from '../lib/metrics';
import { inPeriod } from '../lib/dataset';
import { dateLabel, num } from '../lib/format';
import { Carousel } from '../components/Carousel';

/** Pastor view: bookings waiting for a decision. Decisions are made in the portal; this page shows where they are piling up. */
export function Approvals() {
  const { ds, ui, scope } = useReports();
  const today = ds.exported.slice(0, 10) || ds.dmax;
  const age = (d: string) => Math.max(0, Math.round((Date.parse(today) - Date.parse(d)) / 864e5));
  const pending = (ds.approvals ?? [])
    .filter(x => x.status === 'pending' && inPeriod(x, ui.period) && inScope(x, scope))
    .sort((x, y) => (x.date < y.date ? -1 : 1));
  const byCampus = new Map<string, number>();
  for (const x of pending) byCampus.set(x.campus, (byCampus.get(x.campus) ?? 0) + 1);
  const campuses = [...byCampus.entries()].sort((x, y) => y[1] - x[1]);
  const oldest = pending[0];
  const table = useTable(pending, { pageSize: 6, text: booking => `${booking.campus} ${booking.serviceCode} ${booking.date}`, placeholder: 'Filter by campus or service',
    filters: [{ key: 'campus', label: 'Campus', value: booking => booking.campus }, { key: 'service', label: 'Service', value: booking => booking.serviceCode }], initial: { k: 'date', d: 1 },
    get: (booking, columnKey) => (columnKey === 'waiting' ? age(booking.date) : columnKey === 'service' ? booking.serviceCode : (booking as unknown as Record<string, unknown>)[columnKey]) });
  if (!ds.approvals) return <div className="card empty">Approval data is only available from the live portal, not from an uploaded export.</div>;
  const ac = approvalCounts(ds, ui.period, scope);
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="hd"><div><h2>Pending approvals</h2>
        <p className="sub">Bookings waiting for a decision. Pastors approve or reject them in Approval Pages.</p></div></div>
      <Carousel label="Approval figures">
        <div className="card kpi warn"><div className="l">Waiting for a decision</div><div className="n">{num(ac.pending)}</div>
          <div className="s">{oldest ? `Oldest is ${age(oldest.date)} day${age(oldest.date) === 1 ? '' : 's'} old (${dateLabel(oldest.date)})` : 'Nothing waiting'}</div></div>
        <div className="card kpi"><div className="l">Rejected</div><div className="n">{num(ac.rejected)}</div><div className="s">in this selection</div></div>
        <div className="card kpi"><div className="l">Approval rate</div><div className="n">{ac.submitted ? ac.rate.toFixed(0) + '%' : '–'}</div>
          <div className="s">{num(ac.approved)} approved of {num(ac.submitted)} submitted</div></div>
      </Carousel>
      <div><h3 style={{ margin: '0 0 8px' }}>Where they are waiting</h3>
        {campuses.length ? <Carousel label="Pending by campus">{campuses.map(([c, n]) => (
          <div key={c} className="card"><div className="l">{c} campus</div><div className="n" style={{ fontSize: 24, fontWeight: 600 }}>{n}</div><div className="s sub">pending booking{n === 1 ? '' : 's'}</div></div>))}</Carousel>
          : <div className="note"><span>No bookings are waiting for approval in this selection.</span></div>}</div>
      {pending.length ? <>
        {table.search}
        <div className="card flush">
          <div className="scroll"><table><thead><tr><table.Th k="date">Date</table.Th><table.Th k="campus">Campus</table.Th><table.Th k="service">Service</table.Th><table.Th k="waiting" first={-1}>Waiting</table.Th></tr></thead><tbody>
            {table.items.map((booking, rowNumber) => (
              <tr key={rowNumber}><td>{dateLabel(booking.date)}</td><td><b>{booking.campus}</b></td><td>{booking.serviceCode}</td>
                <td className={age(booking.date) > 3 ? 'w' : ''}>{age(booking.date)} day{age(booking.date) === 1 ? '' : 's'}</td></tr>))}
          </tbody></table></div>
          {table.pager}
        </div></> : null}
    </div>
  );
}
