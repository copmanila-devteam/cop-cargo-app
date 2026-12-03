import { VIEWER } from '../lib/api';
import type { View } from '../lib/types';
import { ROUTES, navItems } from '../routes';
import { useReports } from '../state/ReportsContext';

export function Sidebar({ active, isAdmin }: { active: View; isAdmin: boolean }) {
  const { go, source } = useReports();
  const link = (v: View) => (
    <a key={v} href={'#' + v} className={active === v ? 'on' : ''} onClick={e => { e.preventDefault(); go(v); }}>{ROUTES[v].label}</a>
  );
  return (
    <nav className="side" aria-label="Workspace">
      {VIEWER ? (
        <form method="post" action={VIEWER.logout_url || '/logout'} className="logout">
          <input type="hidden" name="csrfmiddlewaretoken" value={VIEWER.csrf || ''} />
          <span title={VIEWER.email}>{VIEWER.role}</span>
          <button type="submit" className="btn ghost">Log out</button>
        </form>
      ) : null}
      <div className="logo"><img src="/static/img/cargo_logo.png" alt="CarGo" className="logo-image" /><span>Operations intelligence</span></div>
      <div className="nav">
        <h6>Workspace</h6>
        {navItems('reports', isAdmin).map(link)}
        <hr />
        {navItems('admin', isAdmin).map(link)}
      </div>
      <div className="demo"><b>{source === 'api' ? 'LIVE' : 'EXPORT'}</b><br />{source === 'api' ? 'Live from the CarGo portal.' : 'Built from an uploaded cashier export.'}</div>
    </nav>
  );
}
