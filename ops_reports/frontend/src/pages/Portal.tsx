import { useState } from 'react';
import { VIEWER } from '../lib/api';
import { roleFromViewer, type RoleKey } from '../lib/roles';

export interface PortalTab { label: string; url: string }

/** Portal pages each role works in. They open inside the page that needs them, in the viewer below, not on a page of their own. */
export const PORTAL_TABS: Partial<Record<RoleKey, PortalTab[]>> = {
  pastor: [
    { label: 'Pending approvals', url: '/approvals_list/' },
    { label: 'Leader approvals', url: '/leaders/approvals_list/' },
    { label: 'Approval history', url: '/approval-history/' },
  ],
  cashier: [{ label: 'Cashier desk', url: '/' }],
  accounting: [{ label: 'Accountant dashboard', url: '/accounting/' }],
};

/** Approval Pages: the original Django portal pages, kept apart from the dashboards. Other pages link here to act. */
export function ApprovalPages() {
  const role = roleFromViewer(VIEWER);
  const tabs = PORTAL_TABS[role] ?? [];
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="hd"><div><h2>Approval Pages</h2>
        <p className="sub">The original portal pages, where approvals and payouts are decided. The dashboards only summarise them.</p></div></div>
      <PortalViewer tabs={tabs} />
    </div>
  );
}

/** The existing portal viewer. Pass `tabs` to show only some of the role's portal pages. */
export function PortalViewer({ tabs }: { tabs?: PortalTab[] }) {
  const all = tabs ?? PORTAL_TABS[roleFromViewer(VIEWER)] ?? [];
  const [i, setI] = useState(0);
  if (!all.length) return null;
  const tab = all[Math.min(i, all.length - 1)];
  return (
    <section className="sec">
      {all.length > 1 ? <div className="tabs" role="tablist">{all.map((t, k) => (
        <button key={t.url} role="tab" aria-selected={k === i} className={k === i ? 'on' : ''} onClick={() => setI(k)}>{t.label}</button>))}</div> : null}
      <iframe key={tab.url} className="portal-frame" title={tab.label} src={tab.url} />
    </section>
  );
}
