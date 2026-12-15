import { Combobox } from './Combobox';
import { useReports } from '../state/ReportsContext';
import { inPeriod, isWeekly, pLabel, selectableWeeks } from '../lib/dataset';
import { MON, wkLabel } from '../lib/format';
import { VIEWER } from '../lib/api';
import { canFilterByCampus } from '../lib/roles';
import { calendarWeekLabel, isoWeek } from '../lib/email';

/** Campus / service / period selectors shown on report pages. */
export function Filters() {
  const { dataset, ui, setUi, settings, comparison: C } = useReports();
  const cnt = (key: 'campus' | 'serviceCode', value: string) => dataset.rows.filter(trip =>
    inPeriod(trip, ui.period) && (key === 'campus' || ui.campus === 'All' || trip.campus === ui.campus)
    && (key === 'serviceCode' || ui.service === 'All' || trip.serviceCode === ui.service) && trip[key] === value).length;
  const dirty = ui.campus !== 'All' || ui.service !== 'All' || ui.period !== settings.period;
  const months = Array.from({ length: dataset.M1 - dataset.M0 + 1 }, (_, index) => dataset.M1 - index);
  return (
    <div className="filters">
      {canFilterByCampus(VIEWER) ? <label>Campus<Combobox value={ui.campus} onChange={event => setUi(s => ({ campus: event.target.value, f: { ...s.f, campus: undefined }, page: 1 }))}>
        <option value="All">All campuses</option>
        {dataset.campuses.map(c => { const n = cnt('campus', c); return <option key={c} value={c} disabled={!n && ui.campus !== c}>{c} ({n})</option>; })}
      </Combobox></label> : null}
      <label>Service<Combobox value={ui.service} onChange={event => setUi({ service: event.target.value, page: 1 })}>
        <option value="All">All services</option>
        {dataset.services.map(c => { const n = cnt('serviceCode', c); return <option key={c} value={c} disabled={!n && ui.service !== c}>{c} ({n})</option>; })}
      </Combobox></label>
      <label>Reporting period<Combobox value={ui.period} onChange={event => setUi({ period: event.target.value, page: 1 })}>
        <option value="all">All dates · {pLabel(dataset, 'all')}</option>
        <optgroup label="Months">{months.map(m => <option key={m} value={'m' + m}>{MON[m]} {dataset.year}</option>)}</optgroup>
        <optgroup label="Weeks">{selectableWeeks(dataset).map(w => <option key={w} value={'w' + w}>CW {isoWeek(w)} · {wkLabel(w)}</option>)}</optgroup>
      </Combobox></label>
      <span className="pill cw" title="ISO calendar week(s) in this reporting period">{calendarWeekLabel(dataset, ui.period)}</span>
      <span className="vs">⇆ WoW {C.wl}{isWeekly(ui.period) ? null : <><br />⇆ MoM {C.ml}</>}</span>
      {dirty ? <button className="go plain" style={{ paddingBottom: 10 }}
        onClick={() => setUi({ campus: 'All', service: 'All', period: settings.period, f: {}, page: 1 })}>Clear filters</button> : null}
    </div>
  );
}
