import { ExportButton } from './components/ExportButton';
import { Filters } from './components/Filters';
import { RecordDrawer } from './components/RecordDrawer';
import { PageErrorBoundary } from './components/PageErrorBoundary';
import { RowDetails } from './components/RowDetails';
import { useAlertPopups } from './lib/alertPopups';
import { Sidebar } from './components/Sidebar';
import { AppFooter } from './components/AppFooter';
import { ReauthHost } from './components/ReauthHost';
import { UserGuideButton } from './components/UserGuideButton';
import { useLiveUpdates } from './lib/useLiveUpdates';
import { VIEWER } from './lib/api';
import { viewUrl } from './lib/url';
import { canSeeAmounts, opensOnRecords, portalLinkFor, recordsLabel } from './lib/roles';
import { dShort, dateLabel } from './lib/format';
import { pLabel } from './lib/dataset';
import { base } from './lib/metrics';
import { downloadXlsx } from './lib/xlsxio';
import { useTableRows } from './pages/Records';
import { ROUTES, allowedView, groupHeadingOf, navItems } from './routes';
import { useReports } from './state/ReportsContext';
import { TitleEcho } from './components/TitleEcho';

export function App() {
  const { dataset, ui, go, scope, settings, source } = useReports();
  /** Admin-only pages are decided by the API (viewer.can_settings) and enforced again on the server. */
  const isAdmin = !!VIEWER?.can_settings;
  const value = allowedView(ui.view, isAdmin);
  const page = ROUTES[value];
  const Page = page.component;
  const tableRows = useTableRows();
  const liveUpdates = useLiveUpdates(value === 'liveboard');
  const { popup: alertPopup, dismissPopup } = useAlertPopups(!!VIEWER);
  /** Pastor and Cashier can still choose the original Django page from their records. */
  const oldView = opensOnRecords(VIEWER) ? portalLinkFor(VIEWER) : null;

  const exportXlsx = () => {
    const rows = value === 'records' ? tableRows : base(dataset, ui.period, scope)!;
    const name = `CarGo ${value === 'records' ? 'cashier records' : 'operations'} ${pLabel(dataset, ui.period).replace(/–/g, '-')}.xlsx`;
    downloadXlsx(rows, dataset, ui.period, scope, settings.unpaid, name);
  };

  const crumb = (
    <div className="crumb">{groupHeadingOf(value)} / {page.underReports
      ? <><a href={viewUrl('overview', { period: ui.period, campus: ui.campus, service: ui.service })}>Reports</a> / </> : null}{value === 'records' ? recordsLabel(VIEWER) : page.label}</div>
  );
  const reporting = ui.period[0] === 'w' ? 'Weekly' : ui.period[0] === 'm' ? 'Monthly' : 'Year-to-date';

  return (
    <div className="app">
      <Sidebar active={value} isAdmin={isAdmin} newTripCount={liveUpdates.newTrips} />
      <main><TitleEcho>
        {value === 'records' ? <>
          <div className="top"><div>{crumb}<p className="sub">Source records · {pLabel(dataset, ui.period)}</p></div><UserGuideButton /></div>
          <div className="top">
            <div><h1>{value === 'records' ? recordsLabel(VIEWER) : page.title}</h1><p className="sub">Review arrivals, release amounts and keep each record's documentation in reach.</p></div>
            <div className="top-actions"><button className="btn ghost" onClick={() => go('overview')}>← Operations overview</button>{oldView ? <a className="btn ghost" href={oldView.url}>{oldView.label}</a> : null}{canSeeAmounts(VIEWER) ? <ExportButton className="btn" label="Export records" onExportView={exportXlsx} /> : null}</div>
          </div>
        </> : <>
          <div className="top">{crumb}<span className="top-tools"><span className="tag">{source === 'api' ? 'Live' : 'Cashier export'} · {dShort(dataset.dmin)}–{dateLabel(dataset.dmax)}</span><UserGuideButton /></span></div>
          <div className="top">
            <div><h1>{page.title}</h1>
              <p className="sub">{pLabel(dataset, ui.period)} snapshot · {source === 'api' ? 'Loaded' : 'Exported'} {dateLabel(dataset.exported)} · {reporting} reporting</p></div>
            {page.reportTools && canSeeAmounts(VIEWER) ? <ExportButton className="btn big" label="Export" onExportView={exportXlsx} /> : null}
          </div>
          {page.reportTools ? <Filters /> : null}
        </>}
        {/* The key gives every page its own boundary, so leaving a failed page clears the message. */}
        <RowDetails><PageErrorBoundary key={value}><Page /></PageErrorBoundary></RowDetails>
        <AppFooter />
      </TitleEcho></main>
      {alertPopup || liveUpdates.toastText ? (
        <div className="toasts">
          {alertPopup ? <div className="toast" role="status"><span>{alertPopup.text}</span>
            <button className="btn ghost" onClick={() => { dismissPopup(); go(alertPopup.view); }}>View</button>
            <button className="btn ghost" aria-label="Dismiss" onClick={dismissPopup}>×</button></div> : null}
          {liveUpdates.toastText ? <div className="toast" role="status"><span>{liveUpdates.toastText}</span>
            <button className="btn ghost" onClick={() => { liveUpdates.dismissToast(); go(navItems('foryou', isAdmin).includes('liveboard') ? 'liveboard' : opensOnRecords(VIEWER) ? 'records' : 'overview'); }}>View</button>
            <button className="btn ghost" aria-label="Dismiss" onClick={liveUpdates.dismissToast}>×</button></div> : null}
        </div>) : null}
      <ReauthHost />
      <RecordDrawer />
    </div>
  );
}
