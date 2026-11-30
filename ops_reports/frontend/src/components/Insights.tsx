import { useEffect, useState } from 'react';
import { useReports } from '../state/ReportsContext';
import { fetchInsights, VIEWER } from '../lib/api';
import type { InsightsResponse } from '../lib/types';
import { Bar } from './Skeleton';

const PILL = { high: 'Needs attention', medium: 'Worth checking', info: 'For planning' } as const;
const KIND = { anomaly: 'Unusual week', forecast: 'Forecast', rightsize: 'Right-size', risk: 'Unpaid risk' } as const;

/**
 * Recommendations from the server-side models (anomaly detection, trend forecast, unpaid risk).
 * They learn from the last 26 weeks of the viewer's own records, so they ignore the period filter.
 * Hidden for uploaded exports, which have no server to ask.
 */
export function Insights() {
  const { go } = useReports();
  const [data, setData] = useState<InsightsResponse | null>(null);
  const [err, setErr] = useState('');

  useEffect(() => {
    if (!VIEWER) return;
    const c = new AbortController();
    fetchInsights(c.signal).then(setData).catch(e => { if (!c.signal.aborted) setErr(String(e.message ?? e)); });
    return () => c.abort();
  }, []);

  if (!VIEWER) return null;
  return (
    <>
      <div><h2>Model-based recommendations <span className="pill" style={{ marginLeft: 6 }}>Last 26 weeks</span></h2>
        <p className="sub">Found by statistical models on this server from past bookings. Patterns to check, not facts: the figures above stay the source of truth.</p></div>
      {err ? <div className="note"><span>{err}</span></div>
        : !data ? <div className="grid g3" aria-busy="true">{[0, 1, 2].map(i => <div key={i} className="card" style={{ display: 'grid', gap: 10 }}><Bar w="40%" h={18} /><Bar w="85%" h={16} /><Bar /><Bar w="70%" /></div>)}</div>
        : !data.available ? <div className="note"><span>{data.reason}</span></div>
        : <>
          {data.insights.length ? <div className="grid g3">
            {data.insights.map(i => (
              <button key={i.id} className="card act" onClick={() => go(i.action.view, i.action.filter)}>
                <span className={`pill${i.severity === 'high' ? ' w' : ''}`}>{KIND[i.kind]} · {PILL[i.severity]}</span>
                <h3>{i.title}</h3><p>{i.detail}</p><span className="go">{i.action.label}</span>
              </button>))}
          </div> : null}
          {data.notes.length ? <div className="note"><span>{data.notes.join(' ')}</span></div> : null}
        </>}
    </>
  );
}
