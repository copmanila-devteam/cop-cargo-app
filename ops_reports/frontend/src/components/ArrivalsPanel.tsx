import { VIEWER } from '../lib/api';
import { roleFromViewer, type RoleKey } from '../lib/roles';
import { inScope, matchFilter } from '../lib/metrics';
import { num } from '../lib/format';
import { useReports } from '../state/ReportsContext';
import { Carousel } from './Carousel';

export const ARRIVAL_ROLES: RoleKey[] = ['pastor', 'management', 'admin'];

/** Latest day's arrivals by service: how many leaders arrived, how many late. Opens the roster. */
export function ArrivalsPanel({ compact = false }: { compact?: boolean }) {
  const { dataset, scope, go } = useReports();
  if (!ARRIVAL_ROLES.includes(roleFromViewer(VIEWER))) return null;
  const day = dataset.rows.filter(trip => trip.date === dataset.dmax && inScope(trip, scope));
  if (!day.length) return null;
  const tripsByService = new Map<string, typeof day>();
  for (const trip of day) tripsByService.set(trip.serviceCode, [...(tripsByService.get(trip.serviceCode) ?? []), trip]);
  if (compact) {
    const arrivedCount = day.length;
    const lateCount = day.filter(trip => matchFilter(trip, { flag: 'late' })).length;
    const memberCount = day.reduce((total, trip) => total + trip.memberCount, 0);
    return (
      <section className="card approvals-panel" aria-label="Arrivals">
        <div className="ap-l">
          <div><h2>Arrivals on {dataset.dmax}</h2>
            <p className="sub">{lateCount ? `${lateCount} late` : 'All on time'} · {num(memberCount)} members · {tripsByService.size} service{tripsByService.size === 1 ? '' : 's'}</p></div>
        </div>
        <div className="ap-r"><div className="ap-n">{num(arrivedCount)}</div>
          <div className="ap-act"><button className="btn" onClick={() => go('roster', {}, { d0: dataset.dmax, d1: dataset.dmax })}>Open roster</button></div></div>
      </section>
    );
  }
  return (
    <section className="sec">
      <div className="hd"><div><h2>Arrivals on {dataset.dmax}</h2><p className="sub">Leaders who reached the venue, by service.</p></div>
        <button className="btn reload" onClick={() => go('roster', {}, { d0: dataset.dmax, d1: dataset.dmax })}>Open roster</button></div>
      <Carousel label="Arrivals by service">{[...tripsByService.entries()].map(([svc, trips]) => {
        const late = trips.filter(trip => matchFilter(trip, { flag: 'late' })).length;
        return (
          <button key={svc} className={'card stat' + (late ? ' warnc' : '')} onClick={() => go('roster', { service: svc }, { d0: dataset.dmax, d1: dataset.dmax })}>
            <span>{svc}</span><b>{num(trips.length)} arrived</b><em className={late ? 'w' : ''}>{late ? `${late} late` : 'All on time'} · {num(trips.reduce((a, trip) => a + trip.memberCount, 0))} members</em></button>);
      })}</Carousel>
    </section>
  );
}
