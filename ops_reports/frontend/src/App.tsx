import { DataNotice } from './components/DataNotice';
import { Filters } from './components/Filters';
import { RecordDrawer } from './components/RecordDrawer';
import { Sidebar } from './components/Sidebar';
import { VIEWER } from './lib/api';
import { viewUrl } from './lib/url';
import { canSeeAmounts, opensOnRecords, portalLinkFor, recordsLabel } from './lib/roles';
import { dShort, dateLabel } from './lib/format';
import { pLabel } from './lib/dataset';
import { base } from './lib/metrics';
import { downloadXlsx } from './lib/xlsxio';
import { useTableRows } from './pages/Records';
import { ROUTES, allowedView, groupHeadingOf } from './routes';
import { useReports } from './state/ReportsContext';

export function App() {
  const { ds, ui, go, scope, settings, source } = useReports();
  /** Admin-only pages are decided by the API (viewer.can_settings) and enforced again on the server. */
  const isAdmin = !!VIEWER?.can_settings;
  const v = allowedView(ui.view, isAdmin);
  const page = ROUTES[v];
  const Page = page.component;
  const tableRows = useTableRows();
  /** Pastor and Cashier can still choose the original Django page from their records. */
  const oldView = opensOnRecords(VIEWER) ? portalLinkFor(VIEWER) : null;

  const exportXlsx = () => {
    const rows = v === 'records' ? tableRows : base(ds, ui.period, scope)!;
    const name = `CarGo ${v === 'records' ? 'cashier records' : 'operations'} ${pLabel(ds, ui.period).replace(/–/g, '-')}.xlsx`;
    downloadXlsx(rows, ds, ui.period, scope, settings.unpaid, name);
  };

  const crumb = (
    <div className="crumb">{groupHeadingOf(v)} / {page.underReports
      ? <><a href={viewUrl('overview', { period: ui.period, campus: ui.campus, service: ui.service })}>Reports</a> / </> : null}{v === 'records' ? recordsLabel(VIEWER) : page.label}</div>
  );
  const reporting = ui.period[0] === 'w' ? 'Weekly' : ui.period[0] === 'm' ? 'Monthly' : 'Year-to-date';

  return (
    <div className="app">
      <Sidebar active={v} isAdmin={isAdmin} />
      <main>
        <DataNotice />
        {v === 'records' ? <>
          <div className="top"><div>{crumb}<p className="sub">Source records · {pLabel(ds, ui.period)}</p></div></div>
          <div className="top">
            <div><h1 style={{ fontSize: 30 }}>{v === 'records' ? recordsLabel(VIEWER).replace('records', 'dashboard') : page.title}</h1><p className="sub" style={{ fontSize: 13 }}>Review arrivals, release amounts and keep each record's documentation in reach.</p></div>
            <div style={{ display: 'flex', gap: 10 }}><button className="btn ghost" onClick={() => go('overview')}>← Operations overview</button>{oldView ? <a className="btn ghost" href={oldView.url}>{oldView.label}</a> : null}{canSeeAmounts(VIEWER) ? <button className="btn" onClick={exportXlsx}>Export records</button> : null}</div>
          </div>
        </> : <>
          <div className="top">{crumb}<span className="tag">{source === 'api' ? 'Live' : 'Cashier export'} · {dShort(ds.dmin)}–{dateLabel(ds.dmax)}</span></div>
          <div className="top">
            <div><h1 style={{ fontSize: 30 }}>{page.title}</h1>
              <p className="sub">{pLabel(ds, ui.period)} snapshot · {source === 'api' ? 'Loaded' : 'Exported'} {dateLabel(ds.exported)} · {reporting} reporting</p></div>
            {page.reportTools && canSeeAmounts(VIEWER) ? <button className="btn big" onClick={exportXlsx}>Export</button> : null}
          </div>
          {page.reportTools ? <Filters /> : null}
        </>}
        <Page />
      </main>
      <RecordDrawer />
    </div>
  );
}
