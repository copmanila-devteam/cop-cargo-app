import { useEffect, useState } from 'react';
import { isPhoneScreen, readSavedSidebarChoice, saveSidebarChoice, startsExpanded } from '../lib/sidebarState';
import { VIEWER } from '../lib/api';
import type { View } from '../lib/types';
import { ROUTES, navItems } from '../routes';
import { accountSubtitleFor, portalLinkFor, productNameFor, roleFromViewer } from '../lib/roles';
import { viewUrl, IT_REQUEST_FORM_URL } from '../lib/url';
import { mergeAlerts, unreadKeysOf } from '../lib/alertRead';
import { buildAlerts } from '../lib/alerts';
import { useAlertFeed } from '../lib/useAlertFeed';
import { clearCachedRecords } from '../lib/recordsCache';
import { useReports } from '../state/ReportsContext';

/** One small outline icon per page, drawn as SVG path data on a 24-pixel grid. */
const NAV_ICON_PATHS: Record<View, string> = {
  overview: 'M3 12l9-8 9 8M5 10v10h5v-6h4v6h5V10',
  approvals: 'M12 8v4l3 2M12 21a9 9 0 100-18 9 9 0 000 18z',
  alerts: 'M18 8a6 6 0 10-12 0c0 7-3 9-3 9h18s-3-2-3-9M13.7 21a2 2 0 01-3.4 0',
  reconcile: 'M4 7h13l-3-3M20 17H7l3 3',
  roster: 'M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4 4v2M9 11a4 4 0 100-8 4 4 0 000 8zM22 21v-2a4 4 0 00-3-3.9M16 3.1a4 4 0 010 7.8',
  liveboard: 'M3 12h4l3-8 4 16 3-8h4',
  issues: 'M12 9v4M12 17h.01M10.3 3.9L1.8 18a2 2 0 001.7 3h17a2 2 0 001.7-3L13.7 3.9a2 2 0 00-3.4 0z',
  campuses: 'M3 21h18M5 21V8l7-5 7 5v13M9 21v-6h6v6',
  payouts: 'M3 7h18v12H3zM3 11h18M16 15h2',
  leaders: 'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z',
  vehicles: 'M3 16V7a2 2 0 012-2h14a2 2 0 012 2v9M3 16h18M3 16v2h3v-2M18 16v2h3v-2M7 11h10',
  records: 'M7 3h8l4 4v14H7zM15 3v4h4M10 12h6M10 16h6',
  fares: 'M12 1v22M17 5H9.5a3.5 3.5 0 000 7h5a3.5 3.5 0 010 7H6',
  audit: 'M9 12h6M9 16h6M8 3h8l3 3v15H5V3zM16 3v3h3',
  health: 'M22 12h-4l-3 9L9 3l-3 9H2',
  serverlogs: 'M4 5h16v14H4zM8 9h8M8 13h8M8 17h5',
  signins: 'M15 3h4a2 2 0 012 2v14a2 2 0 01-2 2h-4M10 17l5-5-5-5M15 12H3',
  backups: 'M4 7c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 7v10c0 1.7 3.6 3 8 3s8-1.3 8-3V7',
  settings: 'M12 15a3 3 0 100-6 3 3 0 000 6zM19.4 15a1.7 1.7 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.8-.3 1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.8.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1a1.7 1.7 0 00.3-1.8 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.8l-.1-.1a2 2 0 112.8-2.8l.1.1a1.7 1.7 0 001.8.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.8-.3l.1-.1a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.8V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z',
  email: 'M4 4h16a1 1 0 011 1v14a1 1 0 01-1 1H4a1 1 0 01-1-1V5a1 1 0 011-1zM22 6l-10 7L2 6',
  definitions: 'M4 19.5A2.5 2.5 0 016.5 17H20V3H6.5A2.5 2.5 0 004 5.5zM4 19.5V21h16',
  releases: 'M12 2l3 7h7l-5.5 4.5L18.5 21 12 16.8 5.5 21l2-7.5L2 9h7z',
  manage: 'M4 6h16M4 12h16M4 18h10M18 16v4M16 18h4',
  reportissue: 'M4 21V4M4 4h13l-2 4 2 4H4',
};

/** One short word shown under each icon when the menu is narrow, so no icon has to be guessed. */
const NAV_SHORT_WORDS: Record<View, string> = {
  overview: 'Home', approvals: 'Approve', alerts: 'Alerts', reconcile: 'Check', roster: 'Roster', liveboard: 'Live',
  issues: 'Issues', campuses: 'Campus', payouts: 'Payouts', leaders: 'Leaders', vehicles: 'Vehicles', records: 'Records',
  fares: 'Fares', audit: 'Audit', health: 'Health', serverlogs: 'Logs', signins: 'Sign-ins', backups: 'Backups',
  settings: 'Settings', email: 'Email', definitions: 'Terms', releases: 'News', manage: 'Manage', reportissue: 'Help',
};

/** Initials for the avatar: the first letters of the first two words of the name. */
const initialsOf = (fullName: string) => fullName.split(/\s+/).filter(Boolean).slice(0, 2).map(word => word[0].toUpperCase()).join('');

export function Sidebar({ active, isAdmin, newTripCount = 0 }: { active: View; isAdmin: boolean; newTripCount?: number }) {
  const { source, dataset, ui } = useReports();
  const [isExpanded, setIsExpanded] = useState(() => startsExpanded(isPhoneScreen(), readSavedSidebarChoice()));
  /** The small account window that opens from the round initials when the menu shows icons only. */
  const [isAccountOpen, setIsAccountOpen] = useState(false);
  const showsAccountWindow = isAccountOpen && !isExpanded;
  useEffect(() => {
    if (!showsAccountWindow) return;
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === 'Escape') setIsAccountOpen(false); };
    const closeOnOutsideClick = (event: MouseEvent) => { if (!(event.target as Element).closest('.side .me')) setIsAccountOpen(false); };
    document.addEventListener('keydown', closeOnEscape);
    document.addEventListener('mousedown', closeOnOutsideClick);
    return () => { document.removeEventListener('keydown', closeOnEscape); document.removeEventListener('mousedown', closeOnOutsideClick); };
  }, [showsAccountWindow]);
  /** On a phone the expanded menu lies over the page: Escape puts it back to the icon rail, as people expect from a drawer. */
  useEffect(() => {
    if (!isExpanded || !isPhoneScreen()) return;
    const collapseOnEscape = (event: KeyboardEvent) => { if (event.key === 'Escape') setIsExpanded(false); };
    window.addEventListener('keydown', collapseOnEscape);
    return () => window.removeEventListener('keydown', collapseOnEscape);
  }, [isExpanded]);
  const toggleMenu = () => setIsExpanded(wasExpanded => {
    // A phone always opens on the icon rail, so only a wider screen remembers the choice
    if (!isPhoneScreen()) saveSidebarChoice(!wasExpanded);
    return !wasExpanded;
  });
  /** Same list and read marks as the Alerts page, so the number here is what that page shows as unread. */
  const { portalAlerts, readKeys } = useAlertFeed();
  const everyAlert = mergeAlerts(buildAlerts(dataset, roleFromViewer(VIEWER)), portalAlerts, dataset.dmax);
  const unreadAlertCount = unreadKeysOf(everyAlert.map(alert => alert.key), readKeys).length;
  const portalPages = navItems('portal', isAdmin);
  /** A person who is both Pastor and Cashier gets a link to each original view instead of the single Classic view link. */
  /* They are named "Original Pastor view" and "Original Cashier view": the records page of this app is already called "Pastor view" or "Cashier view". */
  const twoRoleViews = (VIEWER?.role_views?.length ?? 0) > 1 ? VIEWER?.role_views ?? [] : [];
  const classicView = portalPages.length && !twoRoleViews.length ? portalLinkFor(VIEWER) : null;
  const labelOf = (value: View) => (value === 'records' && portalPages.includes(value) ? `${roleFromViewer(VIEWER) === 'pastor' ? 'Pastor' : 'Cashier'} view` : ROUTES[value].label);
  /** The label is also the tooltip and the accessible name, so the icon rail stays usable. */
  const link = (value: View) => (
    <a key={value} href={value === 'reportissue' ? IT_REQUEST_FORM_URL : viewUrl(value, { period: ui.period, campus: ui.campus, service: ui.service })} {...(value === 'reportissue' ? { target: '_blank', rel: 'noopener noreferrer' } : {})} className={active === value ? 'on' : ''} title={labelOf(value)} aria-label={labelOf(value)}><svg viewBox="0 0 24 24" aria-hidden="true"><path d={NAV_ICON_PATHS[value]} /></svg><span className="nav-label">{labelOf(value)}</span><span className="nav-short" aria-hidden="true">{NAV_SHORT_WORDS[value]}</span>{value === 'alerts' && unreadAlertCount ? <span className="badge" aria-label={`${unreadAlertCount} unread alerts`}>{unreadAlertCount}</span> : null}{value === 'liveboard' && newTripCount ? <span className="badge" aria-label="New updates on the live board">New</span> : null}</a>
  );
  return (
    <nav className={`side${isExpanded ? '' : ' collapsed'}${showsAccountWindow ? ' account-open' : ''}`} aria-label="Workspace">
      <div className="logo">
        <div className="side-top"><img src="/static/img/cargo_logo.png" alt="CarGo" className="logo-image" />
          <button type="button" className="menu-toggle" aria-label={isExpanded ? 'Collapse menu to icons' : 'Expand menu with labels'} aria-expanded={isExpanded} aria-controls="workspace-menu" onClick={toggleMenu}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d={isExpanded ? 'M15 6l-6 6 6 6' : 'M9 6l6 6-6 6'} /></svg>
          </button></div>
        <span>{productNameFor(VIEWER)}</span>
      </div>
      <div className="side-menu" id="workspace-menu">
      <div className="nav">
        {portalPages.length ? <>
          <h6>Portal</h6>
          {portalPages.map(link)}
          {twoRoleViews.map(roleView => (
            <a key={roleView.key} href={roleView.url} title={`Original ${roleView.label}`} aria-label={`Original ${roleView.label}`}><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 01-1 1H5a1 1 0 01-1-1V7a1 1 0 011-1h5" /></svg><span className="nav-label">Original {roleView.label}</span><span className="nav-short" aria-hidden="true">Old {roleView.label.replace(/ view$/i, '')}</span></a>))}
          {classicView ? <a href={classicView.url} title="Classic view" aria-label="Classic view"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 01-1 1H5a1 1 0 01-1-1V7a1 1 0 011-1h5" /></svg><span className="nav-label">Classic view</span><span className="nav-short" aria-hidden="true">Classic</span></a> : null}
          <hr />
        </> : null}
        <h6>Workspace</h6>
        {navItems('workspace', isAdmin).map(link)}
        {navItems('foryou', isAdmin).length ? <><hr /><h6>Just for you</h6>{navItems('foryou', isAdmin).map(link)}</> : null}
        <hr />
        {navItems('bottom', isAdmin).map(link)}
      </div>
      <div className="demo"><b>{source === 'api' ? 'LIVE' : 'EXPORT'}</b><br />{source === 'api' ? 'Live from the CarGo portal.' : 'Built from an uploaded cashier export.'}</div>
      {VIEWER ? (
        <form method="post" action={VIEWER.logout_url || '/logout'} className="me" onSubmit={clearCachedRecords}>
          <input type="hidden" name="csrfmiddlewaretoken" value={VIEWER.csrf || ''} />
          <div className="who"><button type="button" className="avatar" aria-label="Your account" aria-expanded={showsAccountWindow} title={isExpanded ? undefined : 'Your account and Log out'}
            onClick={() => setIsAccountOpen(wasOpen => !wasOpen)}>{initialsOf(VIEWER.name || VIEWER.email)}</button><div><b title={VIEWER.email}>{VIEWER.name || VIEWER.email}</b><span>{accountSubtitleFor(VIEWER)}</span></div></div>
          <button type="submit" className="btn ghost">Log out</button>
          {showsAccountWindow ? (
            <div className="account-window" role="dialog" aria-label="Your account">
              <b>{VIEWER.name || VIEWER.email}</b><span>{accountSubtitleFor(VIEWER)}</span><span>{VIEWER.email}</span>
              <button type="submit" className="account-logout">Log out</button>
            </div>) : null}
        </form>
      ) : null}
      </div>
    </nav>
  );
}
