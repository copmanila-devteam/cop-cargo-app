import { useState } from 'react';
import { useReports } from '../state/ReportsContext';
import { inScope, matchFilter } from '../lib/metrics';
import { num, peso } from '../lib/format';
import { VIEWER } from '../lib/api';
import { canSeeAmounts } from '../lib/roles';
import { Carousel } from '../components/Carousel';
import { useTable } from '../lib/useTable';

/** Everyone availing the subsidy on a chosen day and service, with arrived / late status. */
export function Roster() {
  const money = canSeeAmounts(VIEWER);
  const { ds, scope, go } = useReports();
  const days = [...new Set(ds.rows.map(t => t.date))].sort().reverse().slice(0, 14);
  const [day, setDay] = useState(ds.dmax);
  const [svc, setSvc] = useState('All');
  const onDay = ds.rows.filter(t => t.date === day && inScope(t, scope));
  const services = [...new Set(onDay.map(t => t.serviceCode))].sort();
  const rows = onDay.filter(t => svc === 'All' || t.serviceCode === svc).sort((a, b) => (a.timestamp < b.timestamp ? -1 : 1));
  const byCampus = new Map<string, typeof rows>();
  for (const t of rows) byCampus.set(t.campus, [...(byCampus.get(t.campus) ?? []), t]);
  const table = useTable(rows, {
    text: t => `${t.driverName} ${t.campus} ${t.serviceCode}`, placeholder: 'Filter by leader, campus or service',
    filters: [{ key: 'leader', label: 'Leader', value: t => t.driverName }, { key: 'campus', label: 'Campus', value: t => t.campus }, { key: 'service', label: 'Service', value: t => t.serviceCode }],
    get: (t, k) => ({ leader: t.driverName, campus: t.campus, service: t.serviceCode, arrived: t.timestamp, members: t.memberCount, released: t.releasedAmount } as Record<string, unknown>)[k],
  });
  return (
    <section className="sec">
      <div className="hd"><div><h2>Service roster</h2><p className="sub">Leaders on duty and who has arrived.</p></div>
        <span className="filters"><select aria-label="Day" value={day} onChange={e => { setDay(e.target.value); setSvc('All'); }}>{days.map(d => <option key={d}>{d}</option>)}</select>
          <select aria-label="Service" value={svc} onChange={e => { setSvc(e.target.value); }}><option>All</option>{services.map(s => <option key={s}>{s}</option>)}</select></span></div>
      {byCampus.size ? <Carousel label="Campuses on duty">{[...byCampus.entries()].map(([c, l]) => (
        <div key={c} className="card kpi"><div className="l">{c} campus</div><div className="n">{num(l.length)} leader{l.length === 1 ? '' : 's'}</div>
          <div className="s">{num(l.reduce((a, t) => a + t.memberCount, 0))} members{money ? ` · ${peso(l.reduce((a, t) => a + t.releasedAmount, 0))} released` : ''}</div></div>))}</Carousel> : null}
      {table.search}
      <div className="card flush">
        <div className="scroll"><table><thead><tr><table.Th k="leader">Leader</table.Th><table.Th k="campus">Campus</table.Th><table.Th k="service">Service</table.Th><table.Th k="arrived">Arrived</table.Th><table.Th k="members" first={-1}>Members</table.Th>{money ? <table.Th k="released" first={-1}>Released</table.Th> : null}</tr></thead><tbody>
          {table.items.map(t => {
            const late = matchFilter(t, { flag: 'late' });
            return (<tr key={t.id} onClick={() => go('records', { leader: t.driverName })} style={{ cursor: 'pointer' }}>
              <td><b>{t.driverName || '(No name)'}</b></td><td>{t.campus}</td><td>{t.serviceCode}</td><td className={late ? 'w' : ''}>{t.timestamp.slice(11)}{late ? ` · late ${t.lateMinutes} min` : ''}</td>
              <td>{t.memberCount}</td>{money ? <td>{peso(t.releasedAmount)}</td> : null}</tr>);
          })}
        </tbody></table>{table.total ? null : <div className="empty">No leaders match.</div>}</div>
        {table.pager}
      </div>
    </section>
  );
}
