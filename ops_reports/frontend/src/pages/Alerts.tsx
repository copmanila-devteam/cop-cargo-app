import { TeamsAlertsPanel } from '../components/TeamsAlertsPanel';
import { VIEWER } from '../lib/api';
import { buildAlerts } from '../lib/alerts';
import { roleFromViewer } from '../lib/roles';
import { useReports } from '../state/ReportsContext';

/** Notification centre: what needs attention now, built from the loaded data. */
export function Alerts() {
  const { ds, go } = useReports();
  const list = buildAlerts(ds, roleFromViewer(VIEWER));
  return (
    <section className="sec">
      <div className="hd"><div><h2>Alerts</h2><p className="sub">What needs attention in the latest data ({ds.dmax}). Open one to see the records behind it.</p></div></div>
      {list.length ? <div className="alert-list">{list.map(a => (
        <button key={a.id} className={'card alert ' + a.level} onClick={() => go(a.view, a.filter)}>
          <b>{a.title}</b><span>{a.detail}</span><i aria-hidden="true">›</i></button>))}</div>
        : <div className="card empty">Nothing needs attention right now.</div>}
      {VIEWER?.can_settings ? <TeamsAlertsPanel alerts={list} dataDate={ds.dmax} /> : null}
    </section>
  );
}
