import { Combobox } from '../components/Combobox';
import { PermissionsPanel } from '../components/PermissionsPanel';
import { useReports } from '../state/ReportsContext';
import { MaintenancePanel } from '../components/MaintenancePanel';
import { ServerSettingsPanel } from '../components/ServerSettingsPanel';
import { MON, dateLabel, num, wkLabel } from '../lib/format';
import { currentWeekMonday, selectableWeeks } from '../lib/dataset';
import type { UnpaidRule } from '../lib/types';

/** User permissions: the role matrix and per-person changes, then the reporting and system settings that used to share this page. */
export function Settings() {
  const { dataset, settings, setSettings, setUi, source, reload, replaceData } = useReports();
  return (
    <>
      {/* The settings below wait for the permissions, so they never appear alone as if they were the page. */}
      <PermissionsPanel>
      <div className="hd" style={{ marginTop: 8 }}><div><h2>Reporting &amp; system settings</h2><p className="sub">Reporting rules apply to every page; maintenance mode is for the System Admin.</p></div></div>
      <MaintenancePanel />
      <ServerSettingsPanel />
      <div className="grid g2">
        <div className="card">
          <div className="hd"><div><h2>Reporting settings</h2><p className="sub">These change the figures across every page.</p></div></div>
          <div className="filters" style={{ flexDirection: 'column', alignItems: 'stretch' }}>
            <label>Unpaid subsidy rule<Combobox value={settings.unpaid} onChange={event => setSettings({ unpaid: event.target.value as UnpaidRule, saved: 'Unpaid rule updated' })}>
              <option value="short">Subsidy Amount not covered by Amount Released</option>
              <option value="zero">Subsidy Amount on records with nothing released</option></Combobox></label>
            <label>Default reporting period<Combobox value={settings.period} onChange={event => { setSettings({ period: event.target.value, saved: 'Default period updated' }); setUi({ period: event.target.value }); }}>
              <option value="all">All dates</option>
              <option value={'m' + dataset.M1}>Latest month · {MON[dataset.M1]} {dataset.year}</option>
              {selectableWeeks(dataset).includes(currentWeekMonday()) ? <option value={'w' + currentWeekMonday()}>Current week · {wkLabel(currentWeekMonday())}</option> : null}
              {dataset.weeks[0] && dataset.weeks[0] !== currentWeekMonday() ? <option value={'w' + dataset.weeks[0]}>Latest week with records · {wkLabel(dataset.weeks[0])}</option> : null}
            </Combobox></label>
          </div>
        </div>
        <div className="card">
          <div className="hd"><div><h2>Data source</h2><p className="sub">Where the figures come from.</p></div></div>
          <dl className="defs" style={{ margin: 0 }}>
            <dt>Current source</dt><dd>{source === 'api' ? 'CarGo database (live)' : 'Uploaded cashier export'}, {num(dataset.rows.length)} entries, {dateLabel(dataset.dmin)} to {dateLabel(dataset.dmax)}.</dd>
            <dt>Refresh</dt><dd>{source === 'api' ? 'Loaded live on every page load.' : 'Manual. Upload a newer export to update the figures.'}</dd>
          </dl>
          <div style={{ display: 'flex', gap: 10, marginTop: 14 }}>
            <button className="btn ghost" onClick={reload}>Reload from API</button>
            <button className="btn ghost" onClick={replaceData}>Upload an export instead</button>
          </div>
        </div>
      </div>
      </PermissionsPanel>
    </>
  );
}
