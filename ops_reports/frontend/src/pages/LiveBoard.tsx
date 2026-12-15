import { useReports } from '../state/ReportsContext';
import { inScope, matchFilter } from '../lib/metrics';
import { num } from '../lib/format';
import { Carousel } from '../components/Carousel';

/** Vehicles and leaders for the latest day, newest first, one row each. A row opens that leader's records. */
export function LiveBoard() {
  const { dataset, scope, go } = useReports();
  const rows = dataset.rows.filter(trip => trip.date === dataset.dmax && inScope(trip, scope)).sort((trip, b) => (trip.timestamp < b.timestamp ? 1 : -1));
  const late = rows.filter(trip => matchFilter(trip, { flag: 'late' })).length;
  return (
    <section className="sec">
      <div className="hd"><div><h2>Live board</h2><p className="sub">Vehicles and leaders on {dataset.dmax}, the portal is checked every 30 seconds and the records refresh every minute. New arrivals show first.</p></div></div>
      <Carousel label="Board figures">
        <div className="card kpi"><div className="l">Vehicles</div><div className="n">{num(rows.length)}</div><div className="s">arrived</div></div>
        <div className="card kpi"><div className="l">Members</div><div className="n">{num(rows.reduce((a, trip) => a + trip.memberCount, 0))}</div><div className="s">checked in</div></div>
        <div className={'card kpi' + (late ? ' warn' : '')}><div className="l">Late</div><div className="n">{num(late)}</div><div className="s">of {num(rows.length)} vehicles</div></div>
      </Carousel>
      {rows.length ? (
        <div className="card flush">
          <div className="scroll">
            <table className="live-table">
              <thead><tr><th>Time</th><th>Leader</th><th>Campus</th><th>Vehicle</th><th>Service</th><th className="num">Members</th><th>Status</th></tr></thead>
              <tbody>{rows.map(trip => (
                <tr key={trip.id} className="clickable" onClick={() => go('records', { leader: trip.driverName }, { d0: trip.date, d1: trip.date })}>
                  <td>{trip.timestamp.slice(11)}</td>
                  <td><button type="button" className="linkish" onClick={event => { event.stopPropagation(); go('records', { leader: trip.driverName }, { d0: trip.date, d1: trip.date }); }}><b>{trip.driverName || '(No name)'}</b></button></td>
                  <td>{trip.campus}</td>
                  <td>{trip.vehicle}</td>
                  <td>{trip.serviceCode}</td>
                  <td className="num">{num(trip.memberCount)}</td>
                  <td><span className={'live-status' + (trip.lateMinutes != null ? ' late' : '')}>{trip.lateMinutes != null ? `Late ${trip.lateMinutes} min` : 'On time'}</span></td>
                </tr>))}</tbody>
            </table>
          </div>
        </div>
      ) : <div className="card empty">No vehicles on this day.</div>}
    </section>
  );
}
