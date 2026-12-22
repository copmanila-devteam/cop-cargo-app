import { Fragment, useState } from 'react';
import { useReports } from '../state/ReportsContext';
import { agg, inScope, payRate, sumMembers, tone } from '../lib/metrics';
import { num, pct, peso } from '../lib/format';
import { VIEWER } from '../lib/api';
import { canSeeAmounts } from '../lib/roles';
import { inPeriod, isWeekly } from '../lib/dataset';
import { useTable } from '../lib/useTable';
import type { Agg, Trip } from '../lib/types';

function Change({ campus, currentTrips, previousTrips }: { campus: string; currentTrips: Trip[]; previousTrips: Trip[] | null }) {
  const pick = (trips: Trip[]) => sumMembers(trips.filter(trip => !campus || trip.campus === campus));
  const currentCount = pick(currentTrips), previousCount = previousTrips ? pick(previousTrips) : null;
  if (previousCount == null || !previousCount) return <>{currentCount && previousCount === 0 ? <span className="d up">New</span> : '–'}</>;
  return <span className={`d ${currentCount > previousCount ? 'up' : currentCount < previousCount ? 'bad' : 'flat'}`}>{currentCount >= previousCount ? '+' : ''}{(((currentCount - previousCount) / previousCount) * 100).toFixed(1)}%</span>;
}

/** Groups trips by a key and totals each group, biggest attendance first. */
function breakdown(trips: Trip[], keyOf: (trip: Trip) => string, rule: Parameters<typeof agg>[1]) {
  const groups = new Map<string, Trip[]>();
  for (const trip of trips) groups.set(keyOf(trip), [...(groups.get(keyOf(trip)) ?? []), trip]);
  return [...groups.entries()].map(([key, groupTrips]) => [key, agg(groupTrips, rule)] as const).sort((first, second) => second[1].att - first[1].att);
}

export function CampusTable() {
  const { dataset, currentTrips: cur, comparison, settings, go, ui, scope } = useReports();
  // Drill down in place: a campus opens its services, a service opens its leaders, a leader opens their records.
  const [openCampus, setOpenCampus] = useState('');
  const [openService, setOpenService] = useState('');
  const toggleCampus = (campus: string) => { setOpenCampus(openCampus === campus ? '' : campus); setOpenService(''); };
  const weekly = isWeekly(ui.period);
  const rule = settings.unpaid;
  const money = canSeeAmounts(VIEWER);
  const ranked = dataset.campuses
    .map(campus => [campus, agg(cur.filter(trip => trip.campus === campus), rule)] as const)
    .filter(row => row[1].trips).sort((first, second) => second[1].att - first[1].att);
  const table = useTable([...ranked], { pageSize: 3, pageSizeChoices: [3, 6, 12], text: ([campusName]) => campusName, placeholder: 'Filter campuses',
    get: ([campusName, campusTotals], columnKey) => (columnKey === 'campus' ? campusName : columnKey === 'rate' ? payRate(campusTotals) : (campusTotals as unknown as Record<string, number>)[columnKey]) });
  const rows = ranked;
  const Th = table.Th;
  const totals = agg(cur, rule);
  const visibleRows = table.items;
  const waitingBookings = (dataset.approvals ?? []).filter(booking => booking.status === 'pending' && inPeriod(booking, ui.period) && inScope(booking, scope));
  const waitingByCampus = new Map<string, number>();
  for (const booking of waitingBookings) waitingByCampus.set(booking.campus, (waitingByCampus.get(booking.campus) ?? 0) + 1);
  const waitingNote = [...waitingByCampus.entries()].sort((first, second) => second[1] - first[1]).map(([campusName, count]) => `${count} from ${campusName}`).join(', ');

  const Row = ({ label, totals, campus, total }: { label: string; totals: Agg; campus: string; total?: boolean }) => {
    const open = () => toggleCampus(campus);
    const isOpen = openCampus === campus;
    return (
      <tr className={total ? 'tot' : 'row' + (isOpen ? ' drill-open' : '')} {...(total ? {} : {
        tabIndex: 0, role: 'button', 'aria-expanded': isOpen, onClick: open,
        onKeyDown: (event: React.KeyboardEvent) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); open(); } },
      })}>
        <td><b>{total ? null : <span className="drill-caret" aria-hidden="true">{isOpen ? '▾' : '▸'}</span>}{label}</b></td><td>{totals.trips}</td><td><b>{num(totals.att)}</b></td>{money ? <><td>{totals.paidN}</td><td>{peso(totals.released)}</td>
        <td className="w">{totals.unpaidN}</td><td className="w">{peso(totals.unpaidAmt)}</td></> : null}
        <td><Change campus={campus} currentTrips={comparison.W[0]} previousTrips={comparison.W[1]} /></td>
        {weekly ? null : <td><Change campus={campus} currentTrips={comparison.M[0]} previousTrips={comparison.M[1]} /></td>}
        {money ? <td><span className={`rate t-${tone(payRate(totals))}`}><i><b style={{ width: payRate(totals) + '%' }} /></i>{pct(totals.paidN, totals.trips)}</span></td> : null}
      </tr>
    );
  };

  const columnCount = 4 + (money ? 5 : 0) + (weekly ? 0 : 1);
  /** A breakdown row (service or leader) with the same figures as a campus row. */
  const DetailRow = ({ label, totals, depth, isOpen, onOpen }: { label: string; totals: Agg; depth: 1 | 2; isOpen?: boolean; onOpen: () => void }) => (
    <tr className={`row drill-row depth-${depth}${isOpen ? ' drill-open' : ''}`} tabIndex={0} role="button" aria-expanded={depth === 1 ? !!isOpen : undefined} onClick={onOpen}
      onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onOpen(); } }}>
      <td><span className="drill-caret" aria-hidden="true">{depth === 1 ? (isOpen ? '▾' : '▸') : '›'}</span>{label}</td><td>{totals.trips}</td><td>{num(totals.att)}</td>
      {money ? <><td>{totals.paidN}</td><td>{peso(totals.released)}</td><td className="w">{totals.unpaidN}</td><td className="w">{peso(totals.unpaidAmt)}</td></> : null}
      <td />{weekly ? null : <td />}
      {money ? <td>{pct(totals.paidN, totals.trips)}</td> : null}
    </tr>
  );
  const CampusDetail = ({ campus }: { campus: string }) => {
    const campusTrips = cur.filter(trip => trip.campus === campus);
    return (
      <>
        {breakdown(campusTrips, trip => trip.serviceCode, rule).map(([service, serviceTotals]) => (
          <Fragment key={service}>
            <DetailRow label={service} totals={serviceTotals} depth={1} isOpen={openService === service} onOpen={() => setOpenService(openService === service ? '' : service)} />
            {openService === service ? breakdown(campusTrips.filter(trip => trip.serviceCode === service), trip => trip.driverName, rule).map(([leader, leaderTotals]) => (
              <DetailRow key={leader} label={leader || '(No name)'} totals={leaderTotals} depth={2} onOpen={() => go('records', { campus, service, leader })} />
            )) : null}
          </Fragment>
        ))}
        <tr className="drill-row depth-1"><td colSpan={columnCount}>
          <button className="go" onClick={() => go('records', { campus })}>All {campus} records</button>
        </td></tr>
      </>
    );
  };

  return (
    <div className="card flush">
      <div className="hd"><div><h2>Campus performance</h2><p className="sub">{rows.length} {rows.length === 1 ? 'campus' : 'campuses'} · click a heading to sort · click a campus to see its services, then a service to see its leaders</p></div>
        <div className="hd-act">{table.search}<button className="go up" onClick={() => go('campuses')}>Explore campuses</button></div></div>
      {waitingNote ? <p className="sub" style={{ margin: '0 16px 8px' }}>Only approved bookings are counted here. Waiting for approval, not counted yet: {waitingNote}.</p> : null}
      <div className="scroll"><table className="drill-table"><thead><tr>
        <Th k="campus">Campus</Th><Th k="trips" first={-1}>Groups / trips</Th><Th k="att" first={-1}>Attendees</Th>{money ? <><Th k="paidN" first={-1}>Paid count</Th>
        <Th k="released" first={-1}>Released</Th><Th k="unpaidN" first={-1}>Unpaid count</Th><Th k="unpaidAmt" first={-1}>Unpaid amount</Th></> : null}
        <th title={comparison.wl}>Attendees WoW</th>{weekly ? null : <th title={comparison.ml}>Attendees MoM</th>}{money ? <Th k="rate" first={-1}>Payment rate</Th> : null}
      </tr></thead><tbody>
        {visibleRows.map(([campusName, totals]) => <Fragment key={campusName}><Row label={campusName} totals={totals} campus={campusName} />{openCampus === campusName ? <CampusDetail campus={campusName} /> : null}</Fragment>)}
        <Row label={rows.length > 1 ? 'All campuses' : 'Total'} totals={totals} campus="" total />
      </tbody></table></div>
      {table.pager}
      <div className="pager"><span>{money ? `Requested: ${peso(totals.requested)} across ${totals.trips} payout records · unpaid = subsidy amount not yet released` : `${totals.trips} trips`}</span><span>WoW {comparison.wl}{weekly ? '' : ' · MoM ' + comparison.ml}</span></div>
    </div>
  );
}
