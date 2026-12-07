import { useReports } from '../state/ReportsContext';
import { inPeriod, isWeekly, pLabel } from '../lib/dataset';
import { MON, wkLabel } from '../lib/format';
import { VIEWER } from '../lib/api';
import { canFilterByCampus } from '../lib/roles';
import { calendarWeekLabel, isoWeek } from '../lib/email';

/** Campus / service / period selectors shown on report pages. */
export function Filters() {
  const { ds, ui, setUi, settings, C } = useReports();
  const cnt = (k: 'campus' | 'serviceCode', v: string) => ds.rows.filter(t =>
    inPeriod(t, ui.period) && (k === 'campus' || ui.campus === 'All' || t.campus === ui.campus)
    && (k === 'serviceCode' || ui.service === 'All' || t.serviceCode === ui.service) && t[k] === v).length;
  const dirty = ui.campus !== 'All' || ui.service !== 'All' || ui.period !== settings.period;
  const months = Array.from({ length: ds.M1 - ds.M0 + 1 }, (_, i) => ds.M1 - i);
  return (
    <div className="filters">
      {canFilterByCampus(VIEWER) ? <label>Campus<select value={ui.campus} onChange={e => setUi(s => ({ campus: e.target.value, f: { ...s.f, campus: undefined }, page: 1 }))}>
        <option value="All">All campuses</option>
        {ds.campuses.map(c => { const n = cnt('campus', c); return <option key={c} value={c} disabled={!n && ui.campus !== c}>{c} ({n})</option>; })}
      </select></label> : null}
      <label>Service<select value={ui.service} onChange={e => setUi({ service: e.target.value, page: 1 })}>
        <option value="All">All services</option>
        {ds.services.map(c => { const n = cnt('serviceCode', c); return <option key={c} value={c} disabled={!n && ui.service !== c}>{c} ({n})</option>; })}
      </select></label>
      <label>Reporting period<select value={ui.period} onChange={e => setUi({ period: e.target.value, page: 1 })}>
        <option value="all">All dates · {pLabel(ds, 'all')}</option>
        <optgroup label="Months">{months.map(m => <option key={m} value={'m' + m}>{MON[m]} {ds.year}</option>)}</optgroup>
        <optgroup label="Weeks">{ds.weeks.map(w => <option key={w} value={'w' + w}>CW {isoWeek(w)} · {wkLabel(w)}</option>)}</optgroup>
      </select></label>
      <span className="pill cw" title="ISO calendar week(s) in this reporting period">{calendarWeekLabel(ds, ui.period)}</span>
      <span className="vs">⇆ WoW {C.wl}{isWeekly(ui.period) ? null : <><br />⇆ MoM {C.ml}</>}</span>
      {dirty ? <button className="go plain" style={{ paddingBottom: 10 }}
        onClick={() => setUi({ campus: 'All', service: 'All', period: settings.period, f: {}, page: 1 })}>Clear filters</button> : null}
    </div>
  );
}
