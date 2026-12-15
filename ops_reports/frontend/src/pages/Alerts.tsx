import { useEffect, useMemo, useState } from 'react';
import { NotificationPanel } from '../components/NotificationPanel';
import { TeamsAlertsPanel } from '../components/TeamsAlertsPanel';
import { fetchAlertFeed, VIEWER, type AlertLevel, type ServerAlert } from '../lib/api';
import { ALERT_CATEGORY_LABEL, buildAlerts, type Alert } from '../lib/alerts';
import { roleFromViewer } from '../lib/roles';
import { useReports } from '../state/ReportsContext';
import type { RecordFilter, View, DateRange, Period } from '../lib/types';

/** One row on the page: a data alert built in the browser or a portal alert from the server. */
interface ShownAlert { id: string; category: string; campus: string; level: AlertLevel; title: string; detail: string; view: View; filter?: RecordFilter; range?: DateRange; period?: Period }

const LEVEL_ORDER: Record<AlertLevel, number> = { bad: 0, warn: 1, info: 2 };

/** Server alerts count everything still waiting, whatever its date, at one campus: open them the same way. */
const fromServer = (alert: ServerAlert): ShownAlert => ({
  id: alert.id, category: alert.category, campus: alert.campus, level: alert.level, title: alert.title, detail: alert.detail, view: alert.view,
  filter: alert.campus ? { campus: alert.campus } : undefined, period: 'all',
});
const fromData = (alert: Alert): ShownAlert => ({ ...alert, campus: '' });

/** Notification centre: what needs attention now. Filter by type or campus; choose what reaches your email below. */
export function Alerts() {
  const { dataset, go } = useReports();
  const [serverAlerts, setServerAlerts] = useState<ServerAlert[] | null>(null);
  const [categoryFilter, setCategoryFilter] = useState('');
  const [campusFilter, setCampusFilter] = useState('');
  useEffect(() => { fetchAlertFeed().then(feed => setServerAlerts(feed.alerts)).catch(() => setServerAlerts(null)); }, []);

  const dataAlerts = buildAlerts(dataset, roleFromViewer(VIEWER));
  const everyAlert = useMemo(() => {
    // The portal's per-campus approval alerts replace the single "waiting for approval" alert built in the browser.
    const fromBrowser = dataAlerts.filter(alert => !(serverAlerts && alert.id === 'pending')).map(fromData);
    return [...(serverAlerts ?? []).map(fromServer), ...fromBrowser].sort((first, second) => LEVEL_ORDER[first.level] - LEVEL_ORDER[second.level]);
  }, [dataAlerts, serverAlerts]);

  const categories = [...new Set(everyAlert.map(alert => alert.category))];
  const campuses = [...new Set(everyAlert.map(alert => alert.campus).filter(Boolean))].sort();
  const shown = everyAlert.filter(alert => (!categoryFilter || alert.category === categoryFilter) && (!campusFilter || alert.campus === campusFilter));

  return (
    <section className="sec">
      <div className="hd"><div><h2>Alerts</h2><p className="sub">What needs attention in the latest data ({dataset.dmax}). Open one to see the records behind it.</p></div></div>
      {categories.length > 1 || campuses.length ? <>
        <div className="chip-row" aria-label="Filter by type"><span className="chip-label">Type</span>
          <button className={'chip' + (!categoryFilter ? ' on' : '')} onClick={() => setCategoryFilter('')}>All</button>
          {categories.map(category => <button key={category} className={'chip' + (categoryFilter === category ? ' on' : '')} onClick={() => setCategoryFilter(categoryFilter === category ? '' : category)}>{ALERT_CATEGORY_LABEL[category] ?? category}</button>)}</div>
        {campuses.length ? <div className="chip-row" aria-label="Filter by campus"><span className="chip-label">Campus</span>
          <button className={'chip' + (!campusFilter ? ' on' : '')} onClick={() => setCampusFilter('')}>All</button>
          {campuses.map(campus => <button key={campus} className={'chip' + (campusFilter === campus ? ' on' : '')} onClick={() => setCampusFilter(campusFilter === campus ? '' : campus)}>{campus}</button>)}</div> : null}
      </> : null}
      {shown.length ? <div className="alert-list">{shown.map(alert => (
        <button key={alert.id} className={'card alert ' + alert.level} onClick={() => go(alert.view, alert.filter, alert.range, alert.period)}>
          <b>{alert.title}</b><span>{alert.detail}</span><i aria-hidden="true">›</i></button>))}</div>
        : <div className="card empty">{everyAlert.length ? 'No alert matches these filters.' : 'Nothing needs attention right now.'}</div>}
      {VIEWER ? <NotificationPanel /> : null}
      {VIEWER?.can_settings ? <TeamsAlertsPanel alerts={dataAlerts} dataDate={dataset.dmax} /> : null}
    </section>
  );
}
