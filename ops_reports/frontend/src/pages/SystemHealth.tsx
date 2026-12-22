import { useEffect, useState } from 'react';
import { ApiHistory } from '../components/ApiHistory';
import { fetchSystemHealth, needsSetup, runEndpointChecks, type HealthCheck, type HealthStatus } from '../lib/api';

const STATUS_LABEL: Record<HealthStatus, string> = { ok: 'OK', warn: 'Needs attention', fail: 'Problem' };

/** Database, updates, backups, sign-ins, disk space and the endpoint checks (1.24.54) at a glance. System Admin only. */
export function SystemHealth() {
  const [checks, setChecks] = useState<HealthCheck[] | null>(null);
  const [notice, setNotice] = useState('');
  const [reloadCount, setReloadCount] = useState(0);
  const [isCheckingEndpoints, setIsCheckingEndpoints] = useState(false);
  const checkEndpointsNow = async () => {
    setIsCheckingEndpoints(true); setNotice('');
    try { const answer = await runEndpointChecks(); setChecks(answer.checks); setNotice(answer.message); }
    catch (error) { setNotice(`Could not check the endpoints: ${(error as Error).message}`); } finally { setIsCheckingEndpoints(false); }
  };
  useEffect(() => {
    setChecks(null); setNotice('');
    fetchSystemHealth()
      .then(answer => { if (needsSetup(answer)) { setNotice(answer.message); setChecks([]); } else setChecks(answer.checks); })
      .catch(error => { setNotice(`Could not load the health checks: ${(error as Error).message}`); setChecks([]); });
  }, [reloadCount]);
  return (
    <section className="sec">
      <div className="hd"><div><h2>System health</h2><p className="sub">Database, updates, backups, sign-ins and disk space. API rows ask each API as a Leader, a Pastor and a Cashier. Endpoint rows show the last automatic check of each address; the list is kept under Manage data, Endpoint checks.</p></div>
        <div className="hd-act"><button className="btn ghost" onClick={checkEndpointsNow} disabled={isCheckingEndpoints}>{isCheckingEndpoints ? 'Checking…' : 'Check endpoints now'}</button>
          <button className="btn reload" onClick={() => setReloadCount(count => count + 1)}>Run checks again</button></div></div>
      {notice ? <div className="note"><span>{notice}</span></div> : null}
      <div className="card flush">
        <div className="scroll"><table><thead><tr><th>Check</th><th>Status</th><th>Last run</th><th>Detail</th></tr></thead><tbody>
          {(checks ?? []).map(check => <tr key={check.check}><td>{check.check}</td><td><span className={'pill' + (check.status === 'ok' ? '' : ' w')}>{STATUS_LABEL[check.status]}</span></td><td>{check.last_run}</td><td>{check.detail}</td></tr>)}
        </tbody></table></div>
        {checks === null ? <div className="empty">Running checks…</div> : null}
      </div>
      <ApiHistory />
    </section>
  );
}
