import { useReports } from '../state/ReportsContext';
import { inScope, matchFilter } from '../lib/metrics';
import { num } from '../lib/format';
import { Carousel } from '../components/Carousel';
import { NeedsBackend } from '../components/NeedsBackend';

/** Vehicles and leaders for the latest day. Each card opens that leader's records. */
export function LiveBoard() {
  const { ds, scope, go } = useReports();
  const rows = ds.rows.filter(t => t.date === ds.dmax && inScope(t, scope)).sort((a, b) => (a.timestamp < b.timestamp ? -1 : 1));
  const late = rows.filter(t => matchFilter(t, { flag: 'late' })).length;
  return (
    <section className="sec">
      <div className="hd"><div><h2>Live board</h2><p className="sub">Vehicles and leaders on {ds.dmax}, as of the last load.</p></div></div>
      <Carousel label="Board figures">
        <div className="card kpi"><div className="l">Vehicles</div><div className="n">{num(rows.length)}</div><div className="s">arrived</div></div>
        <div className="card kpi"><div className="l">Members</div><div className="n">{num(rows.reduce((a, t) => a + t.memberCount, 0))}</div><div className="s">checked in</div></div>
        <div className={'card kpi' + (late ? ' warn' : '')}><div className="l">Late</div><div className="n">{num(late)}</div><div className="s">of {num(rows.length)} vehicles</div></div>
      </Carousel>
      {rows.length ? <Carousel label="Vehicles">{rows.map(t => (
        <button key={t.id} className="card stat" onClick={() => go('records', { leader: t.driverName })}>
          <span>{t.vehicle} · {t.campus}</span><b>{t.driverName || '(No name)'}</b>
          <em className={t.lateMinutes != null ? 'w' : ''}>{t.memberCount} members · {t.timestamp.slice(11)} · {t.lateMinutes != null ? `late ${t.lateMinutes} min` : 'on time'}</em></button>))}</Carousel>
        : <div className="card empty">No vehicles on this day.</div>}
      <NeedsBackend items={[
        { what: 'Live refresh', needs: 'A short polling interval or a push channel on /reports/api/records/. The board updates only when the page reloads.' },
        { what: 'Seats filled out of capacity', needs: 'Vehicle capacity (seats) exposed in the records API; today only the member count is sent.' },
        { what: 'Guest list per vehicle', needs: 'Passenger names are already sent per record; showing them here only needs a drawer.' },
      ]} />
    </section>
  );
}
