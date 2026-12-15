import { useReports } from '../state/ReportsContext';
import { FLAG_LABEL } from '../lib/metrics';
import { pLabel } from '../lib/dataset';
import { dateLabel, num, peso } from '../lib/format';
import { viewUrl } from '../lib/url';
import type { RecordFilter } from '../lib/types';

/**
 * Context card shown at the top of a page opened from a click elsewhere: what is being shown, how many,
 * and the way back. It only appears when the address carries a filter or exact dates.
 */
const FILTER_LABEL: Record<keyof RecordFilter, (value: string) => string> = {
  leader: value => `Leader ${value || '(No name)'}`,
  campus: value => `${value} campus`,
  vehicle: value => `Vehicle ${value}`,
  service: value => `${value} service`,
  flag: value => FLAG_LABEL[value] ?? value,
};

export interface DrillContextProps {
  /** What the page lists, e.g. "records", "bookings waiting for approval". */
  noun: string;
  count: number;
  /** Released amount of the shown items, when the viewer may see amounts. */
  amount?: number;
  /** Extra filters the page applies itself, shown with the others. */
  extraParts?: string[];
  /** For pages that keep their own filter (e.g. the roster's day and service): what is shown, and how to clear it. Replaces the address filters. */
  parts?: string[];
  onClear?: () => void;
}

export function DrillContext({ noun, count, amount, extraParts = [], parts: ownParts, onClear }: DrillContextProps) {
  const { dataset, ui } = useReports();
  const filterParts = (Object.keys(ui.f) as (keyof RecordFilter)[])
    .filter(key => ui.f[key] != null && ui.f[key] !== '')
    .map(key => FILTER_LABEL[key](String(ui.f[key])));
  const dateParts = ui.d0 || ui.d1
    ? [ui.d0 && ui.d0 === ui.d1 ? dateLabel(ui.d0) : `${ui.d0 ? dateLabel(ui.d0) : 'start'} – ${ui.d1 ? dateLabel(ui.d1) : 'today'}`]
    : [];
  const parts = ownParts ?? [...filterParts, ...extraParts, ...dateParts];
  if (!parts.length) return null;
  const cameFromThisSite = document.referrer.startsWith(window.location.origin);
  const periodNote = ownParts || ui.d0 || ui.d1 ? '' : ` · ${ui.period === 'all' ? 'all dates' : pLabel(dataset, ui.period)}`;
  return (
    <section className="card drill-context" aria-label="What this page shows">
      <div className="drill-context-text">
        <span className="drill-context-label">Showing</span>
        <b>{parts.join(' · ')}</b>
        <span className="sub">{num(count)} {noun}{amount != null ? ` · ${peso(amount)} released` : ''}{periodNote}</span>
      </div>
      <div className="drill-context-actions">
        {cameFromThisSite ? <button className="btn ghost" onClick={() => window.history.back()}>← Back</button> : null}
        {onClear
          ? <button className="btn ghost" onClick={onClear}>Clear filter</button>
          : <a className="btn ghost" href={viewUrl(ui.view, { period: ui.period, campus: ui.campus, service: ui.service })}>Clear filter</a>}
      </div>
    </section>
  );
}
