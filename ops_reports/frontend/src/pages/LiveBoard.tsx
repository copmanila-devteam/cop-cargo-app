import { useState } from 'react';
import { useReports } from '../state/ReportsContext';
import { inScope } from '../lib/metrics';
import { dateLabel, num } from '../lib/format';
import { campusTotals, todayOf } from '../lib/liveBoard';
import { useLiveActivity } from '../lib/liveActivity';
import { Carousel } from '../components/Carousel';

const ALL_CAMPUSES = 'All';

/** Today's vehicles and leaders, newest first. Pick a campus card to see only that campus. A row opens that leader's records. */
export function LiveBoard() {
  const { dataset, scope, go } = useReports();
  const [selectedCampus, setSelectedCampus] = useState(ALL_CAMPUSES);
  const { isChecking, lastCheckedAt } = useLiveActivity();
  const lastCheckedTime = lastCheckedAt ? new Date(lastCheckedAt).toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '';
  const today = todayOf(dataset);
  const todaysTrips = dataset.rows.filter(trip => trip.date === today && inScope(trip, scope)).sort((trip, otherTrip) => (trip.timestamp < otherTrip.timestamp ? 1 : -1));
  const campusesInScope = scope.campus === ALL_CAMPUSES ? dataset.campuses : dataset.campuses.filter(campus => campus === scope.campus);
  const totalsByCampus = campusTotals(todaysTrips, campusesInScope);
  const shownCampus = campusesInScope.includes(selectedCampus) ? selectedCampus : ALL_CAMPUSES;
  const rows = shownCampus === ALL_CAMPUSES ? todaysTrips : todaysTrips.filter(trip => trip.campus === shownCampus);
  const lateToday = todaysTrips.filter(trip => trip.lateMinutes != null).length;
  const summaryOf = (members: number, late: number) => `${num(members)} members${late ? ` · ${num(late)} late` : ''}`;
  return (
    <section className="sec">
      <div className="hd"><div><h2>Live board</h2><p className="sub">Everything booked today, {dateLabel(today)}. The portal is checked every 30 seconds and the records refresh every minute. New arrivals show first.</p></div></div>
      {/* The trips stay on screen while the portal is asked for new ones; only this bar moves. */}
      <div className={'live-bar' + (isChecking ? ' on' : '')} role="status" aria-live="polite">
        <div className="live-bar-track" aria-hidden="true"><i /></div>
        <span className="live-bar-text">{isChecking ? 'Checking for new trips…' : lastCheckedTime ? `Up to date. Last checked ${lastCheckedTime}.` : 'Waiting for the first check.'}</span>
      </div>
      <Carousel label="Campuses today">
        <button type="button" aria-pressed={shownCampus === ALL_CAMPUSES} className={'card kpi' + (shownCampus === ALL_CAMPUSES ? ' on' : '')} onClick={() => setSelectedCampus(ALL_CAMPUSES)}>
          <div className="l">All campuses</div><div className="n">{num(todaysTrips.length)}</div><div className="s">{summaryOf(todaysTrips.reduce((total, trip) => total + trip.memberCount, 0), lateToday)}</div></button>
        {totalsByCampus.map(total => (
          <button type="button" key={total.campus} aria-pressed={shownCampus === total.campus} className={'card kpi' + (shownCampus === total.campus ? ' on' : '') + (total.late ? ' warn' : '')} onClick={() => setSelectedCampus(total.campus)}>
            <div className="l">{total.campus}</div><div className="n">{num(total.trips)}</div><div className="s">{summaryOf(total.members, total.late)}</div></button>))}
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
      ) : <div className="card empty">{shownCampus === ALL_CAMPUSES ? 'No trips yet today.' : `No trips yet today for ${shownCampus}.`} This page updates by itself.</div>}
    </section>
  );
}
