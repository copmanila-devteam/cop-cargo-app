import { useEffect, useState } from 'react';
import { fetchApiHistory, type ApiCheckHistory } from '../lib/api';

const INTERVAL_KEY = 'cargo-api-check-seconds';
/** 0 is off. The first choice matches the Live Board. */
const INTERVAL_CHOICES = [[30, 'Every 30 seconds'], [60, 'Every minute'], [300, 'Every 5 minutes'], [0, 'Off']] as const;

const readInterval = () => {
  try {
    const saved = window.localStorage.getItem(INTERVAL_KEY);
    return saved !== null && INTERVAL_CHOICES.some(([seconds]) => seconds === Number(saved)) ? Number(saved) : 30;
  } catch { return 30; }
};

/** One coloured block for each recent check of each API, newest on the right. */
export function ApiHistory() {
  const [history, setHistory] = useState<ApiCheckHistory[]>([]);
  const [seconds, setSeconds] = useState(readInterval);
  const [errorText, setErrorText] = useState('');

  useEffect(() => {
    let isActive = true;
    const load = () => {
      if (document.hidden) return;
      fetchApiHistory(seconds || 300)
        .then(answer => { if (isActive) { setHistory(answer.history ?? []); setErrorText(''); } })
        .catch(error => { if (isActive) setErrorText((error as Error).message); });
    };
    load();
    const timer = seconds ? window.setInterval(load, seconds * 1000) : 0;
    return () => { isActive = false; window.clearInterval(timer); };
  }, [seconds]);

  const chooseInterval = (next: number) => {
    setSeconds(next);
    try { window.localStorage.setItem(INTERVAL_KEY, String(next)); } catch { /* light convenience only */ }
  };

  return (
    <div className="card api-history">
      <div className="hd"><div><h2>API check history</h2><p className="sub">The last {history[0]?.points.length ?? 0} checks of each API, newest on the right. Results are kept for 24 hours.</p></div>
        <label className="api-interval">Check
          <select value={seconds} onChange={event => chooseInterval(Number(event.target.value))}>
            {INTERVAL_CHOICES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select></label></div>
      {errorText ? <div className="note"><span>Could not load the history: {errorText}</span></div> : null}
      {history.map(api => {
        const latest = api.points[api.points.length - 1];
        return (
          <div className="api-row" key={api.check}>
            <b>{api.check.replace(/^API: /, '')}</b>
            <div className="api-blocks" role="img" aria-label={latest ? `Latest ${latest.status}, ${latest.response_ms} ms` : 'No checks yet'}>
              {api.points.map((point, index) => <i key={index} className={point.status} title={`${point.at} · ${point.response_ms} ms · ${point.detail}`} />)}
            </div>
            <span>{latest ? `${latest.response_ms} ms` : '–'}</span>
          </div>);
      })}
    </div>
  );
}
