/**
 * Page registry — the one place to add, rename or hide a page.
 *
 * To add a page:
 *   1. Create the component in src/pages/.
 *   2. Add its id to `View` and `VIEWS` in src/lib/types.ts.
 *   3. Add an entry below. TypeScript will refuse to build until every View has one.
 */
import type { ComponentType } from 'react';
import type { View } from './lib/types';
import { VIEWER } from './lib/api';
import { roleFromViewer, type RoleKey } from './lib/roles';
import { Approvals } from './pages/Approvals';
import { Overview } from './pages/Overview';
import { Campuses, Definitions, Leaders, Payouts, Vehicles } from './pages/ReportPages';
import { Records } from './pages/Records';
import { Settings } from './pages/Settings';
import { ReleaseNotes } from './pages/ReleaseNotes';
import { EmailDraft } from './pages/EmailDraft';
import { Alerts } from './pages/Alerts';
import { Reconcile } from './pages/Reconcile';
import { Roster } from './pages/Roster';
import { LiveBoard } from './pages/LiveBoard';
import { Fares } from './pages/Fares';
import { ApprovalPages } from './pages/Portal';
import { AuditLog, Backups, Issues, SystemHealth } from './pages/Planned';

export interface PageConfig {
  /** Page heading. */
  title: string;
  /** Sidebar label and breadcrumb. */
  label: string;
  component: ComponentType;
  /** 'reports' = top sidebar group; 'admin' = lower group; 'none' = not in the sidebar. */
  nav: 'reports' | 'admin';
  /** Only accounts with viewer.can_settings (Admin) can open it. */
  adminOnly?: boolean;
  /** Only these roles see it in the sidebar and can open it. Leave out for everyone. */
  roles?: RoleKey[];
  /** Show the period/campus filters and Export button. */
  reportTools?: boolean;
  /** Breadcrumb goes through "Reports /". */
  underReports?: boolean;
}

export const ROUTES: Record<View, PageConfig> = {
  'approval-pages': { title: 'Approval Pages', label: 'Approval Pages', component: ApprovalPages, nav: 'reports', roles: ['pastor', 'cashier', 'accounting'] },
  overview:    { title: 'Operations overview', label: 'Overview', component: Overview, nav: 'reports', reportTools: true },
  approvals:   { title: 'Pending approvals', label: 'Pending approvals', component: Approvals, nav: 'reports', reportTools: true, roles: ['pastor', 'admin', 'management'] },
  alerts:      { title: 'Alerts', label: 'Alerts', component: Alerts, nav: 'reports' },
  reconcile:   { title: 'Reconcile', label: 'Reconcile', component: Reconcile, nav: 'reports', reportTools: true, roles: ['cashier', 'accounting', 'admin', 'management'] },
  roster:      { title: 'Service roster', label: 'Service roster', component: Roster, nav: 'reports', roles: ['pastor', 'admin', 'management'] },
  liveboard:   { title: 'Live board', label: 'Live board', component: LiveBoard, nav: 'reports', roles: ['admin', 'management'] },
  issues:      { title: 'Issues', label: 'Issues', component: Issues, nav: 'reports', roles: ['admin', 'management'] },
  campuses:    { title: 'Campus reports', label: 'Campus reports', component: Campuses, nav: 'reports', reportTools: true, underReports: true },
  payouts:     { title: 'Subsidy payouts', label: 'Subsidy payouts', component: Payouts, nav: 'reports', reportTools: true, underReports: true, roles: ['cashier', 'accounting', 'management', 'admin'] },
  leaders:     { title: 'Leader attendance', label: 'Leader attendance', component: Leaders, nav: 'reports', reportTools: true, underReports: true },
  vehicles:    { title: 'Vehicle bookings', label: 'Vehicle bookings', component: Vehicles, nav: 'reports', reportTools: true, underReports: true },
  records:     { title: 'Cashier dashboard', label: 'Cashier records', component: Records, nav: 'reports' },
  fares:       { title: 'Fare matrix', label: 'Fare matrix', component: Fares, nav: 'admin', roles: ['admin'] },
  audit:       { title: 'Audit log', label: 'Audit log', component: AuditLog, nav: 'admin', roles: ['admin'] },
  health:      { title: 'System health', label: 'System health', component: SystemHealth, nav: 'admin', roles: ['admin'] },
  backups:     { title: 'Backups', label: 'Backups', component: Backups, nav: 'admin', roles: ['admin'] },
  settings:    { title: 'Settings & permissions', label: 'Settings & permissions', component: Settings, nav: 'admin', adminOnly: true },
  email:       { title: 'Management email', label: 'Management email', component: EmailDraft, nav: 'admin', adminOnly: true },
  definitions: { title: 'Data definitions', label: 'Data definitions', component: Definitions, nav: 'admin' },
  releases:    { title: 'Release notes', label: 'Release notes', component: ReleaseNotes, nav: 'admin' },
};

const roleOk = (v: View) => { const r = ROUTES[v].roles; return !r || r.includes(roleFromViewer(VIEWER)); };

/** Sidebar order follows the order of ROUTES above. */
export const navItems = (group: PageConfig['nav'], isAdmin: boolean) =>
  (Object.keys(ROUTES) as View[]).filter(v => ROUTES[v].nav === group && (!ROUTES[v].adminOnly || isAdmin) && roleOk(v));

/** Falls back to the overview when a page is not allowed. */
export const allowedView = (v: View, isAdmin: boolean): View => ((ROUTES[v].adminOnly && !isAdmin) || !roleOk(v) ? 'overview' : v);
