import { useState } from 'react';
import { useReports } from '../state/ReportsContext';
import { dateLabel } from '../lib/format';

/** Most recent Sunday whose services are over (Asia/Manila; today counts after 6 PM). */
function lastServiceSunday(): string {
  const now = new Date(Date.now() + 8 * 3600e3); // Manila clock in UTC fields
  const todayUtc = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
  const back = todayUtc.getUTCDay() === 0 ? (now.getUTCHours() >= 18 ? 0 : 7) : todayUtc.getUTCDay();
  todayUtc.setUTCDate(todayUtc.getUTCDate() - back);
  return todayUtc.toISOString().slice(0, 10);
}

/**
 * Data recency notice above every page. Green when the newest record covers the last Sunday,
 * amber when it doesn't (e.g. a local database copy, or an uploaded export that is old).
 * "I understand" hides it in this browser until the newest record or the status changes.
 */
export function DataNotice() {
  const { dataset, source } = useReports();
  const sunday = lastServiceSunday();
  const isUpToDate = dataset.dmax >= sunday;
  const key = `cargo-notice-ok:${dataset.dmax}:${isUpToDate ? 'ok' : 'stale'}`;
  const [hidden, setHidden] = useState(() => { try { return localStorage.getItem(key) === '1'; } catch { return false; } });
  if (hidden) return null;
  const dismiss = () => { setHidden(true); try { localStorage.setItem(key, '1'); } catch { /* storage blocked */ } };
  if (isUpToDate) {
    return (
      <div className="fresh calm" role="note">
        <span className="pill">Up to date</span>
        <span>{source === 'api' ? 'Live data' : 'Uploaded export'} · loaded {dateLabel(dataset.exported)} · newest arrival {dateLabel(dataset.dmax)} · recent weeks can still change</span>
        <button type="button" className="go plain fresh-ok" onClick={dismiss}>Dismiss</button>
      </div>
    );
  }
  return (
    <div className="fresh" role="note">
      <span className={isUpToDate ? 'pill' : 'pill w'}>{isUpToDate ? 'Up to date' : 'May be out of date'}</span>
      <span>
        <b>Data source:</b> {source === 'api'
          ? 'live cashier records from the CarGo portal database, read each time this page loads.'
          : 'an uploaded cashier export, not live data.'}
        {isUpToDate ? '' : ` Sunday ${dateLabel(sunday)} is not in this data yet${source === 'api' ? ': this database may be a copy that has not been updated' : ': upload a newer export'}.`}
        <br /><b>Loaded {dateLabel(dataset.exported)}</b> · newest arrival {dateLabel(dataset.dmax)}. Figures can still change when cashiers add or correct records, so recent weeks are provisional.
      </span>
      <button type="button" className="btn ghost fresh-ok" onClick={dismiss}>I understand</button>
    </div>
  );
}
