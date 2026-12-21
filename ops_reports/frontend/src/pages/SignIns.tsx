import { useEffect, useState } from 'react';
import { CardTables } from '../components/CardTables';
import { SignInCharts } from '../components/SignInCharts';
import { fetchSignIns, needsSetup, type SignInAnalytics, type SignInPerson } from '../lib/api';
import { num } from '../lib/format';
import { useTable } from '../lib/useTable';
import { Loader } from '../components/Skeleton';

/** Sign-ins: who signed in last, on what device and browser, how, and who keeps failing. Kept one year. Follows the audit log permission. */
export function SignIns() {
  const [analytics, setAnalytics] = useState<SignInAnalytics | null>(null);
  const [notice, setNotice] = useState('');
  const [reloadCount, setReloadCount] = useState(0);
  useEffect(() => {
    setAnalytics(null); setNotice('');
    fetchSignIns()
      .then(answer => { if (needsSetup(answer)) setNotice(answer.message); else setAnalytics(answer); })
      .catch(error => setNotice(`Could not load the sign-ins: ${(error as Error).message}`));
  }, [reloadCount]);

  const people = analytics?.people ?? [];
  const table = useTable<SignInPerson>(people, {
    pageSize: 10, text: person => `${person.name} ${person.email} ${person.role} ${person.campus} ${person.device} ${person.browser_detail} ${person.system_detail}`,
    placeholder: 'Search name, email, role, device, browser or system',
    filters: [{ key: 'role', label: 'Role', value: person => person.role }, { key: 'device', label: 'Device', value: person => person.device || 'Not recorded' }],
    get: (person, key) => (person as unknown as Record<string, unknown>)[key],
    initial: { k: 'last_sign_in', d: -1 },
  });
  const Th = table.Th;
  const neverSignedIn = people.filter(person => !person.last_sign_in).length;
  const withFailures = people.filter(person => person.failed_30_days > 0).length;
  const recentDays = analytics?.recent_days ?? 30;

  return (
    <CardTables>
      <section className="sec">
        <div className="hd"><div><h2>Sign-ins</h2>
          <p className="sub">Who signed in last, on what device, browser and system, with their versions, and how. Sign-in records are kept for {analytics ? num(analytics.kept_days) : 365} days, then deleted.</p></div>
          <button className="btn reload" onClick={() => setReloadCount(count => count + 1)}>Load again</button></div>
        {notice ? <div className="note"><span>{notice}</span></div> : null}
        <div className="grid g4">
          <div className="card kpi"><div className="l">Accounts</div><div className="n">{num(people.length)}</div><div className="s">in the portal</div></div>
          <div className="card kpi"><div className="l">Signed in</div><div className="n">{num(people.filter(person => person.sign_ins_30_days > 0).length)}</div><div className="s">in the last {recentDays} days</div></div>
          <div className="card kpi"><div className="l">Failed sign-ins</div><div className="n">{num(withFailures)}</div><div className="s">accounts with a failed try in {recentDays} days</div></div>
          <div className="card kpi"><div className="l">Never signed in</div><div className="n">{num(neverSignedIn)}</div><div className="s">accounts with no sign-in on record</div></div>
        </div>
        {analytics?.graph ? <SignInCharts graph={analytics.graph} recentDays={recentDays} /> : null}
        <div className="card flush">
          <div className="hd"><div><h2>People</h2><p className="sub">One row for each account. The counts cover the last {recentDays} days.</p></div><div className="hd-act">{table.search}</div></div>
          <div className="scroll"><table><thead><tr>
            <Th k="name" first={1}>Name</Th><Th k="role">Role</Th><Th k="campus">Campus</Th><Th k="last_sign_in" first={-1}>Last sign-in</Th><Th k="device">Device</Th><Th k="browser_detail">Browser</Th><Th k="system_detail">System</Th>
            <Th k="method">Method</Th><Th k="sign_ins_30_days" first={-1}>Sign-ins</Th><Th k="failed_30_days" first={-1}>Failed</Th><Th k="last_failed" first={-1}>Last failed</Th>
          </tr></thead><tbody>
            {table.items.map(person => (
              <tr key={person.id}>
                <td className="l"><b>{person.name}</b><br /><span className="sub">{person.email}{person.is_active ? '' : ' · switched off'}</span></td>
                <td className="l">{person.role}</td><td className="l">{person.campus || '–'}</td><td>{person.last_sign_in || 'Never'}</td>
                <td className="l">{person.device || '–'}</td><td className="l">{person.browser_detail || 'Not recorded'}</td><td className="l">{person.system_detail || '–'}</td><td className="l">{person.method || '–'}</td>
                <td>{num(person.sign_ins_30_days)}</td>
                <td>{person.failed_30_days ? <span className="pill w">{num(person.failed_30_days)}</span> : '0'}</td><td>{person.last_failed || '–'}</td>
              </tr>))}
          </tbody></table></div>
          {analytics === null && !notice ? <Loader message="Loading the sign-ins…" /> : null}
          {table.pager}
        </div>
        <div className="card flush">
          <div className="hd"><div><h2>Latest sign-in tries</h2><p className="sub">The newest {analytics ? num(analytics.latest_limit) : 100}, successful or not. Many failed tries from one address can mean someone is guessing passwords.</p></div></div>
          <div className="scroll"><table><thead><tr><th className="l">When</th><th className="l">Email typed</th><th className="l">Result</th><th className="l">Device</th><th className="l">Browser</th><th className="l">System</th><th className="l">Method</th><th className="l">Address</th></tr></thead><tbody>
            {(analytics?.latest ?? []).map(oneTry => (
              <tr key={oneTry.id}>
                <td className="l">{oneTry.when}</td><td className="l">{oneTry.email || '–'}</td>
                <td className="l"><span className={'pill' + (oneTry.succeeded ? '' : ' w')}>{oneTry.succeeded ? 'Signed in' : 'Failed'}</span></td>
                <td className="l">{oneTry.device || '–'}</td><td className="l">{oneTry.browser_detail || 'Not recorded'}</td><td className="l">{oneTry.system_detail || '–'}</td><td className="l">{oneTry.method}</td><td className="l">{oneTry.address || '–'}</td>
              </tr>))}
          </tbody></table></div>
          {analytics && !analytics.latest.length ? <div className="empty">No sign-in has been recorded yet.</div> : null}
        </div>
      </section>
    </CardTables>
  );
}
