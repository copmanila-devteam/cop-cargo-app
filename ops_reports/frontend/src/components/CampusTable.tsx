import { useReports } from '../state/ReportsContext';
import { agg, payRate, sumMembers, tone } from '../lib/metrics';
import { num, pct, peso } from '../lib/format';
import { isWeekly } from '../lib/dataset';
import { useSort } from '../lib/useSort';
import type { Agg, Trip } from '../lib/types';

function Change({ campus, A, B }: { campus: string; A: Trip[]; B: Trip[] | null }) {
  const pick = (l: Trip[]) => sumMembers(l.filter(t => !campus || t.campus === campus));
  const x = pick(A), y = B ? pick(B) : null;
  if (y == null || !y) return <>{x && y === 0 ? <span className="d up">New</span> : '–'}</>;
  return <span className={`d ${x > y ? 'up' : x < y ? 'bad' : 'flat'}`}>{x >= y ? '+' : ''}{(((x - y) / y) * 100).toFixed(1)}%</span>;
}

export function CampusTable() {
  const { ds, cur, C, settings, go, ui } = useReports();
  const weekly = isWeekly(ui.period);
  const rule = settings.unpaid;
  const { apply, Th } = useSort();
  const ranked = ds.campuses
    .map(c => [c, agg(cur.filter(t => t.campus === c), rule)] as const)
    .filter(x => x[1].trips).sort((a, b) => b[1].att - a[1].att);
  const rows = apply([...ranked], ([c, a], k) => k === 'campus' ? c : k === 'rate' ? payRate(a) : (a as unknown as Record<string, number>)[k]);
  const tot = agg(cur, rule);

  const Row = ({ label, a, campus, total }: { label: string; a: Agg; campus: string; total?: boolean }) => {
    const open = () => go('records', { campus });
    return (
      <tr className={total ? 'tot' : 'row'} {...(total ? {} : {
        tabIndex: 0, role: 'button', onClick: open,
        onKeyDown: (e: React.KeyboardEvent) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } },
      })}>
        <td><b>{label}</b></td><td>{a.trips}</td><td><b>{num(a.att)}</b></td><td>{a.paidN}</td><td>{peso(a.released)}</td>
        <td className="w">{a.unpaidN}</td><td className="w">{peso(a.unpaidAmt)}</td>
        <td><Change campus={campus} A={C.W[0]} B={C.W[1]} /></td>
        {weekly ? null : <td><Change campus={campus} A={C.M[0]} B={C.M[1]} /></td>}
        <td><span className={`rate t-${tone(payRate(a))}`}><i><b style={{ width: payRate(a) + '%' }} /></i>{pct(a.paidN, a.trips)}</span></td>
      </tr>
    );
  };

  return (
    <div className="card flush">
      <div className="hd"><div><h2>Campus performance</h2><p className="sub">{rows.length} campuses · click a heading to sort · each subsidy request belongs to one CarGo trip</p></div>
        <button className="go up" onClick={() => go('campuses')}>Explore campuses</button></div>
      <div className="scroll"><table><thead><tr>
        <Th k="campus">Campus</Th><Th k="trips" first={-1}>Groups / trips</Th><Th k="att" first={-1}>Attendees</Th><Th k="paidN" first={-1}>Paid count</Th>
        <Th k="released" first={-1}>Released</Th><Th k="unpaidN" first={-1}>Unpaid count</Th><Th k="unpaidAmt" first={-1}>Unpaid amount</Th>
        <th title={C.wl}>Attendees WoW</th>{weekly ? null : <th title={C.ml}>Attendees MoM</th>}<Th k="rate" first={-1}>Payment rate</Th>
      </tr></thead><tbody>
        {rows.map(([c, a]) => <Row key={c} label={c} a={a} campus={c} />)}
        <Row label={rows.length > 1 ? 'All campuses' : 'Total'} a={tot} campus="" total />
      </tbody></table></div>
      <div className="pager"><span>Requested: {peso(tot.requested)} across {tot.trips} payout records · unpaid = subsidy amount not yet released</span><span>WoW {C.wl}{weekly ? '' : ' · MoM ' + C.ml}</span></div>
    </div>
  );
}
