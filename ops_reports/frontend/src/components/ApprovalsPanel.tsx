import { VIEWER } from '../lib/api';
import { approvalCounts, inScope } from '../lib/metrics';
import { inPeriod } from '../lib/dataset';
import { dateLabel, num } from '../lib/format';
import { portalLinkFor, roleFromViewer, type RoleKey } from '../lib/roles';
import { useReports } from '../state/ReportsContext';

/** Roles that open the dashboard on pending approvals. */
export const APPROVAL_ROLES: RoleKey[] = ['pastor', 'admin', 'management'];

/** Front-of-dashboard summary of bookings waiting for a decision. Details live on the Pending approvals page. */
export function ApprovalsPanel() {
  const { ds, ui, scope, go } = useReports();
  const role = roleFromViewer(VIEWER);
  const portal = role === 'pastor' ? portalLinkFor(VIEWER) : null;
  if (!APPROVAL_ROLES.includes(role) || !ds.approvals) return null;
  const ac = approvalCounts(ds, ui.period, scope);
  const pending = ds.approvals.filter(x => x.status === 'pending' && inPeriod(x, ui.period) && inScope(x, scope)).sort((x, y) => (x.date < y.date ? -1 : 1));
  const today = ds.exported.slice(0, 10) || ds.dmax;
  const age = (d: string) => Math.max(0, Math.round((Date.parse(today) - Date.parse(d)) / 864e5));
  const by = new Map<string, number>();
  for (const x of pending) by.set(x.campus, (by.get(x.campus) ?? 0) + 1);
  const top = [...by.entries()].sort((x, y) => y[1] - x[1]).slice(0, 3);
  return (
    <section className={`card approvals-panel${ac.pending ? ' has' : ''}`} aria-label="Pending approvals">
      <div className="ap-l">
        <div><h2>Pending approvals</h2>
          <p className="sub">{pending.length ? `Oldest has waited ${age(pending[0].date)} day${age(pending[0].date) === 1 ? '' : 's'} (${dateLabel(pending[0].date)})` : 'Nothing is waiting for a decision.'}</p></div>
        {top.length ? <div className="ap-top">{top.map(([c, n]) => <button key={c} onClick={() => go('approvals')}><b>{n}</b> {c}</button>)}</div> : null}
      </div>
      <div className="ap-r">
        <div className="ap-n">{num(ac.pending)}</div>
        <div className="ap-act">
        {portal ? <a className="btn reload" href={portal.url}>{portal.label}</a> : null}
        <button className="btn" onClick={() => go('approvals')}>See all pending</button>
        </div>
      </div>
    </section>
  );
}
