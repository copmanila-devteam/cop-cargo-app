import { CardTables } from '../components/CardTables';
import { Combobox } from '../components/Combobox';
import { DrillContext } from '../components/DrillContext';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useReports, type SortKey } from '../state/ReportsContext';
import { approvalCounts, base, FLAG_LABEL, matchFilter, agg, notClaimedOf, remarkCountOf } from '../lib/metrics';
import { MON, dShort, dateLabel, num, peso, peso2, timeLabel, wkLabel } from '../lib/format';
import { VIEWER, approveBooking, approveLeader, fetchPendingBookings, fetchPendingLeaders, rejectBooking, rejectLeader, type ActionResult, type PendingBooking, type PendingLeader } from '../lib/api';
import { DebouncedInput } from '../components/DebouncedInput';
import { ALL_ROWS } from '../lib/useTable';
import { canFilterByCampus, canSeeAmounts, recordsLabel, recordsTabsFor, roleFromViewer, type RecordsTab } from '../lib/roles';
import { currentExportWeek, exportWeeksOf } from '../lib/exportWeeks';
import { todayOf } from '../lib/liveBoard';
import { pLabel, selectableWeeks } from '../lib/dataset';
import { isoWeek } from '../lib/email';
import type { Flag, RecordFilter, Trip } from '../lib/types';

/** Records matching every filter on the cashier page, sorted. Also used by Export. */
export function useTableRows(): Trip[] {
  const { dataset, ui, scope } = useReports();
  return useMemo(() => {
    const searchText = ui.q.trim().toLowerCase();
    let trips = base(dataset, ui.d0 || ui.d1 ? 'all' : ui.period, scope)!
      .filter(trip => matchFilter(trip, ui.f) && (!ui.d0 || trip.date >= ui.d0) && (!ui.d1 || trip.date <= ui.d1));
    if (searchText) trips = trips.filter(trip => (trip.driverName + ' ' + trip.origin + ' ' + trip.voucherCode).toLowerCase().includes(searchText));
    const { k: sortKey, d: sortDirection } = ui.sort;
    return [...trips].sort((first, second) => (first[sortKey]! > second[sortKey]! ? 1 : first[sortKey]! < second[sortKey]! ? -1 : first.id - second.id) * sortDirection);
  }, [dataset, ui.q, ui.d0, ui.d1, ui.period, ui.f, ui.sort, scope]);
}

const CHIP_LABEL: Record<keyof RecordFilter, (value: string) => string> = {
  leader: value => 'Leader: ' + value, campus: value => 'Campus: ' + value, vehicle: value => 'Vehicle: ' + value,
  service: value => value + ' service', flag: value => FLAG_LABEL[value],
};

/** Weeks the portal's Export offers, "Week 1" to "Week 52", exactly as in the original Approval history page. */

/** The Pastor's Export, the same Week choice and Export button as the original Approval history page.
 *  It posts to the same portal address, so the browser downloads the identical Excel file. */
function WeekExportForm() {
  const { dataset } = useReports();
  const today = todayOf(dataset);
  // Opens on the calendar week that holds today (Monday to Sunday, the same CW as the Period filter); each week shows its dates
  const exportWeeks = exportWeeksOf(today);
  return (
    <form className="export-form" method="POST" action="/approval-history/">
      <input type="hidden" name="csrfmiddlewaretoken" value={VIEWER?.csrf || ''} />
      <label>Week
        <Combobox name="week" defaultValue={currentExportWeek(today).name}>
          {exportWeeks.map(week => <option key={week.name} value={week.name}>{week.label}</option>)}
        </Combobox>
      </label>
      <button type="submit" className="btn-export">Export</button>
    </form>
  );
}

function RecordsTable() {
  const { dataset, ui, setUi, settings, scope } = useReports();
  const approvalTotals = approvalCounts(dataset, ui.period, scope);
  const matchingTrips = useTableRows();
  const rowsPerPage = ui.per === ALL_ROWS ? Math.max(1, matchingTrips.length) : ui.per;
  const pages = Math.max(1, Math.ceil(matchingTrips.length / rowsPerPage));
  const page = Math.min(ui.page, pages);
  const pageStart = (page - 1) * rowsPerPage;
  const pageTrips = matchingTrips.slice(pageStart, pageStart + rowsPerPage);
  const totals = agg(pageTrips, settings.unpaid);
  const money = canSeeAmounts(VIEWER);
  // When opened from the disbursement breakdown, show how these records add up to the figure on that card.
  const notClaimed = ui.f.flag === 'lateunpaid' || ui.f.flag === 'absent' || ui.f.flag === 'partial' || ui.f.flag === 'notclaimed'
    ? matchingTrips.reduce((sums, trip) => { const unclaimed = notClaimedOf(trip); return { late: sums.late + unclaimed.late, absent: sums.absent + unclaimed.absent, partial: sums.partial + unclaimed.partial }; }, { late: 0, absent: 0, partial: 0 }) : null;
  const ds2 = pageTrips.map(trip => trip.date).sort();
  const releasedFilter = ui.f.flag === 'paid' || ui.f.flag === 'zero' ? ui.f.flag : '';
  const months = Array.from({ length: dataset.M1 - dataset.M0 + 1 }, (_, index) => dataset.M1 - index);
  const pageNumbers = [...new Set([1, 2, 3, page - 1, page, page + 1, pages])].filter(pageNumber => pageNumber >= 1 && pageNumber <= pages).sort((first, second) => first - second);

  const chips = (Object.keys(ui.f) as (keyof RecordFilter)[])
    .filter(key => ui.f[key] != null && key !== 'campus' && !(key === 'flag' && (ui.f.flag === 'paid' || ui.f.flag === 'zero')));
  const removeChip = (key: keyof RecordFilter) => setUi(state => { const filter = { ...state.f }; delete filter[key]; return { f: filter, page: 1 }; });
  const sortBy = (key: SortKey) => setUi(state => ({ sort: state.sort.k === key ? { k: key, d: state.sort.d === 1 ? -1 : 1 } : { k: key, d: 1 }, page: 1 }));
  const Th = ({ sortKey: columnKey, label, className = '' }: { sortKey: SortKey; label: string; className?: string }) => (
    <th className={className}><button className={ui.sort.k === columnKey ? 'on' : ''} onClick={() => sortBy(columnKey)}>{label} {ui.sort.k === columnKey ? (ui.sort.d > 0 ? '↑' : '↓') : '↕'}</button></th>
  );
  const open = (id: number, mode: 'view' | 'rem') => setUi({ open: id, mode });
  const reset = () => setUi({ f: {}, d0: '', d1: '', q: '', campus: 'All', service: 'All', period: settings.period, sort: { k: 'timestamp', d: -1 }, page: 1 });

  return (
    <>
      <DrillContext noun={matchingTrips.length === 1 ? 'record' : 'records'} count={matchingTrips.length} amount={money ? matchingTrips.reduce((total, trip) => total + trip.releasedAmount, 0) : undefined} />
      <div className="card strip sum">
        <div><span>Source entries</span><b>{num(dataset.rows.length)}</b><em>{num(matchingTrips.length)} match the filters</em></div>
        <div><span>This page only · {pageTrips.length} records</span><b style={{ fontSize: 16 }}>{pageTrips.length ? (ds2[0] === ds2[ds2.length - 1] ? dateLabel(ds2[0]) : dShort(ds2[0]) + '–' + dateLabel(ds2[ds2.length - 1])) : '–'}</b></div>
        {money ? <><div><span>Subsidy · page subtotal</span><b>{peso2(totals.requested)}</b></div>
        <div><span>Released · page subtotal</span><b style={{ color: 'var(--accent)' }}>{peso2(totals.released)}</b></div></> : null}
        <div><span>Booking approvals · {pLabel(dataset, ui.period)}</span><b>{num(approvalTotals.approved)}</b>
          <em>{approvalTotals.known ? `${num(approvalTotals.pending)} pending · ${num(approvalTotals.rejected)} rejected` : 'pending and rejected not in this export'}</em></div>
      </div>
      <div className="card flush">
        <div className="hd"><div><h2 style={{ fontSize: 19 }}>{recordsLabel(VIEWER)}</h2><p className="sub">{pageTrips.length} visible source records · Original values retained · All amounts in PHP</p></div>
          <span className="sub">Arrival · {ui.sort.k === 'timestamp' && ui.sort.d < 0 ? 'Newest first' : 'Custom sort'}</span></div>
        {roleFromViewer(VIEWER) === 'pastor' ? <WeekExportForm /> : null}
        <div className="filters" style={{ padding: '0 22px 16px' }}>
          <label>Search records<DebouncedInput type="search" placeholder="Search leader, origin or voucher" value={ui.q} style={{ minWidth: 240 }} onValue={typedText => setUi({ q: typedText, page: 1 })} /></label>
          {canFilterByCampus(VIEWER) ? <label>Campus<Combobox value={ui.f.campus ?? ui.campus} onChange={event => setUi(state => ({ campus: event.target.value, f: { ...state.f, campus: undefined }, page: 1 }))}>
            <option value="All">All campuses</option>{dataset.campuses.map(campus => <option key={campus}>{campus}</option>)}</Combobox></label> : null}
          <label>Service<Combobox value={ui.service} onChange={event => setUi({ service: event.target.value, page: 1 })}>
            <option value="All">All services</option>{dataset.services.map(service => <option key={service}>{service}</option>)}</Combobox></label>
          <label>Period<Combobox value={ui.period} disabled={!!(ui.d0 || ui.d1)} title={ui.d0 || ui.d1 ? 'Clear the date range to use a period' : undefined} onChange={event => setUi({ period: event.target.value, page: 1 })}>
            <option value="all">All dates</option>
            {months.map(monthIndex => <option key={monthIndex} value={'m' + monthIndex}>{MON[monthIndex]} {dataset.year}</option>)}
            {selectableWeeks(dataset).map(weekMonday => <option key={weekMonday} value={'w' + weekMonday}>CW {isoWeek(weekMonday)} · {wkLabel(weekMonday)}</option>)}
          </Combobox></label>
          <label>Released<Combobox value={releasedFilter} onChange={event => setUi(state => { const nextFilter = { ...state.f }; if (event.target.value) nextFilter.flag = event.target.value as Flag; else delete nextFilter.flag; return { f: nextFilter, page: 1 }; })}>
            <option value="">All records</option><option value="paid">Released</option><option value="zero">Nothing released</option></Combobox></label>
          <label>Arrival date range<span className="dr">
            <input type="date" aria-label="Start date" min={dataset.dmin} max={dataset.dmax} value={ui.d0} onChange={event => setUi({ d0: event.target.value, page: 1 })} /> →{' '}
            <input type="date" aria-label="End date" min={dataset.dmin} max={dataset.dmax} value={ui.d1} onChange={event => setUi({ d1: event.target.value, page: 1 })} />
          </span></label>
          <button className="go plain" style={{ paddingBottom: 11 }} onClick={reset}>Reset filters</button>
        </div>
        {chips.length ? <div className="chips" style={{ padding: '0 22px 14px' }}>Also filtered by {chips.map(filterKey => {
          const chipText = CHIP_LABEL[filterKey](String(ui.f[filterKey]));
          return <button key={filterKey} className="chip" aria-label={'Remove filter ' + chipText} onClick={() => removeChip(filterKey)}>{chipText}</button>;
        })}</div> : null}
        {notClaimed ? <div className="note recon" role="status"><span>
          <b>{num(matchingTrips.length)} record{matchingTrips.length === 1 ? '' : 's'}</b> in {ui.d0 || ui.d1 ? 'the chosen dates' : pLabel(dataset, ui.period)}
          {scope.campus !== 'All' || scope.service !== 'All' ? ' (campus and service filters apply)' : ''} add up to{' '}
          <b>{peso(ui.f.flag === 'lateunpaid' ? notClaimed.late : ui.f.flag === 'absent' ? notClaimed.absent : ui.f.flag === 'partial' ? notClaimed.partial : notClaimed.late + notClaimed.absent + notClaimed.partial)} not claimed</b>
          {ui.f.flag === 'notclaimed' ? <> ({peso(notClaimed.late)} late + {peso(notClaimed.absent)} absent + {peso(notClaimed.partial)} partly released)</> : null}
          , the same figure as the disbursement breakdown: the gap between each record's release and 50% of its fare. Records with no fare saved count as trips but add ₱0.
        </span></div> : null}
        {matchingTrips.length ? <>
          <div className="scroll"><table><thead><tr>
            <th>#</th><Th sortKey="driverName" label="Leader" className="l" /><Th sortKey="timestamp" label="Date & time arrived" className="l" /><Th sortKey="campus" label="Campus" className="l" />
            <Th sortKey="memberCount" label="Members" />{money ? <><Th sortKey="subsidyAmount" label="Subsidy amount" /><Th sortKey="releasedAmount" label="Amount released" />
            <th className="c">Released</th></> : null}<th className="c">Completed</th><th className="l">Voucher</th><th className="l">Actions</th>
          </tr></thead><tbody>
            {pageTrips.map((trip, index) => (
              <tr key={trip.id} className="row" tabIndex={0} role="button" onClick={() => open(trip.id, 'view')}
                onKeyDown={event => { if ((event.key === 'Enter' || event.key === ' ') && event.target === event.currentTarget) { event.preventDefault(); open(trip.id, 'view'); } }}>
                <td style={{ color: 'var(--muted)' }}>{pageStart + index + 1}</td>
                <td className="l"><b>{trip.driverName}</b></td>
                <td className="l">{dateLabel(trip.date)}<br /><span style={{ color: 'var(--muted)', fontSize: 12 }}>{timeLabel(trip.timestamp)}</span></td>
                <td className="l">Campus {trip.campus}</td><td>{trip.memberCount}</td>{money ? <><td>{peso2(trip.subsidyAmount)}</td><td><b>{peso2(trip.releasedAmount)}</b></td>
                <td className="c">{trip.releasedAmount ? <span className="ck" title="Released">✓</span> : <span className="ck no" title="Nothing released">–</span>}</td></> : null}
                <td className="c">{trip.isCompleted ? <span className="ck" title="Marked completed in the portal">✓</span> : <span className="ck no" title="Not marked completed">–</span>}</td>
                <td className="l">{trip.voucherCode || <span className="na">None</span>}</td>
                <td className="l"><span className="acts">
                  <button className="a-view" onClick={event => { event.stopPropagation(); open(trip.id, 'view'); }}>View</button>
                  <button className={`a-rem ${remarkCountOf(trip) ? '' : 'none'}`} onClick={event => { event.stopPropagation(); open(trip.id, 'rem'); }}>Remarks <i>{remarkCountOf(trip)}</i></button>
                </span></td>
              </tr>
            ))}
          </tbody></table></div>
          <div className="note" style={{ margin: 0, borderRadius: 0 }}><span>ⓘ Released shows whether an amount was released on the record; Completed is the portal's own trip flag, not proof of payment. Subsidy and released amounts are independent source values.</span></div>
          <div className="pager">
            <span>Rows per page <Combobox value={ui.per} style={{ minWidth: 0, padding: '5px 8px', margin: '0 10px' }} onChange={event => setUi({ per: +event.target.value, page: 1 })}>
              {[12, 25, 50].map(size => <option key={size} value={size}>{size}</option>)}<option value={ALL_ROWS}>All</option></Combobox> Showing {pageStart + 1}–{pageStart + pageTrips.length} of {matchingTrips.length} entries</span>
            <span>
              <button disabled={page < 2} onClick={() => setUi({ page: page - 1 })}>← Previous</button>
              {pageNumbers.map((pageNumber, index) => <span key={pageNumber}>{index && pageNumber - pageNumbers[index - 1] > 1 ? ' … ' : ''}<button className={pageNumber === page ? 'on' : ''} onClick={() => setUi({ page: pageNumber })}>{pageNumber}</button></span>)}
              <button disabled={page >= pages} onClick={() => setUi({ page: page + 1 })}>Next →</button>
            </span>
          </div>
        </> : <div className="empty">No records match these filters. Reset the filters to see all source entries.</div>}
      </div>
    </>
  );
}

/** Records first. The Pastor and the Cashier also get the tabs of the pages the original portal gave their role, plus any shared from the other role. */
export function Records() {
  const roleTabs = recordsTabsFor(roleFromViewer(VIEWER), VIEWER?.permissions ?? []);
  const [activeTab, setActiveTab] = useState<RecordsTab>('records');
  if (!roleTabs) return <CardTables><RecordsTable /></CardTables>;
  return (
    <CardTables>
      <div className="tabs" role="tablist">{roleTabs.map(tab => (
        <button key={tab.id} role="tab" aria-selected={tab.id === activeTab} className={tab.id === activeTab ? 'on' : ''} onClick={() => setActiveTab(tab.id)}>{tab.label}</button>))}</div>
      {activeTab === 'pending' ? <PendingBookingsTab /> : null}
      {activeTab === 'leaders' ? <LeaderAccountsTab /> : null}
      {activeTab === 'records' ? <RecordsTable /> : null}
      {activeTab === 'history' ? <iframe className="portal-frame" title="Approval history" src="/approval-history/" /> : null}
      {activeTab === 'desk' ? <iframe className="portal-frame" title="Cashier desk" src="/?classic=1" /> : null}
    </CardTables>
  );
}

/** Loads a list from the portal and lets the tab reload it after an approval. */
function usePortalList<Payload>(load: () => Promise<Payload>) {
  const [payload, setPayload] = useState<Payload | null>(null);
  const [errorMessage, setErrorMessage] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const reload = useCallback(() => {
    setIsLoading(true);
    load().then(result => { setPayload(result); setErrorMessage(''); })
      .catch((error: Error) => setErrorMessage(error.message))
      .finally(() => setIsLoading(false));
  }, [load]);
  useEffect(reload, [reload]);
  return { payload, errorMessage, isLoading, reload };
}

interface ConfirmRequest { title: string; question: string; confirmLabel: string; isRejection: boolean; run: (remarks: string) => Promise<ActionResult> }

const MAX_REMARKS_LENGTH = 300;

/** Asks before approving or rejecting, with Remarks (optional to approve, required to reject), then shows what the portal answered. */
function ConfirmDialog({ request, onDone, onCancel }: { request: ConfirmRequest; onDone: () => void; onCancel: () => void }) {
  const [isWorking, setIsWorking] = useState(false);
  const [result, setResult] = useState<ActionResult | null>(null);
  const [remarks, setRemarks] = useState('');
  const isReasonMissing = request.isRejection && !remarks.trim();
  const confirm = async () => { setIsWorking(true); setResult(await request.run(remarks.trim())); setIsWorking(false); };
  const close = result?.ok ? onDone : onCancel;
  return (
    <div className="modal-back" onClick={close}>
      <div className="modal" style={{ width: 'min(460px,100%)' }} role="dialog" aria-modal="true" aria-label={request.title} onClick={event => event.stopPropagation()}>
        <header className="modal-head"><h3>{request.title}</h3></header>
        <div className="modal-body">
          <p style={{ margin: 0 }}>{result ? result.message : request.question}</p>
          {result?.ok ? null : <label className="decision-remarks">{request.isRejection ? 'Reason for rejecting' : 'Remarks (Optional)'}
            <textarea rows={3} maxLength={MAX_REMARKS_LENGTH} value={remarks} disabled={isWorking} onChange={event => setRemarks(event.target.value)}
              placeholder={request.isRejection ? 'Say why, so the leader knows what to fix' : 'Add a note for this approval'} />
            {isReasonMissing ? <span className="sub">Write the reason before rejecting.</span> : null}</label>}
          <div style={{ display: 'flex', gap: 10, justifyContent: 'flex-end' }}>
            {result?.ok ? <button className="btn" onClick={onDone}>Done</button> : <>
              <button className="btn ghost" onClick={onCancel} disabled={isWorking}>{result ? 'Close' : 'Cancel'}</button>
              <button className="btn" style={request.isRejection ? { background: '#c0392b' } : undefined} onClick={confirm} disabled={isWorking || isReasonMissing}>{isWorking ? 'Working…' : result ? 'Try again' : request.confirmLabel}</button></>}
          </div>
        </div>
      </div>
    </div>
  );
}

/** Trip approvals: the bookings waiting for the Pastor, with Approve and Reject, as in the original Pending approvals page. */
function PendingBookingsTab() {
  const [serviceFilter, setServiceFilter] = useState('');
  const loadBookings = useCallback(() => fetchPendingBookings(serviceFilter), [serviceFilter]);
  const { payload, errorMessage, isLoading, reload } = usePortalList(loadBookings);
  const [searchTerm, setSearchTerm] = useState('');
  const [viewedBooking, setViewedBooking] = useState<PendingBooking | null>(null);
  const [confirmRequest, setConfirmRequest] = useState<ConfirmRequest | null>(null);

  const bookings = (payload?.cashiers ?? []).filter(booking => `${booking.leader_first_name} ${booking.leader_last_name} ${booking.campus ?? ''}`.toLowerCase().includes(searchTerm.trim().toLowerCase()));
  const askToDecide = (booking: PendingBooking, isRejection: boolean) => setConfirmRequest({
    title: isRejection ? 'Reject booking' : 'Approve booking', isRejection, confirmLabel: isRejection ? 'Reject' : 'Approve',
    question: `${isRejection ? 'Reject' : 'Approve'} the booking of ${booking.leader_first_name} ${booking.leader_last_name} on ${booking.date}?`,
    run: remarks => (isRejection ? rejectBooking(booking.id, remarks) : approveBooking(booking.id, remarks)),
  });

  return (
    <div className="card flush">
      <div className="hd"><div><h2 style={{ fontSize: 19 }}>Trip Approvals</h2>
        <p className="sub">{payload ? `${payload.stats.pending} waiting · ${payload.stats.approved} approved · ${payload.stats.total} bookings in all` : 'Bookings waiting for your decision'}</p></div>
        <button className="btn ghost" onClick={reload} disabled={isLoading}>{isLoading ? 'Loading…' : 'Refresh'}</button></div>
      <div className="filters" style={{ padding: '0 22px 16px' }}>
        <label>Search<DebouncedInput type="search" placeholder="Search leader or campus" value={searchTerm} style={{ minWidth: 240 }} onValue={setSearchTerm} /></label>
        <label>Service<Combobox value={serviceFilter} onChange={event => setServiceFilter(event.target.value)}>
          <option value="">All services</option><option value="regular">Regular service</option><option value="special">Special event</option></Combobox></label>
      </div>
      {errorMessage ? <div className="empty" role="alert">{errorMessage}</div> : bookings.length ? (
        <div className="scroll"><table><thead><tr><th>#</th><th className="l">Leader</th><th className="l">Date & time arrived</th><th className="l">Campus</th><th className="l">Service</th><th className="l">Vehicle</th><th>Passengers</th><th className="l">Actions</th></tr></thead><tbody>
          {bookings.map((booking, index) => (
            <tr key={booking.id}>
              <td style={{ color: 'var(--muted)' }}>{index + 1}</td>
              <td className="l"><b>{booking.leader_first_name} {booking.leader_last_name}</b></td>
              <td className="l">{booking.time_arrived ?? booking.date}</td>
              <td className="l">{booking.campus ?? '–'}</td>
              <td className="l">{booking.event ?? booking.service_schedule ?? '–'}</td>
              <td className="l">{booking.vehicle ?? '–'}</td>
              <td>{booking.users_count}</td>
              <td className="l"><span className="acts">
                <button className="a-view" onClick={() => setViewedBooking(booking)}>View</button>
                <button className="a-rem" onClick={() => askToDecide(booking, false)}>Approve</button>
                <button className="a-rem" style={{ color: '#c0392b' }} onClick={() => askToDecide(booking, true)}>Reject</button>
              </span></td>
            </tr>))}
        </tbody></table></div>
      ) : <div className="empty">{isLoading ? 'Loading pending approvals…' : 'Nothing is waiting for approval.'}</div>}
      {viewedBooking ? (
        <div className="modal-back" onClick={() => setViewedBooking(null)}>
          <div className="modal" role="dialog" aria-modal="true" aria-label="Booking details" onClick={event => event.stopPropagation()}>
            <header className="modal-head"><div><h3>{viewedBooking.leader_first_name} {viewedBooking.leader_last_name}</h3><p className="sub">{viewedBooking.campus} · {viewedBooking.time_arrived ?? viewedBooking.date}</p></div>
              <button className="btn ghost" onClick={() => setViewedBooking(null)}>Close</button></header>
            <div className="modal-body">
              <p style={{ margin: 0 }}>{[viewedBooking.start_location && `From ${viewedBooking.start_location}`, viewedBooking.vehicle && `${viewedBooking.vehicle}${viewedBooking.plate_num ? ` (${viewedBooking.plate_num})` : ''}`, viewedBooking.subsidy_type, viewedBooking.remarks].filter(Boolean).join(' · ') || 'No further details.'}</p>
              {viewedBooking.images.length ? <div className="modal-thumbs">{viewedBooking.images.map(imageUrl => <a key={imageUrl} href={imageUrl} target="_blank" rel="noreferrer"><img src={imageUrl} alt="Proof of attendance" style={{ width: 120, height: 90, objectFit: 'cover', borderRadius: 6 }} /></a>)}</div> : <p className="sub" style={{ margin: 0 }}>No proof photos uploaded.</p>}
              <div className="modal-people"><h4>Passengers ({viewedBooking.users_count})</h4>
                <ol>{viewedBooking.users.map(passenger => <li key={passenger.id}><span>{passenger.full_name}</span><span style={{ color: 'var(--muted)' }}>{passenger.cop_id}</span></li>)}</ol></div>
            </div>
          </div>
        </div>
      ) : null}
      {confirmRequest ? <ConfirmDialog request={confirmRequest} onCancel={() => setConfirmRequest(null)} onDone={() => { setConfirmRequest(null); reload(); }} /> : null}
    </div>
  );
}

/** Account approvals: leader accounts waiting for the Pastor, as in the original Leader approvals page. */
function LeaderAccountsTab() {
  const { payload, errorMessage, isLoading, reload } = usePortalList(fetchPendingLeaders);
  const [confirmRequest, setConfirmRequest] = useState<ConfirmRequest | null>(null);
  const leaders = payload?.leaders ?? [];
  const askToDecide = (leader: PendingLeader, isRejection: boolean) => setConfirmRequest({
    title: isRejection ? 'Reject leader account' : 'Approve leader account', isRejection, confirmLabel: isRejection ? 'Reject' : 'Approve',
    question: `${isRejection ? 'Reject' : 'Approve'} the leader account of ${leader.first_name} ${leader.last_name}?`,
    run: remarks => (isRejection ? rejectLeader(leader.id, remarks) : approveLeader(leader.id, remarks)),
  });
  return (
    <div className="card flush">
      <div className="hd"><div><h2 style={{ fontSize: 19 }}>Leader approvals</h2>
        <p className="sub">{payload ? `${payload.stats.pending} waiting · ${payload.stats.approved} approved · ${payload.stats.total} leaders in all` : 'Leader accounts waiting for your decision'}</p></div>
        <button className="btn ghost" onClick={reload} disabled={isLoading}>{isLoading ? 'Loading…' : 'Refresh'}</button></div>
      {errorMessage ? <div className="empty" role="alert">{errorMessage}</div> : leaders.length ? (
        <div className="scroll"><table><thead><tr><th>#</th><th className="l">Leader</th><th className="l">Email</th><th className="l">GO group</th><th className="l">Actions</th></tr></thead><tbody>
          {leaders.map((leader, index) => (
            <tr key={leader.id}>
              <td style={{ color: 'var(--muted)' }}>{index + 1}</td>
              <td className="l"><b>{leader.first_name} {leader.last_name}</b></td>
              <td className="l">{leader.email}</td>
              <td className="l">{leader.go_group_id ?? '–'}</td>
              <td className="l"><span className="acts">
                <button className="a-view" onClick={() => askToDecide(leader, false)}>Approve</button>
                <button className="a-rem" style={{ color: '#c0392b' }} onClick={() => askToDecide(leader, true)}>Reject</button>
              </span></td>
            </tr>))}
        </tbody></table></div>
      ) : <div className="empty">{isLoading ? 'Loading leader accounts…' : 'No leader accounts are waiting for approval.'}</div>}
      {confirmRequest ? <ConfirmDialog request={confirmRequest} onCancel={() => setConfirmRequest(null)} onDone={() => { setConfirmRequest(null); reload(); }} /> : null}
    </div>
  );
}
