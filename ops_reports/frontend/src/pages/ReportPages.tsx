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
  const { ds, ui } = useReports();
  return (
    <>
      <CampusTable />
      <Pivot title={'Attendees by campus over ' + pLabel(ds, ui.period)} sub="Select a cell to open its cashier records."
        cols={buckets(ds, ui.period)} cell={l => ({ main: num(sumMembers(l)), sub: l.length + ' trips' })} />
    </>
  );
}

export function Payouts() {
  const { ds, ui } = useReports();
  return (
    <>
      <Kpis />
      <Pivot title={'Subsidy per campus over ' + pLabel(ds, ui.period)}
        sub="Large figure is Amount Released, small figure is Subsidy Amount. Select a cell to open its cashier records."
        cols={buckets(ds, ui.period)}
        cell={l => ({ main: peso(l.reduce((s, t) => s + t.releasedAmount, 0)), sub: peso(l.reduce((s, t) => s + t.subsidyAmount, 0)) })} />
      <Pivot title="Payout status by campus" sub="Select a cell to open its cashier records."
        cols={[
          { label: 'Released', test: t => t.releasedAmount > 0, f: { flag: 'paid' } },
          { label: 'Nothing released', test: t => !t.releasedAmount, f: { flag: 'zero' } },
          { label: 'Released below subsidy', test: t => t.releasedAmount < t.subsidyAmount, f: { flag: 'short' } },
          { label: 'Released above subsidy', test: t => t.releasedAmount > t.subsidyAmount, f: { flag: 'over' } },
        ]}
        cell={l => ({ main: l.length + ' records', sub: peso(l.reduce((s, t) => s + t.releasedAmount, 0)) + ' released' })} />
    </>
  );
}

export function Vehicles() {
  const { ds, cur } = useReports();
  return (
    <>
      <VehicleCard />
      <Pivot title="Bookings by campus and vehicle" sub="One booking per trip. Select a cell to open its cashier records."
        cols={ds.vehicles.filter(x => cur.some(t => t.vehicle === x)).map(x => ({ label: x, test: t => t.vehicle === x, f: { vehicle: x } }))}
        cell={l => ({ main: l.length + ' bookings', sub: (sumMembers(l) / l.length).toFixed(1) + ' members each' })} />
    </>
  );
}

type LKey = 'name' | 'campus' | 'trips' | 'last' | 'released';

export function Leaders() {
  const { ds, ui, setUi, cur, go } = useReports();
  const ls = leaderStats(cur).filter(leader => !ui.f.campus || leader.campus === ui.f.campus);
  const [pg, setPg] = useState(0);
  const n = (f: (x: (typeof ls)[number]) => boolean) => ls.filter(f).length;
  const q = ui.lq.trim().toLowerCase();
  const bk = buckets(ds, ui.period);
  const { k, d } = ui.ls;
  const list = ls.filter(x => !q || x.name.toLowerCase().includes(q)).sort((a, b) => {
    const x = k === 'name' ? a.name.toLowerCase() : a[k], y = k === 'name' ? b.name.toLowerCase() : b[k];
    return (x > y ? 1 : x < y ? -1 : a.name.localeCompare(b.name)) * d;
  });
  const pages = Math.max(1, Math.ceil(list.length / 6));
  const page = Math.min(pg, pages - 1);
  const shown = list.slice(page * 6, page * 6 + 6);
  const sortBy = (key: LKey) => setUi(s => ({ ls: s.ls.k === key ? { k: key, d: s.ls.d === 1 ? -1 : 1 } : { k: key, d: key === 'name' || key === 'campus' ? 1 : -1 } }));
  const Th = ({ key2, t, c = '' }: { key2: LKey; t: string; c?: string }) => (
    <th className={c}><button className={k === key2 ? 'on' : ''} onClick={() => sortBy(key2)}>{t}{k === key2 ? (d > 0 ? ' ↑' : ' ↓') : ''}</button></th>
  );

  return (
    <>
      <div className="card strip" style={{ gridTemplateColumns: 'repeat(4,minmax(0,1fr))' }}>
        <div><span>Leaders using the app</span><b>{ls.length}</b></div>
        <div><span>Regular · 10 or more trips</span><b>{n(x => x.trips >= 10)}</b></div>
        <div><span>Occasional · 2 to 9 trips</span><b>{n(x => x.trips > 1 && x.trips < 10)}</b></div>
        <div><span>Logged once</span><b>{n(x => x.trips === 1)}</b></div>
      </div>
      <ServiceCard />
      <div className="card flush">
        <div className="hd"><div><h2>How often each leader uses the app</h2><p className="sub">Trips logged over {pLabel(ds, ui.period)}. Select a leader or a cell to see the dates and campus.</p>
          {ui.f.campus ? <button className="chip" aria-label="Remove the campus filter" onClick={() => setUi(state => ({ f: { ...state.f, campus: undefined } }))}>Campus: {ui.f.campus} ✕</button> : null}</div>
          <DebouncedInput type="search" placeholder="Search leader" aria-label="Search leaders" value={ui.lq} onValue={typedText => { setUi({ lq: typedText }); setPg(0); }} /></div>
        {list.length ? <>
          <div className="scroll"><table><thead><tr>
            <Th key2="name" t="Leader" /><Th key2="campus" t="Campus" c="l" /><Th key2="trips" t="Trips" />
            {bk.map(b => <th key={b.label} className="c">{b.label}</th>)}
            <Th key2="last" t="Last arrival" />{canSeeAmounts(VIEWER) ? <Th key2="released" t="Released" /> : null}
          </tr></thead><tbody>
            {shown.map(x => (
              <tr key={x.name}>
                <td><button className="go" onClick={() => go('records', { leader: x.name })}>{x.name}</button></td>
                <td className="l">{x.campus}</td><td><b>{x.trips}</b></td>
                {bk.map(b => {
                  const c = x.rows.filter(b.test).length;
                  return <td key={b.label} className="c">{c
                    ? <button className="heat" style={{ background: `rgba(10,125,90,${(0.12 + (Math.min(c, 5) / 5) * 0.5).toFixed(2)})` }}
                        aria-label={`${x.name}, ${b.label}: ${c} trips`} onClick={() => go('records', { leader: x.name }, b.dr)}>{c}</button>
                    : <span style={{ color: 'var(--line)' }}>·</span>}</td>;
                })}
                <td>{dateLabel(x.last)}</td>{canSeeAmounts(VIEWER) ? <td>{peso(x.released)}</td> : null}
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
  const { ds, source } = useReports();
  return (
    <div className="card"><dl className="defs">
      <dt>Source</dt><dd>{source === 'api'
        ? `Live cashier records from the CarGo portal API, loaded ${dateLabel(ds.exported)}. Refresh the page to load the latest.`
        : `A cashier report export uploaded on ${dateLabel(ds.exported)}. It does not update when the portal does.`}</dd>
      <dt>CarGo group / trip</dt><dd>One cashier record: a leader logging one group's arrival at a service.</dd>
      <dt>Attendees</dt><dd>The Number of Members on each record.</dd>
      <dt>Subsidy paid, requested and unpaid</dt><dd>Paid is Amount Released. Requested is Subsidy Amount. Unpaid is the shortfall on records released below their Subsidy Amount. The two columns are summed as they appear and are not reconciled.</dd>
      <dt>Leaders attending</dt><dd>Distinct leader names with at least one record in the period.</dd>
      <dt>Late remark</dt><dd>Minutes from the portal's LATE remark. Many remarks say the upload was late and the group arrived on time, so this is not a punctuality measure.</dd>
      <dt>(No name)</dt><dd>Records whose Leader Name is blank.</dd>
    </dl></div>
  );
}
