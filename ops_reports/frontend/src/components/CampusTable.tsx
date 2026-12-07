import { useReports } from '../state/ReportsContext';
import { agg, inScope, payRate, sumMembers, tone } from '../lib/metrics';
import { num, pct, peso } from '../lib/format';
import { VIEWER } from '../lib/api';
import { canSeeAmounts } from '../lib/roles';
import { inPeriod, isWeekly } from '../lib/dataset';
import { useTable } from '../lib/useTable';
import type { Agg, Trip } from '../lib/types';

function Change({ campus, A, B }: { campus: string; A: Trip[]; B: Trip[] | null }) {
  const pick = (l: Trip[]) => sumMembers(l.filter(t => !campus || t.campus === campus));
  const x = pick(A), y = B ? pick(B) : null;
  if (y == null || !y) return <>{x && y === 0 ? <span className="d up">New</span> : '–'}</>;
  return <span className={`d ${x > y ? 'up' : x < y ? 'bad' : 'flat'}`}>{x >= y ? '+' : ''}{(((x - y) / y) * 100).toFixed(1)}%</span>;
}

export function CampusTable() {
  const { ds, cur, C, settings, go, ui, scope } = useReports();
  const weekly = isWeekly(ui.period);
  const rule = settings.unpaid;
  const money = canSeeAmounts(VIEWER);
  const ranked = ds.campuses
    .map(c => [c, agg(cur.filter(t => t.campus === c), rule)] as const)
    .filter(x => x[1].trips).sort((a, b) => b[1].att - a[1].att);
  const table = useTable([...ranked], { pageSize: 3, pageSizeChoices: [3, 6, 12], text: ([campusName]) => campusName, placeholder: 'Filter campuses',
    get: ([campusName, campusTotals], columnKey) => (columnKey === 'campus' ? campusName : columnKey === 'rate' ? payRate(campusTotals) : (campusTotals as unknown as Record<string, number>)[columnKey]) });
  const rows = ranked;
  const Th = table.Th;
  const tot = agg(cur, rule);
  const visibleRows = table.items;
  const waitingBookings = (ds.approvals ?? []).filter(booking => booking.status === 'pending' && inPeriod(booking, ui.period) && inScope(booking, scope));
  const waitingByCampus = new Map<string, number>();
  for (const booking of waitingBookings) waitingByCampus.set(booking.campus, (waitingByCampus.get(booking.campus) ?? 0) + 1);
  const waitingNote = [...waitingByCampus.entries()].sort((a, b) => b[1] - a[1]).map(([campusName, count]) => `${count} from ${campusName}`).join(', ');

  const Row = ({ label, a, campus, total }: { label: string; a: Agg; campus: string; total?: boolean }) => {
    const open = () => go('records', { campus });
    return (
      <tr className={total ? 'tot' : 'row'} {...(total ? {} : {
        tabIndex: 0, role: 'button', onClick: open,
        onKeyDown: (e: React.KeyboardEvent) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } },
      })}>
        <td><b>{label}</b></td><td>{a.trips}</td><td><b>{num(a.att)}</b></td>{money ? <><td>{a.paidN}</td><td>{peso(a.released)}</td>
        <td className="w">{a.unpaidN}</td><td className="w">{peso(a.unpaidAmt)}</td></> : null}
        <td><Change campus={campus} A={C.W[0]} B={C.W[1]} /></td>
        {weekly ? null : <td><Change campus={campus} A={C.M[0]} B={C.M[1]} /></td>}
        {money ? <td><span className={`rate t-${tone(payRate(a))}`}><i><b style={{ width: payRate(a) + '%' }} /></i>{pct(a.paidN, a.trips)}</span></td> : null}
      </tr>
    );
  };

  return (
    <div className="card flush">
      <div className="hd"><div><h2>Campus performance</h2><p className="sub">{rows.length} {rows.length === 1 ? 'campus' : 'campuses'} · click a heading to sort · each row is one campus</p></div>
        <div className="hd-act">{table.search}<button className="go up" onClick={() => go('campuses')}>Explore campuses</button></div></div>
      {waitingNote ? <p className="sub" style={{ margin: '0 16px 8px' }}>Only approved bookings are counted here. Waiting for approval, not counted yet: {waitingNote}.</p> : null}
      <div className="scroll"><table><thead><tr>
        <Th k="campus">Campus</Th><Th k="trips" first={-1}>Groups / trips</Th><Th k="att" first={-1}>Attendees</Th>{money ? <><Th k="paidN" first={-1}>Paid count</Th>
        <Th k="released" first={-1}>Released</Th><Th k="unpaidN" first={-1}>Unpaid count</Th><Th k="unpaidAmt" first={-1}>Unpaid amount</Th></> : null}
        <th title={C.wl}>Attendees WoW</th>{weekly ? null : <th title={C.ml}>Attendees MoM</th>}{money ? <Th k="rate" first={-1}>Payment rate</Th> : null}
      </tr></thead><tbody>
        {visibleRows.map(([c, a]) => <Row key={c} label={c} a={a} campus={c} />)}
        <Row label={rows.length > 1 ? 'All campuses' : 'Total'} a={tot} campus="" total />
      </tbody></table></div>
      {table.pager}
      <div className="pager"><span>{money ? `Requested: ${peso(tot.requested)} across ${tot.trips} payout records · unpaid = subsidy amount not yet released` : `${tot.trips} trips`}</span><span>WoW {C.wl}{weekly ? '' : ' · MoM ' + C.ml}</span></div>
    </div>
  );
}
