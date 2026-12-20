import { useEffect, useMemo, useState } from 'react';
import { NotificationPanel } from '../components/NotificationPanel';
import { TeamsAlertsPanel } from '../components/TeamsAlertsPanel';
import { fetchAlertFeed, markAlertsRead, VIEWER, type AlertLevel, type ServerAlert } from '../lib/api';
import { dataAlertKey, isAlertShown, unreadKeysOf, type AlertVisibility } from '../lib/alertRead';
import { ALERT_CATEGORY_LABEL, buildAlerts, type Alert } from '../lib/alerts';
import { roleFromViewer } from '../lib/roles';
import { useReports } from '../state/ReportsContext';
import type { RecordFilter, View, DateRange, Period } from '../lib/types';

/** One row on the page: a data alert built in the browser or a portal alert from the server. */
interface ShownAlert { id: string; key: string; category: string; campus: string; level: AlertLevel; title: string; detail: string; view: View; filter?: RecordFilter; range?: DateRange; period?: Period }

const LEVEL_ORDER: Record<AlertLevel, number> = { bad: 0, warn: 1, info: 2 };

/** Server alerts count everything still waiting, whatever its date, at one campus: open them the same way. */
const fromServer = (alert: ServerAlert): ShownAlert => ({
  id: alert.id, key: alert.key, category: alert.category, campus: alert.campus, level: alert.level, title: alert.title, detail: alert.detail, view: alert.view,
  filter: alert.campus ? { campus: alert.campus } : undefined, period: 'all',
});
const fromData = (alert: Alert, dataDate: string): ShownAlert => ({ ...alert, campus: '', key: dataAlertKey(dataDate, alert) });

/** Notification centre: what needs attention now. Filter by type or campus; choose what reaches your email below. */
export function Alerts() {
  const { dataset, go } = useReports();
  const [serverAlerts, setServerAlerts] = useState<ServerAlert[] | null>(null);
  const [categoryFilter, setCategoryFilter] = useState('');
  const [campusFilter, setCampusFilter] = useState('');
  const [readKeys, setReadKeys] = useState<ReadonlySet<string>>(new Set());
  const [visibility, setVisibility] = useState<AlertVisibility>('unread');
  const [markError, setMarkError] = useState('');
  useEffect(() => {
    fetchAlertFeed().then(feed => { setServerAlerts(feed.alerts); setReadKeys(new Set(feed.read_keys ?? [])); }).catch(() => setServerAlerts(null));
  }, []);
  /** Read marks are kept on the portal for this person, so they follow them to another device. */
  const markRead = (keys: string[]) => {
    if (!keys.length) return;
    setReadKeys(current => new Set([...current, ...keys]));
    markAlertsRead(keys).then(result => { setReadKeys(new Set(result.read_keys)); setMarkError(''); })
      .catch(() => setMarkError('Could not save the read mark. It will show as unread again after a reload.'));
  };

  const dataAlerts = buildAlerts(dataset, roleFromViewer(VIEWER));
  const everyAlert = useMemo(() => {
    // The portal's per-campus approval alerts replace the single "waiting for approval" alert built in the browser.
    const fromBrowser = dataAlerts.filter(alert => !(serverAlerts && alert.id === 'pending')).map(alert => fromData(alert, dataset.dmax));
    return [...(serverAlerts ?? []).map(fromServer), ...fromBrowser].sort((first, second) => LEVEL_ORDER[first.level] - LEVEL_ORDER[second.level]);
  }, [dataAlerts, serverAlerts, dataset.dmax]);

  const categories = [...new Set(everyAlert.map(alert => alert.category))];
  const campuses = [...new Set(everyAlert.map(alert => alert.campus).filter(Boolean))].sort();
  const matchingFilters = everyAlert.filter(alert => (!categoryFilter || alert.category === categoryFilter) && (!campusFilter || alert.campus === campusFilter));
  const shown = matchingFilters.filter(alert => isAlertShown(alert.key, readKeys, visibility));
  const unreadKeys = unreadKeysOf(everyAlert.map(alert => alert.key), readKeys);

  return (
    <section className="sec">
      <div className="hd"><div><h2>Alerts</h2><p className="sub">What needs attention in the latest data ({dataset.dmax}). Open one to see the records behind it. {unreadKeys.length} unread.</p></div>
        {VIEWER ? <button type="button" className="btn ghost" disabled={!unreadKeys.length} onClick={() => markRead(unreadKeys)}>Mark all as read</button> : null}</div>
      <div className="chip-row" aria-label="Show read or unread"><span className="chip-label">Show</span>
        <button className={'chip' + (visibility === 'unread' ? ' on' : '')} aria-pressed={visibility === 'unread'} onClick={() => setVisibility('unread')}>Unread ({unreadKeys.length})</button>
        <button className={'chip' + (visibility === 'all' ? ' on' : '')} aria-pressed={visibility === 'all'} onClick={() => setVisibility('all')}>All ({everyAlert.length})</button></div>
      {markError ? <div className="note"><span>{markError}</span></div> : null}
      {categories.length > 1 || campuses.length ? <>
        <div className="chip-row" aria-label="Filter by type"><span className="chip-label">Type</span>
          <button className={'chip' + (!categoryFilter ? ' on' : '')} onClick={() => setCategoryFilter('')}>All</button>
          {categories.map(category => <button key={category} className={'chip' + (categoryFilter === category ? ' on' : '')} onClick={() => setCategoryFilter(categoryFilter === category ? '' : category)}>{ALERT_CATEGORY_LABEL[category] ?? category}</button>)}</div>
        {campuses.length ? <div className="chip-row" aria-label="Filter by campus"><span className="chip-label">Campus</span>
          <button className={'chip' + (!campusFilter ? ' on' : '')} onClick={() => setCampusFilter('')}>All</button>
          {campuses.map(campus => <button key={campus} className={'chip' + (campusFilter === campus ? ' on' : '')} onClick={() => setCampusFilter(campusFilter === campus ? '' : campus)}>{campus}</button>)}</div> : null}
      </> : null}
      {shown.length ? <div className="alert-list">{shown.map(alert => {
        const isRead = readKeys.has(alert.key);
        return (
          <div key={alert.key} className={'card alert-row ' + alert.level + (isRead ? ' read' : '')}>
            <button type="button" className="alert-open" onClick={() => go(alert.view, alert.filter, alert.range, alert.period)}>
              <b>{alert.title}</b><span>{alert.detail}</span></button>
            {isRead ? <span className="pill">Read</span>
              : VIEWER ? <button type="button" className="btn ghost" onClick={() => markRead([alert.key])}>Mark as read</button> : null}
          </div>);
      })}</div>
        : <div className="card empty">{!everyAlert.length ? 'Nothing needs attention right now.' : matchingFilters.length ? 'Everything here is read. Choose All to see it again.' : 'No alert matches these filters.'}</div>}
      {VIEWER ? <NotificationPanel /> : null}
      {VIEWER?.can_settings ? <TeamsAlertsPanel alerts={dataAlerts} dataDate={dataset.dmax} /> : null}
    </section>
  );
}
