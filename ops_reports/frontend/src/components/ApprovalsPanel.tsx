import { VIEWER } from '../lib/api';
import { approvalCounts, inScope } from '../lib/metrics';
import { inPeriod } from '../lib/dataset';
import { dateLabel, num } from '../lib/format';
import { roleFromViewer, type RoleKey } from '../lib/roles';
import { useReports } from '../state/ReportsContext';

/** Roles that open the dashboard on pending approvals. */
export const APPROVAL_ROLES: RoleKey[] = ['pastor', 'admin', 'management'];

/** Front-of-dashboard summary of bookings waiting for a decision. Details live on the Pending approvals page. */
export function ApprovalsPanel() {
  const { dataset, ui, scope, go } = useReports();
  const role = roleFromViewer(VIEWER);
  if (!APPROVAL_ROLES.includes(role) || !dataset.approvals) return null;
  const approvalTotals = approvalCounts(dataset, ui.period, scope);
  const pending = dataset.approvals.filter(booking => booking.status === 'pending' && inPeriod(booking, ui.period) && inScope(booking, scope)).sort((booking, y) => (booking.date < y.date ? 1 : -1));
  const today = dataset.exported.slice(0, 10) || dataset.dmax;
  const age = (bookingDate: string) => Math.max(0, Math.round((Date.parse(today) - Date.parse(bookingDate)) / 864e5));
  const pendingByCampus = new Map<string, number>();
  for (const booking of pending) pendingByCampus.set(booking.campus, (pendingByCampus.get(booking.campus) ?? 0) + 1);
  const top = [...pendingByCampus.entries()].sort((first, second) => second[1] - first[1]).slice(0, 3);
  return (
    <section className={`card approvals-panel${approvalTotals.pending ? ' has' : ''}`} aria-label="Pending approvals">
      <div className="ap-l">
        <div><h2>Pending approvals</h2>
          <p className="sub">{pending.length ? `Oldest has waited ${age(pending[pending.length - 1].date)} day${age(pending[pending.length - 1].date) === 1 ? '' : 's'} (${dateLabel(pending[pending.length - 1].date)})` : 'Nothing is waiting for a decision.'}</p></div>
        {top.length ? <div className="ap-top">{top.map(([campus, pendingCount]) => <button key={campus} onClick={() => go('approvals', { campus })}><b>{pendingCount}</b> {campus}</button>)}</div> : null}
      </div>
      <div className="ap-r">
        <div className="ap-n">{num(approvalTotals.pending)}</div>
        <div className="ap-act">
        <button className="btn" onClick={() => go('approvals', {}, null, 'all')}>See all pending</button>
        </div>
      </div>
    </section>
  );
}
