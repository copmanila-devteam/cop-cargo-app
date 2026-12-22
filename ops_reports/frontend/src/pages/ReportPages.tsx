import { useState } from 'react';
import { DebouncedInput } from '../components/DebouncedInput';
import { useReports } from '../state/ReportsContext';
import { buckets, pLabel } from '../lib/dataset';
import { leaderStats, sumMembers } from '../lib/metrics';
import { dateLabel, num, peso } from '../lib/format';
import { VIEWER } from '../lib/api';
import { canSeeAmounts } from '../lib/roles';
import { CampusTable } from '../components/CampusTable';
import { Pivot } from '../components/Pivot';
import { Kpis, ServiceCard, VehicleCard } from '../components/Cards';

export function Campuses() {
  const { dataset, ui } = useReports();
  return (
    <>
      <CampusTable />
      <Pivot title={'Attendees by campus over ' + pLabel(dataset, ui.period)} sub="Select a cell to open its cashier records."
        cols={buckets(dataset, ui.period)} cell={trips => ({ main: num(sumMembers(trips)), sub: trips.length + ' trips' })} />
    </>
  );
}

export function Payouts() {
  const { dataset, ui } = useReports();
  return (
    <>
      <Kpis />
      <Pivot title={'Subsidy per campus over ' + pLabel(dataset, ui.period)}
        sub="Large figure is Amount Released, small figure is Subsidy Amount. Select a cell to open its cashier records."
        cols={buckets(dataset, ui.period)}
        cell={trips => ({ main: peso(trips.reduce((total, trip) => total + trip.releasedAmount, 0)), sub: peso(trips.reduce((s, trip) => s + trip.subsidyAmount, 0)) })} />
      <Pivot title="Payout status by campus" sub="Select a cell to open its cashier records."
        cols={[
          { label: 'Released', test: trip => trip.releasedAmount > 0, f: { flag: 'paid' } },
          { label: 'Nothing released', test: trip => !trip.releasedAmount, f: { flag: 'zero' } },
          { label: 'Released below subsidy', test: trip => trip.releasedAmount < trip.subsidyAmount, f: { flag: 'short' } },
          { label: 'Released above subsidy', test: trip => trip.releasedAmount > trip.subsidyAmount, f: { flag: 'over' } },
        ]}
        cell={trips => ({ main: trips.length + ' records', sub: peso(trips.reduce((total, trip) => total + trip.releasedAmount, 0)) + ' released' })} />
    </>
  );
}

export function Vehicles() {
  const { dataset, currentTrips: cur } = useReports();
  return (
    <>
      <VehicleCard />
      <Pivot title="Bookings by campus and vehicle" sub="One booking per trip. Select a cell to open its cashier records."
        cols={dataset.vehicles.filter(vehicle => cur.some(trip => trip.vehicle === vehicle)).map(vehicle => ({ label: vehicle, test: trip => trip.vehicle === vehicle, f: { vehicle } }))}
        cell={trips => ({ main: trips.length + ' bookings', sub: (sumMembers(trips) / trips.length).toFixed(1) + ' members each' })} />
    </>
  );
}

type LateColumnKey = 'name' | 'campus' | 'trips' | 'last' | 'released';

export function Leaders() {
  const { dataset, ui, setUi, currentTrips, go } = useReports();
  const leaders = leaderStats(currentTrips).filter(leader => !ui.f.campus || leader.campus === ui.f.campus);
  const [pageRows, setPg] = useState(0);
  const countLeaders = (matches: (leader: (typeof leaders)[number]) => boolean) => leaders.filter(matches).length;
  const searchText = ui.lq.trim().toLowerCase();
  const periodBuckets = buckets(dataset, ui.period);
  const { k: sortKey, d: sortDirection } = ui.ls;
  const list = leaders.filter(leader => !searchText || leader.name.toLowerCase().includes(searchText)).sort((first, second) => {
    const firstValue = sortKey === 'name' ? first.name.toLowerCase() : first[sortKey], secondValue = sortKey === 'name' ? second.name.toLowerCase() : second[sortKey];
    return (firstValue > secondValue ? 1 : firstValue < secondValue ? -1 : first.name.localeCompare(second.name)) * sortDirection;
  });
  const pages = Math.max(1, Math.ceil(list.length / 6));
  const page = Math.min(pageRows, pages - 1);
  const shown = list.slice(page * 6, page * 6 + 6);
  const sortBy = (key: LateColumnKey) => setUi(state => ({ ls: state.ls.k === key ? { k: key, d: state.ls.d === 1 ? -1 : 1 } : { k: key, d: key === 'name' || key === 'campus' ? 1 : -1 } }));
  const Th = ({ columnKey, label, className = '' }: { columnKey: LateColumnKey; label: string; className?: string }) => (
    <th className={className}><button className={sortKey === columnKey ? 'on' : ''} onClick={() => sortBy(columnKey)}>{label}{sortKey === columnKey ? (sortDirection > 0 ? ' ↑' : ' ↓') : ''}</button></th>
  );

  return (
    <>
      <div className="card strip" style={{ gridTemplateColumns: 'repeat(4,minmax(0,1fr))' }}>
        <div><span>Leaders using the app</span><b>{leaders.length}</b></div>
        <div><span>Regular · 10 or more trips</span><b>{countLeaders(leader => leader.trips >= 10)}</b></div>
        <div><span>Occasional · 2 to 9 trips</span><b>{countLeaders(leader => leader.trips > 1 && leader.trips < 10)}</b></div>
        <div><span>Logged once</span><b>{countLeaders(leader => leader.trips === 1)}</b></div>
      </div>
      <ServiceCard />
      <div className="card flush">
        <div className="hd"><div><h2>How often each leader uses the app</h2><p className="sub">Trips logged over {pLabel(dataset, ui.period)}. Select a leader or a cell to see the dates and campus.</p>
          {ui.f.campus ? <button className="chip" aria-label="Remove the campus filter" onClick={() => setUi(state => ({ f: { ...state.f, campus: undefined } }))}>Campus: {ui.f.campus} ✕</button> : null}</div>
          <DebouncedInput type="search" placeholder="Search leader" aria-label="Search leaders" value={ui.lq} onValue={typedText => { setUi({ lq: typedText }); setPg(0); }} /></div>
        {list.length ? <>
          <div className="scroll"><table><thead><tr>
            <Th columnKey="name" label="Leader" /><Th columnKey="campus" label="Campus" className="l" /><Th columnKey="trips" label="Trips" />
            {periodBuckets.map(bucket => <th key={bucket.label} className="c">{bucket.label}</th>)}
            <Th columnKey="last" label="Last arrival" />{canSeeAmounts(VIEWER) ? <Th columnKey="released" label="Released" /> : null}
          </tr></thead><tbody>
            {shown.map(leader => (
              <tr key={leader.name}>
                <td><button className="go" onClick={() => go('records', { leader: leader.name })}>{leader.name}</button></td>
                <td className="l">{leader.campus}</td><td><b>{leader.trips}</b></td>
                {periodBuckets.map(bucket => {
                  const tripCount = leader.rows.filter(bucket.test).length;
                  return <td key={bucket.label} className="c">{tripCount
                    ? <button className="heat" style={{ background: `rgba(10,125,90,${(0.12 + (Math.min(tripCount, 5) / 5) * 0.5).toFixed(2)})` }}
                        aria-label={`${leader.name}, ${bucket.label}: ${tripCount} trips`} onClick={() => go('records', { leader: leader.name }, bucket.dr)}>{tripCount}</button>
                    : <span style={{ color: 'var(--line)' }}>·</span>}</td>;
                })}
                <td>{dateLabel(leader.last)}</td>{canSeeAmounts(VIEWER) ? <td>{peso(leader.released)}</td> : null}
              </tr>
            ))}
          </tbody></table></div>
          <div className="pager"><span>{list.length ? `${page * 6 + 1}–${Math.min(list.length, page * 6 + 6)} of ${list.length} leaders` : 'No leaders'} · each cell is the number of trips logged</span>
            <span><button disabled={page === 0} onClick={() => setPg(page - 1)}>Previous</button> <button disabled={page >= pages - 1} onClick={() => setPg(page + 1)}>Next</button></span></div>
        </> : <div className="empty">No leaders match this search.</div>}
      </div>
    </>
  );
}

export function Definitions() {
  const { dataset, source } = useReports();
  return (
    <div className="card"><dl className="defs">
      <dt>Source</dt><dd>{source === 'api'
        ? `Live cashier records from the CarGo portal API, loaded ${dateLabel(dataset.exported)}. Refresh the page to load the latest.`
        : `A cashier report export uploaded on ${dateLabel(dataset.exported)}. It does not update when the portal does.`}</dd>
      <dt>CarGo group / trip</dt><dd>One cashier record: a leader logging one group's arrival at a service.</dd>
      <dt>Attendees</dt><dd>The Number of Members on each record.</dd>
      <dt>Subsidy paid, requested and unpaid</dt><dd>Paid is Amount Released. Requested is Subsidy Amount. Unpaid is the shortfall on records released below their Subsidy Amount. The two columns are summed as they appear and are not reconciled.</dd>
      <dt>Leaders attending</dt><dd>Distinct leader names with at least one record in the period.</dd>
      <dt>Late remark</dt><dd>Minutes from the portal's LATE remark. Many remarks say the upload was late and the group arrived on time, so this is not a punctuality measure.</dd>
      <dt>(No name)</dt><dd>Records whose Leader Name is blank.</dd>
    </dl></div>
  );
}
