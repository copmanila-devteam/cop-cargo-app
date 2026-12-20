import { Combobox } from '../components/Combobox';
import { DrillContext } from '../components/DrillContext';
import { useState } from 'react';
import { useReports } from '../state/ReportsContext';
import { inScope, matchFilter } from '../lib/metrics';
import { dateLabel, num, peso } from '../lib/format';
import { VIEWER } from '../lib/api';
import { canSeeAmounts } from '../lib/roles';
import { Carousel } from '../components/Carousel';
import { useTable } from '../lib/useTable';
import { rosterDayChoices, todayOf } from '../lib/liveBoard';

/** Everyone availing the subsidy on a chosen day and service, with arrived / late status. */
export function Roster() {
  const money = canSeeAmounts(VIEWER);
  const { dataset, ui, scope, go } = useReports();
  // Every day of the current week is offered, also a day with no trips yet, then the latest earlier days that have trips
  const days = rosterDayChoices(dataset.rows.map(trip => trip.date), todayOf(dataset));
  // A click from the Arrivals panel brings its day (d0) and service in the address.
  const [day, setDay] = useState(ui.d0 && ui.d0 === ui.d1 ? ui.d0 : dataset.dmax);
  const [svc, setSvc] = useState(ui.f?.service || 'All');
  const onDay = dataset.rows.filter(trip => trip.date === day && inScope(trip, scope));
  const services = [...new Set(onDay.map(trip => trip.serviceCode))].sort();
  const rows = onDay.filter(trip => svc === 'All' || trip.serviceCode === svc).sort((trip, otherTrip) => (trip.timestamp < otherTrip.timestamp ? 1 : -1));
  const byCampus = new Map<string, typeof rows>();
  for (const trip of rows) byCampus.set(trip.campus, [...(byCampus.get(trip.campus) ?? []), trip]);
  const table = useTable(rows, {
    text: trip => `${trip.driverName} ${trip.campus} ${trip.serviceCode}`, placeholder: 'Filter by leader, campus or service',
    filters: [{ key: 'leader', label: 'Leader', value: trip => trip.driverName }, { key: 'campus', label: 'Campus', value: trip => trip.campus }, { key: 'service', label: 'Service', value: trip => trip.serviceCode }],
    get: (trip, key) => ({ leader: trip.driverName, campus: trip.campus, service: trip.serviceCode, arrived: trip.timestamp, members: trip.memberCount, released: trip.releasedAmount } as Record<string, unknown>)[key],
  });
  return (
    <section className="sec">
      <div className="hd"><div><h2>Service roster</h2><p className="sub">Leaders on duty and who has arrived.</p></div>
        <span className="filters"><Combobox aria-label="Day" value={day} onChange={event => { setDay(event.target.value); setSvc('All'); }}>{days.map(dayOption => <option key={dayOption}>{dayOption}</option>)}</Combobox>
          <Combobox aria-label="Service" value={svc} onChange={event => { setSvc(event.target.value); }}><option>All</option>{services.map(serviceOption => <option key={serviceOption}>{serviceOption}</option>)}</Combobox></span></div>
      <DrillContext noun={rows.length === 1 ? 'leader' : 'leaders'} count={rows.length} amount={money ? rows.reduce((total, trip) => total + trip.releasedAmount, 0) : undefined}
        parts={svc !== 'All' || day !== dataset.dmax ? [dateLabel(day), ...(svc !== 'All' ? [`${svc} service`] : [])] : []}
        onClear={() => { setDay(dataset.dmax); setSvc('All'); }} />
      {byCampus.size ? <Carousel label="Campuses on duty">{[...byCampus.entries()].map(([campus, trips]) => (
        <div key={campus} className="card kpi"><div className="l">{campus} campus</div><div className="n">{num(trips.length)} leader{trips.length === 1 ? '' : 's'}</div>
          <div className="s">{num(trips.reduce((total, trip) => total + trip.memberCount, 0))} members{money ? ` · ${peso(trips.reduce((total, trip) => total + trip.releasedAmount, 0))} released` : ''}</div></div>))}</Carousel> : null}
      {table.search}
      <div className="card flush">
        <div className="scroll"><table><thead><tr><table.Th k="leader">Leader</table.Th><table.Th k="campus">Campus</table.Th><table.Th k="service">Service</table.Th><table.Th k="arrived">Arrived</table.Th><table.Th k="members" first={-1}>Members</table.Th>{money ? <table.Th k="released" first={-1}>Released</table.Th> : null}</tr></thead><tbody>
          {table.items.map(trip => {
            const late = matchFilter(trip, { flag: 'late' });
            return (<tr key={trip.id} onClick={() => go('records', { leader: trip.driverName }, { d0: trip.date, d1: trip.date })} style={{ cursor: 'pointer' }}>
              <td><b>{trip.driverName || '(No name)'}</b></td><td>{trip.campus}</td><td>{trip.serviceCode}</td><td className={late ? 'w' : ''}>{trip.timestamp.slice(11)}{late ? ` · late ${trip.lateMinutes} min` : ''}</td>
              <td>{trip.memberCount}</td>{money ? <td>{peso(trip.releasedAmount)}</td> : null}</tr>);
          })}
        </tbody></table>{table.total ? null : <div className="empty">No leaders match.</div>}</div>
        {table.pager}
      </div>
    </section>
  );
}
