import { useReports } from '../state/ReportsContext';
import { useInsights } from '../lib/useInsights';
import { Bar } from './Skeleton';

const PILL = { high: 'Needs attention', medium: 'Worth checking', info: 'For planning' } as const;
const KIND = { anomaly: 'Unusual week', forecast: 'Forecast', rightsize: 'Right-size', risk: 'Unpaid risk',
  noshow: 'Attendance', allocation: 'Subsidy plan', membership: 'Membership', quality: 'Data quality' } as const;

/**
 * Recommendations from the server-side models (anomaly detection, trend forecast, unpaid risk).
 * They learn from the last 26 weeks of the viewer's own records, so they ignore the period filter.
 * Hidden for uploaded exports, which have no server to ask.
 */
export function Insights() {
  const { go } = useReports();
  const { data, err, live } = useInsights();
  if (!live) return null;
  return (
    <>
      <div><h2>Model-based recommendations <span className="pill" style={{ marginLeft: 6 }}>Last 26 weeks</span></h2>
        <p className="sub">Found by statistical models on this server from past bookings. Patterns to check, not facts: the figures above stay the source of truth.</p></div>
      {err ? <div className="note"><span>{err}</span></div>
        : !data ? <div className="grid g3" aria-busy="true">{[0, 1, 2].map(index => <div key={index} className="card" style={{ display: 'grid', gap: 10 }}><Bar width="40%" height={18} /><Bar width="85%" height={16} /><Bar /><Bar width="70%" /></div>)}</div>
        : !data.available ? <div className="note"><span>{data.reason}</span></div>
        : <>
          {data.insights.length ? <div className="grid g3">
            {data.insights.map(insight => (
              <button key={insight.id} className="card act" onClick={() => go(insight.action.view, insight.action.filter, insight.action.range)}>
                <span className={`pill${insight.severity === 'high' ? ' w' : ''}`}>{KIND[insight.kind]} · {PILL[insight.severity]}</span>
                <h3>{insight.title}</h3><p>{insight.detail}</p><span className="go">{insight.action.label}</span>
              </button>))}
          </div> : null}
          {data.notes.length ? <div className="note"><span>{data.notes.join(' ')}</span></div> : null}
        </>}
    </>
  );
}
