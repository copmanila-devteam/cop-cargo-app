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
import { AuditLog } from './pages/AuditLog';
import { Backups } from './pages/Backups';
import { SignIns } from './pages/SignIns';
import { SystemHealth } from './pages/SystemHealth';
import { ServerLogs } from './pages/ServerLogs';
import { Issues, ReportIssuePage } from './pages/Issues';
import { ManageData } from './pages/ManageData';

/** Sidebar groups from top to bottom. */
export type NavGroup = 'portal' | 'workspace' | 'foryou' | 'bottom';

export interface PageConfig {
  /** Page heading. */
  title: string;
  /** Sidebar label and breadcrumb. */
  label: string;
  component: ComponentType;
  /** Sidebar group: 'workspace' = the mockup pages; 'foryou' = extra pages beyond the mockup; 'bottom' = Data definitions and Release notes. */
  nav: NavGroup;
  /** Roles that find this page under PORTAL instead of its own group. */
  portalFor?: RoleKey[];
  /** Only accounts with viewer.can_settings (Admin) can open it. */
  adminOnly?: boolean;
  /** Only these roles see it in the sidebar and can open it. Leave out for everyone. */
  roles?: RoleKey[];
  /** With `roles`: the page also opens for a person of another role who holds one of these permissions (shared per person in User permissions). */
  rolesOrAnyPermission?: string[];
  /** Permission codes (from the User permissions matrix); the person needs at least one. Replaces `roles` for pages that can be delegated. */
  anyPermission?: string[];
  /** Show the period/campus filters and Export button. */
  reportTools?: boolean;
  /** Breadcrumb goes through "Reports /". */
  underReports?: boolean;
  /** Hidden from the sidebar and not openable (even by URL) until its backend exists. Set true to switch a page off. */
  hiddenUntilBackendReady?: boolean;
  /** Left out of the sidebar (still openable) for people with this permission, e.g. Report an issue is a tab of Issues for them. */
  hiddenInNavWithPermission?: string;
}

export const ROUTES: Record<View, PageConfig> = {
  overview:    { title: 'Operations overview', label: 'Overview', component: Overview, nav: 'workspace', reportTools: true },
  approvals:   { title: 'Trip Approvals', label: 'Trip Approvals', component: Approvals, nav: 'foryou', portalFor: ['pastor'], reportTools: true, roles: ['pastor', 'admin', 'management'], rolesOrAnyPermission: ['approve_bookings'] },
  alerts:      { title: 'Alerts', label: 'Alerts', component: Alerts, nav: 'foryou' },
  reconcile:   { title: 'Reconcile', label: 'Reconcile', component: Reconcile, nav: 'foryou', reportTools: true, roles: ['cashier', 'accounting', 'admin', 'management'] },
  roster:      { title: 'Service roster', label: 'Service roster', component: Roster, nav: 'foryou', roles: ['pastor', 'admin', 'management'] },
  liveboard:   { title: 'Live board', label: 'Live board', component: LiveBoard, nav: 'foryou', roles: ['admin', 'management'] },
  issues:      { title: 'Issues', label: 'Issues', component: Issues, nav: 'foryou', anyPermission: ['manage_issues'] },
  campuses:    { title: 'Campus reports', label: 'Campus reports', component: Campuses, nav: 'workspace', reportTools: true, underReports: true },
  payouts:     { title: 'Subsidy payouts', label: 'Subsidy payouts', component: Payouts, nav: 'workspace', reportTools: true, underReports: true, roles: ['cashier', 'accounting', 'management', 'admin'] },
  leaders:     { title: 'Leader attendance', label: 'Leader attendance', component: Leaders, nav: 'workspace', reportTools: true, underReports: true },
  vehicles:    { title: 'Vehicle bookings', label: 'Vehicle bookings', component: Vehicles, nav: 'workspace', reportTools: true, underReports: true },
  records:     { title: 'Cashier dashboard', label: 'Cashier / Pastor records', component: Records, nav: 'workspace', portalFor: ['pastor', 'cashier'] },
  fares:       { title: 'Fare matrix', label: 'Fare matrix', component: Fares, nav: 'foryou', anyPermission: ['edit_fares', 'view_fares'] },
  audit:       { title: 'Audit log', label: 'Audit log', component: AuditLog, nav: 'foryou', anyPermission: ['view_audit'] },
  health:      { title: 'System health', label: 'System health', component: SystemHealth, nav: 'foryou', anyPermission: ['view_audit'] },
  serverlogs:  { title: 'Server logs', label: 'Server logs', component: ServerLogs, nav: 'foryou', anyPermission: ['view_audit'] },
  signins:     { title: 'Sign-ins', label: 'Sign-ins', component: SignIns, nav: 'foryou', anyPermission: ['view_audit'] },
  backups:     { title: 'Backups', label: 'Backups', component: Backups, nav: 'foryou', anyPermission: ['manage_backups'] },
  manage:      { title: 'Manage data', label: 'Manage data', component: ManageData, nav: 'foryou', anyPermission: ['manage_data', 'edit_fares', 'manage_users'] },
  reportissue: { title: 'Raise a Ticket to IT', label: 'Raise a Ticket to IT', component: ReportIssuePage, nav: 'foryou' },
  settings:    { title: 'User permissions', label: 'User permissions', component: Settings, nav: 'foryou', anyPermission: ['manage_users'] },
  email:       { title: 'Management email', label: 'Management email', component: EmailDraft, nav: 'foryou', adminOnly: true },
  definitions: { title: 'Data definitions', label: 'Data definitions', component: Definitions, nav: 'bottom' },
  releases:    { title: 'Release notes', label: 'Release notes', component: ReleaseNotes, nav: 'bottom' },
};

const isPageEnabled = (value: View) => !ROUTES[value].hiddenUntilBackendReady;

const roleOk = (value: View) => {
  const { roles: allowedRoles, rolesOrAnyPermission: sharedPermissions } = ROUTES[value];
  return !allowedRoles || allowedRoles.includes(roleFromViewer(VIEWER)) || !!sharedPermissions?.some(code => VIEWER?.permissions?.includes(code));
};

/** Pages that follow the permission matrix: the person needs at least one of the listed permissions (an uploaded export has no viewer, so it shows everything). */
const hiddenFromNav = (value: View) => {
  const permission = ROUTES[value].hiddenInNavWithPermission;
  return !!permission && !!VIEWER?.permissions?.includes(permission);
};
const permissionOk = (value: View) => {
  const needed = ROUTES[value].anyPermission;
  return !needed || !VIEWER || needed.some(code => VIEWER?.permissions?.includes(code));
};

/** Sidebar order follows the order of ROUTES above. */
const groupOf = (value: View): NavGroup => (ROUTES[value].portalFor?.includes(roleFromViewer(VIEWER)) ? 'portal' : ROUTES[value].nav);

const GROUP_HEADING: Record<NavGroup, string> = { portal: 'Portal', workspace: 'Workspace', foryou: 'Just for you', bottom: 'Workspace' };

/** The sidebar heading a page sits under, used at the start of its breadcrumb. */
export const groupHeadingOf = (value: View) => GROUP_HEADING[groupOf(value)];

/** Pages of one sidebar group for the signed-in person. Trip Approvals comes before the records view in PORTAL. */
export const navItems = (group: NavGroup, isAdmin: boolean) =>
  (Object.keys(ROUTES) as View[]).filter(value => groupOf(value) === group && (!ROUTES[value].adminOnly || isAdmin) && roleOk(value) && permissionOk(value) && isPageEnabled(value) && !hiddenFromNav(value));

/** Falls back to the overview when a page is not allowed. */
export const allowedView = (value: View, isAdmin: boolean): View => ((ROUTES[value].adminOnly && !isAdmin) || !roleOk(value) || !permissionOk(value) || !isPageEnabled(value) ? 'overview' : value);
