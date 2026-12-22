import type { ApiResponse } from './types';

/** The dashboards a signed-in person can get. Leaders do not use Operations Intelligence. */
export type RoleKey = 'cashier' | 'accounting' | 'pastor' | 'management' | 'admin';

export const ROLE_KEYS: RoleKey[] = ['cashier', 'accounting', 'pastor', 'management', 'admin'];

export const ROLE_LABEL: Record<RoleKey, string> = {
  cashier: 'Cashier', accounting: 'Accounting', pastor: 'Pastor', management: 'Operations', admin: 'Admin',
};

/** UserType codes from the portal: FI = Finance (acts as Cashier), ACNT = Accountant, PTR = Pastor. */
export function roleFromViewer(viewer: ApiResponse['viewer'] | null | undefined): RoleKey {
  if (!viewer) return 'admin';
  if (viewer.role === 'Admin') return 'admin';
  switch (viewer.type) {
    case 'FI': return 'cashier';
    case 'ACNT': return 'accounting';
    case 'PTR': return 'pastor';
    case 'MGMT': return 'management';
    default: return 'admin';
  }
}

/** "Cashier Operations Intelligence", used in the sidebar and page title. */
export const productName = (role: RoleKey) => (role === 'management' ? 'Operations Intelligence' : `${ROLE_LABEL[role]} Operations Intelligence`);

/** Pastor and Cashier are tied to one campus; where the other roles show their role, these two show that campus. */
export const assignedCampusOf = (viewer: ApiResponse['viewer'] | null | undefined) => {
  const role = roleFromViewer(viewer);
  return (role === 'pastor' || role === 'cashier') && viewer?.campus ? viewer.campus : '';
};

/** Sidebar and page title: "<Role> Operations Intelligence" (e.g. Cashier), plain "Operations Intelligence" for Management. The campus shows under the signed-in name. */
export const productNameFor = (viewer: ApiResponse['viewer'] | null | undefined) => productName(roleFromViewer(viewer));

/** The line under the signed-in name: the campus for Pastor and Cashier, the role for everyone else. */
export const accountSubtitleFor = (viewer: ApiResponse['viewer'] | null | undefined) =>
  assignedCampusOf(viewer) || (roleFromViewer(viewer) === 'management' ? 'Operations Admin' : viewer?.role ?? '');

/** Name of the approvals page: "<Campus> approvals" for Pastor and Cashier, "Cashier approvals" for everyone else. */
export const recordsLabel = (viewer: ApiResponse['viewer'] | null | undefined) =>
  assignedCampusOf(viewer) ? `${assignedCampusOf(viewer)} approvals` : roleFromViewer(viewer) === 'pastor' ? 'Pastor approvals' : 'Cashier approvals';

/** Pastor and Cashier open on their own records. */
export const opensOnRecords = (viewer: ApiResponse['viewer'] | null | undefined) => {
  const role = roleFromViewer(viewer);
  return role === 'pastor' || role === 'cashier';
};

/** Pastors do not see subsidy amounts (the API also withholds them). Cashier, Accounting, Operations Admin and Admin do. */
export const canSeeAmounts = (viewer: ApiResponse['viewer'] | null | undefined) =>
  roleFromViewer(viewer) !== 'pastor' || (viewer?.permissions ?? []).includes('release_vouchers');

/** Accounting, Operations Admin and Admin are not gated to a campus: they can pick any campus and drill down.
 *  Cashier and Pastor are tied to their own campus (the server enforces it), so they get no campus filter. */
export const canFilterByCampus = (viewer: ApiResponse['viewer'] | null | undefined) => {
  const role = roleFromViewer(viewer);
  return role === 'accounting' || role === 'management' || role === 'admin';
};

/** The portal page where each role acts on what the dashboards show. Roles without portal access have no entry, so no button is shown to them. */
const PORTAL_LINK: Partial<Record<RoleKey, { label: string; url: string }>> = {
  pastor: { label: 'Open the old view', url: '/approvals_list/' },
  cashier: { label: 'Open the old view', url: '/?classic=1' },
};
export const portalLinkFor = (viewer: ApiResponse['viewer'] | null | undefined) => PORTAL_LINK[roleFromViewer(viewer)] ?? null;

/** Tabs of the records page. */
export type RecordsTab = 'records' | 'pending' | 'leaders' | 'history' | 'desk';
const RECORDS_TAB_LABEL: Record<RecordsTab, string> = {
  records: 'Records', pending: 'Trip Approvals', leaders: 'Account approvals', history: 'Approval history', desk: 'Cashier desk',
};

/**
 * The tabs a Pastor or a Cashier gets. Each starts with the tabs of the original portal pages of that role, then gains the
 * tabs of the other role for every permission the System Admin gave that person (User permissions, "This person" column).
 * Every other role has no tabs (null): it sees the records table alone.
 */
export function recordsTabsFor(role: RoleKey, permissions: readonly string[] = []): { id: RecordsTab; label: string }[] | null {
  if (role !== 'pastor' && role !== 'cashier') return null;
  const isPastor = role === 'pastor';
  const has = (code: string) => permissions.includes(code);
  const tabs: RecordsTab[] = ['records'];
  if (isPastor || has('approve_bookings')) tabs.push('pending');
  if (isPastor || has('approve_accounts')) tabs.push('leaders');
  if (isPastor || has('approve_bookings')) tabs.push('history');
  if (!isPastor || has('release_vouchers')) tabs.push('desk');
  return tabs.map(id => ({ id, label: RECORDS_TAB_LABEL[id] }));
}
