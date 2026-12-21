import { useEffect, useRef, useState } from 'react';
import { fetchServerLog, type ServerLogName, type ServerLogResponse } from '../lib/api';

const LOG_CHOICES: { key: ServerLogName; label: string }[] = [
  { key: 'error', label: 'Error log' },
  { key: 'access', label: 'Access log' },
];

/** The page asks the server again this often, but only while the browser tab is visible. */
const REFRESH_SECONDS = 10;

/** The newest lines of the Apache error and access logs. Read only: nothing is saved. System Admin only. */
export function ServerLogs() {
  const [logName, setLogName] = useState<ServerLogName>('error');
  const [answer, setAnswer] = useState<ServerLogResponse | null>(null);
  const [notice, setNotice] = useState('');
  const [reloadCount, setReloadCount] = useState(0);
  const outputRef = useRef<HTMLPreElement>(null);

  useEffect(() => {
    let isCurrent = true;
    const loadLines = () => {
      if (document.visibilityState === 'hidden') return;
      fetchServerLog(logName)
        .then(result => { if (isCurrent) { setAnswer(result); setNotice(result.error); } })
        .catch(error => { if (isCurrent) setNotice(`Could not load the log: ${(error as Error).message}`); });
    };
    loadLines();
    const timer = window.setInterval(loadLines, REFRESH_SECONDS * 1000);
    return () => { isCurrent = false; window.clearInterval(timer); };
  }, [logName, reloadCount]);

  useEffect(() => {
    const output = outputRef.current;
    if (output) output.scrollTop = output.scrollHeight;
  }, [answer]);

  const chooseLog = (nextLog: ServerLogName) => { setAnswer(null); setNotice(''); setLogName(nextLog); };

  return (
    <section className="sec">
      <div className="hd"><div><h2>Apache logs</h2><p className="sub">Newest lines of the Apache logs on the server. Read only; refreshes every {REFRESH_SECONDS} seconds while open.</p></div>
        <button className="btn reload" onClick={() => setReloadCount(count => count + 1)}>Refresh now</button></div>
      <div role="group" aria-label="Which log" style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', margin: '12px 0' }}>{LOG_CHOICES.map(choice => <button key={choice.key} className="btn" aria-pressed={choice.key === logName} onClick={() => chooseLog(choice.key)}>{choice.label}</button>)}</div>
      {notice ? <div className="note"><span>{notice}</span></div> : null}
      <div className="card flush">
        <p className="sub" style={{ margin: 0, padding: '12px 16px', borderBottom: '1px solid var(--line)' }}>{answer ? `${answer.file}, last changed ${answer.updated}` : 'Loading…'}</p>
        <pre ref={outputRef} style={{ maxHeight: '70vh', overflow: 'auto', margin: 0, padding: '16px', fontSize: '12px', whiteSpace: 'pre-wrap' }}>{(answer?.lines ?? []).join('\n')}</pre>
        {answer && answer.lines.length === 0 && !notice ? <div className="empty">The log is empty.</div> : null}
      </div>
    </section>
  );
}
