import { DrillContext } from '../components/DrillContext';
import { useTable } from '../lib/useTable';
import { useReports } from '../state/ReportsContext';
import { approvalCounts, inScope } from '../lib/metrics';
import { inPeriod } from '../lib/dataset';
import { dateLabel, num } from '../lib/format';
import { Carousel } from '../components/Carousel';

const UNKNOWN_LEADER = '(No name)';

/** Pastor view: bookings waiting for a decision. Decisions are made in the portal; this page shows where they are piling up. */
export function Approvals() {
  const { dataset, ui, scope } = useReports();
  const today = dataset.exported.slice(0, 10) || dataset.dmax;
  const age = (bookingDate: string) => Math.max(0, Math.round((Date.parse(today) - Date.parse(bookingDate)) / 864e5));
  const pending = (dataset.approvals ?? [])
    .filter(booking => booking.status === 'pending' && inPeriod(booking, ui.period) && inScope(booking, scope))
    // A click on a campus or service elsewhere opens this page filtered to it.
    .filter(booking => (!ui.f?.campus || booking.campus === ui.f.campus) && (!ui.f?.service || booking.serviceCode === ui.f.service))
    .sort((booking, otherBooking) => (booking.date < otherBooking.date ? 1 : -1));
  // Per campus: how many bookings wait, and the leaders who booked them
  const leadersByCampus = new Map<string, string[]>();
  for (const booking of pending) leadersByCampus.set(booking.campus, [...(leadersByCampus.get(booking.campus) ?? []), booking.leader || UNKNOWN_LEADER]);
  const campuses = [...leadersByCampus.entries()].sort((first, second) => second[1].length - first[1].length);
  const oldest = pending[pending.length - 1];
  const table = useTable(pending, { pageSize: 6, text: booking => `${booking.leader} ${booking.campus} ${booking.serviceCode} ${booking.date}`, placeholder: 'Filter by leader, campus or service',
    filters: [{ key: 'campus', label: 'Campus', value: booking => booking.campus }, { key: 'service', label: 'Service', value: booking => booking.serviceCode }], initial: { k: 'date', d: -1 },
    get: (booking, columnKey) => (columnKey === 'waiting' ? age(booking.date) : columnKey === 'service' ? booking.serviceCode : (booking as unknown as Record<string, unknown>)[columnKey]) });
  if (!dataset.approvals) return <div className="card empty">Approval data is only available from the live portal, not from an uploaded export.</div>;
  const approvalTotals = approvalCounts(dataset, ui.period, scope);
  return (
    <section className="sec">
      <div className="hd"><div><h2>Trip Approvals</h2>
        <p className="sub">Bookings waiting for a decision. Pastors approve or reject them in Approval Pages.</p></div>
      </div>
      <DrillContext noun={pending.length === 1 ? 'booking waiting for approval' : 'bookings waiting for approval'} count={pending.length} />
      <Carousel label="Approval figures">
        <div className="card kpi warn"><div className="l">Waiting for a decision</div><div className="n">{num(approvalTotals.pending)}</div>
          <div className="s">{oldest ? `Oldest is ${age(oldest.date)} day${age(oldest.date) === 1 ? '' : 's'} old (${dateLabel(oldest.date)})` : 'Nothing waiting'}</div></div>
        <div className="card kpi"><div className="l">Rejected</div><div className="n">{num(approvalTotals.rejected)}</div><div className="s">in this selection</div></div>
        <div className="card kpi"><div className="l">Approval rate</div><div className="n">{approvalTotals.submitted ? approvalTotals.rate.toFixed(0) + '%' : '–'}</div>
          <div className="s">{num(approvalTotals.approved)} approved of {num(approvalTotals.submitted)} submitted</div></div>
      </Carousel>
      <div><h3 style={{ margin: '0 0 8px' }}>Where they are waiting</h3>
        {campuses.length ? <Carousel label="Pending by campus">{campuses.map(([campus, leaderNames]) => (
          <div key={campus} className="card"><div className="l">{campus} campus</div><div className="n" style={{ fontSize: 24, fontWeight: 600 }}>{leaderNames.length}</div><div className="s sub">pending booking{leaderNames.length === 1 ? '' : 's'}</div>
            <div className="s" style={{ marginTop: 6 }}>Booked by {[...new Set(leaderNames)].join(', ')}</div></div>))}</Carousel>
          : <div className="note"><span>No bookings are waiting for approval in this selection.</span></div>}</div>
      {pending.length ? <>
        {table.search}
        <div className="card flush">
          <div className="scroll"><table><thead><tr><table.Th k="date">Date</table.Th><table.Th k="leader">Leader who booked</table.Th><table.Th k="campus">Campus</table.Th><table.Th k="service">Service</table.Th><th>Pastor approved</th><table.Th k="waiting" first={-1}>Waiting</table.Th></tr></thead><tbody>
            {table.items.map((booking, rowNumber) => (
              <tr key={rowNumber}><td>{dateLabel(booking.date)}</td><td><b>{booking.leader || UNKNOWN_LEADER}</b></td><td>{booking.campus}</td><td>{booking.serviceCode}</td>
                <td><span className="pill w" title="The Pastor has not approved this trip yet">✗ Not yet</span></td>
                <td className={age(booking.date) > 3 ? 'w' : ''}>{age(booking.date)} day{age(booking.date) === 1 ? '' : 's'}</td></tr>))}
          </tbody></table></div>
          {table.pager}
        </div></> : null}
    </section>
  );
}
