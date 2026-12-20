import { useEffect, useMemo, useState } from 'react';
import { markAlertsAsRead, refreshAlertFeed, useAlertFeed } from '../lib/useAlertFeed';
import { NotificationPanel } from '../components/NotificationPanel';
import { TeamsAlertsPanel } from '../components/TeamsAlertsPanel';
import { VIEWER } from '../lib/api';
import { isAlertShown, mergeAlerts, unreadKeysOf, type AlertVisibility } from '../lib/alertRead';
import { ALERT_CATEGORY_LABEL, buildAlerts } from '../lib/alerts';
import { momentLabel } from '../lib/format';
import { roleFromViewer } from '../lib/roles';
import { useReports } from '../state/ReportsContext';

/** Notification centre: what needs attention now. Filter by type or campus; choose what reaches your email below. */
export function Alerts() {
  const { dataset, go } = useReports();
  const { portalAlerts, readKeys, markError } = useAlertFeed();
  const [categoryFilter, setCategoryFilter] = useState('');
  const [campusFilter, setCampusFilter] = useState('');
  const [visibility, setVisibility] = useState<AlertVisibility>('unread');
  /** The menu badge loads the alerts once; opening this page asks again so the list is fresh. */
  useEffect(() => { refreshAlertFeed(); }, []);
  const markRead = markAlertsAsRead;

  const dataAlerts = buildAlerts(dataset, roleFromViewer(VIEWER));
  /** Alerts worked out in this browser carry the moment the records were checked; portal alerts bring the time of their latest item. */
  const checkedLabel = useMemo(() => `Checked: ${momentLabel(new Date())}`, [dataset]);
  const everyAlert = useMemo(() => mergeAlerts(dataAlerts, portalAlerts, dataset.dmax, checkedLabel), [dataAlerts, portalAlerts, dataset.dmax, checkedLabel]);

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
              <b>{alert.title}</b><span>{alert.detail}</span>{alert.when ? <span className="alert-when">{alert.when}</span> : null}</button>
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
