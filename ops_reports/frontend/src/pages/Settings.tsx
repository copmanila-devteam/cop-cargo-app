import { TableSkeleton } from '../components/Skeleton';
import { useSort } from '../lib/useSort';
import { useEffect, useState } from 'react';
import { useReports } from '../state/ReportsContext';
import { fetchUsers, type UsersResponse } from '../lib/api';
import { MON, dateLabel, num, wkLabel } from '../lib/format';
import type { UnpaidRule } from '../lib/types';

/** Settings & permissions: real portal accounts (read-only, from /ops-reports/api/users/) and the access rules the API enforces. */
export function Settings() {
  const { ds, settings, setSettings, setUi, source, reload, replaceData } = useReports();
  const [data, setData] = useState<UsersResponse | null>(null);
  const [err, setErr] = useState('');
  const [q, setQ] = useState('');
  const [role, setRole] = useState('All');
  const [campus, setCampus] = useState('All');
  const [limit, setLimit] = useState(50);
  useEffect(() => {
    const c = new AbortController();
    fetchUsers(c.signal).then(setData).catch(e => { if ((e as Error).name !== 'AbortError') setErr((e as Error).message); });
    return () => c.abort();
  }, []);

  const { apply, Th } = useSort();
  const users = data?.users ?? [];
  const roles = [...new Set(users.map(u => u.role))].sort();
  const campuses = [...new Set(users.map(u => u.campus).filter(Boolean))].sort();
  const ql = q.trim().toLowerCase();
  const list = apply(users.filter(u => (role === 'All' || u.role === role) && (campus === 'All' || u.campus === campus)
    && (!ql || (u.name + ' ' + u.email).toLowerCase().includes(ql))),
    (u, k) => (u as unknown as Record<string, unknown>)[k === 'access' ? 'reports_access' : k]);
  const count = (r: string) => users.filter(u => u.role === r).length;
  const roleName = (code: string) => data?.access.roles.find(r => r.code === code)?.name ?? code;

  return (
    <>
      <div className="note"><span>ⓘ Accounts come from the CarGo portal and are read-only here. Add users, change roles or campuses in Django admin; the reports follow those settings automatically.</span>{settings.saved ? <b>{settings.saved}</b> : null}</div>
      <div className="card flush">
        <div className="hd"><div><h2>Users</h2><p className="sub">{data?.can_list ? `${num(users.length)} portal accounts · ${roles.map(r => `${count(r)} ${r}`).join(' · ')}` : 'Portal accounts'}</p></div>
          {data?.can_list ? <a className="btn ghost" href="/admin/Account/usertype/">Manage in Django admin</a> : null}</div>
        {err ? <div className="empty">{err}</div>
          : !data ? <TableSkeleton rows={5} cols={6} />
          : <>
            <div className="filters" style={{ padding: '0 22px 14px' }}>
              <label>Search<input type="search" placeholder="Name or email" value={q} onChange={e => { setQ(e.target.value); setLimit(50); }} style={{ minWidth: 220 }} /></label>
              <label>Role<select value={role} onChange={e => { setRole(e.target.value); setLimit(50); }}><option value="All">All roles</option>{roles.map(r => <option key={r}>{r}</option>)}</select></label>
              <label>Campus<select value={campus} onChange={e => { setCampus(e.target.value); setLimit(50); }}><option value="All">All campuses</option>{campuses.map(c => <option key={c}>{c}</option>)}</select></label>
            </div>
            <div className="scroll"><table><thead><tr><Th k="name">Name</Th><Th k="email" className="l">Email</Th><Th k="role" className="l">Role</Th><Th k="campus" className="l">Campus</Th><Th k="access" className="l">Reports access</Th><Th k="last_login" className="l" first={-1}>Last sign-in</Th><th className="l" /></tr></thead><tbody>
              {list.slice(0, limit).map(u => (
                <tr key={u.id}>
                  <td><b>{u.name}</b>{u.email === data.me ? <> <span className="pill">You</span></> : null}{u.active ? null : <> <span className="pill w">Inactive</span></>}</td>
                  <td className="l">{u.email}</td>
                  <td className="l">{u.role}</td>
                  <td className="l">{u.campus || '–'}</td>
                  <td className="l">{u.reports_access ? (u.all_campuses ? 'All campuses' : 'Own campus') : <span className="na">No access</span>}</td>
                  <td className="l">{u.last_login ? dateLabel(u.last_login) : <span className="na">Never</span>}</td>
                  <td className="l">{u.admin_url ? <a className="go" href={u.admin_url}>Edit</a> : null}</td>
                </tr>
              ))}
            </tbody></table></div>
            <div className="pager"><span>Showing {Math.min(limit, list.length)} of {list.length} accounts</span>
              {list.length > limit ? <button className="go plain" onClick={() => setLimit(limit + 100)}>Show more</button> : null}</div>
          </>}
      </div>
      <div className="card flush">
        <div className="hd"><div><h2>Role permissions</h2><p className="sub">What each portal role can do in these reports. Set in <code>ops_reports/views.py</code>.</p></div></div>
        <div className="scroll"><table><thead><tr><th>Permission</th>{(data?.access.roles ?? []).map(r => <th key={r.code} className="c">{r.name}</th>)}<th className="c">Superuser</th></tr></thead><tbody>
          {data ? [
            ['Open the reports and cashier records', (c: string) => data.access.allowed_types.includes(c)],
            ['See all campuses (Admin and Management always; others when assigned to Campus Main)', (c: string) => data.access.allowed_types.includes(c)],
            ['Export records to Excel', (c: string) => data.access.allowed_types.includes(c)],
            ['Open Settings & permissions (user list)', (c: string) => data.access.user_admin_types.includes(c)],
          ].map(([label, ok]) => (
            <tr key={label as string}><td>{label as string}</td>
              {data.access.roles.map(r => <td key={r.code} className="c">{(ok as (c: string) => boolean)(r.code) ? <span className="ck">✓</span> : <span className="ck no">–</span>}</td>)}
              <td className="c"><span className="ck">✓</span></td></tr>
          )) : null}
        </tbody></table></div>
        <div className="pager"><span>Admin and Management see every campus. Other roles outside Campus Main see only their own campus's records, the same as the Accountant Export. {data ? `Roles: ${data.access.roles.map(r => `${r.code} = ${roleName(r.code)}`).join(', ')}.` : ''}</span></div>
      </div>
      <div className="grid g2">
        <div className="card">
          <div className="hd"><div><h2>Reporting settings</h2><p className="sub">These change the figures across every page.</p></div></div>
          <div className="filters" style={{ flexDirection: 'column', alignItems: 'stretch' }}>
            <label>Unpaid subsidy rule<select value={settings.unpaid} onChange={e => setSettings({ unpaid: e.target.value as UnpaidRule, saved: 'Unpaid rule updated' })}>
              <option value="short">Subsidy Amount not covered by Amount Released</option>
              <option value="zero">Subsidy Amount on records with nothing released</option></select></label>
            <label>Default reporting period<select value={settings.period} onChange={e => { setSettings({ period: e.target.value, saved: 'Default period updated' }); setUi({ period: e.target.value }); }}>
              <option value="all">All dates</option>
              <option value={'m' + ds.M1}>Latest month · {MON[ds.M1]} {ds.year}</option>
              {ds.weeks[0] ? <option value={'w' + ds.weeks[0]}>Latest week · {wkLabel(ds.weeks[0])}</option> : null}
            </select></label>
          </div>
        </div>
        <div className="card">
          <div className="hd"><div><h2>Data source</h2><p className="sub">Where the figures come from.</p></div></div>
          <dl className="defs" style={{ margin: 0 }}>
            <dt>Current source</dt><dd>{source === 'api' ? 'CarGo database (live)' : 'Uploaded cashier export'}, {num(ds.rows.length)} entries, {dateLabel(ds.dmin)} to {dateLabel(ds.dmax)}.</dd>
            <dt>Refresh</dt><dd>{source === 'api' ? 'Loaded live on every page load.' : 'Manual. Upload a newer export to update the figures.'}</dd>
          </dl>
          <div style={{ display: 'flex', gap: 10, marginTop: 14 }}>
            <button className="btn ghost" onClick={reload}>Reload from API</button>
            <button className="btn ghost" onClick={replaceData}>Upload an export instead</button>
          </div>
        </div>
      </div>
    </>
  );
}
