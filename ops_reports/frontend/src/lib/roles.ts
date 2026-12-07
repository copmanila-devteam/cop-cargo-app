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
export const productName = (r: RoleKey) => (r === 'management' ? 'Operations Intelligence' : `${ROLE_LABEL[r]} Operations Intelligence`);

/** Pastor and Cashier are tied to one campus; where the other roles show their role, these two show that campus. */
export const assignedCampusOf = (viewer: ApiResponse['viewer'] | null | undefined) => {
  const role = roleFromViewer(viewer);
  return (role === 'pastor' || role === 'cashier') && viewer?.campus ? viewer.campus : '';
};

/** Sidebar and page title: "Campus Main Operations Intelligence" for Pastor and Cashier, "<Role> Operations Intelligence" for the rest. */
export const productNameFor = (viewer: ApiResponse['viewer'] | null | undefined) =>
  assignedCampusOf(viewer) ? `${assignedCampusOf(viewer)} Operations Intelligence` : productName(roleFromViewer(viewer));

/** The line under the signed-in name: the campus for Pastor and Cashier, the role for everyone else. */
export const accountSubtitleFor = (viewer: ApiResponse['viewer'] | null | undefined) =>
  assignedCampusOf(viewer) || (roleFromViewer(viewer) === 'management' ? 'Operations Admin' : viewer?.role ?? '');

/** Name of the records page: "<Campus> records" for Pastor and Cashier, "Cashier records" for everyone else. */
export const recordsLabel = (viewer: ApiResponse['viewer'] | null | undefined) =>
  assignedCampusOf(viewer) ? `${assignedCampusOf(viewer)} records` : roleFromViewer(viewer) === 'pastor' ? 'Pastor records' : 'Cashier records';

/** Pastor and Cashier open on their own records. */
export const opensOnRecords = (viewer: ApiResponse['viewer'] | null | undefined) => {
  const role = roleFromViewer(viewer);
  return role === 'pastor' || role === 'cashier';
};

/** Pastors do not see subsidy amounts (the API also withholds them). Cashier, Accounting, Operations Admin and Admin do. */
export const canSeeAmounts = (viewer: ApiResponse['viewer'] | null | undefined) => roleFromViewer(viewer) !== 'pastor';

/** Accounting, Operations Admin and Admin are not gated to a campus: they can pick any campus and drill down.
 *  Cashier and Pastor are tied to their own campus (the server enforces it), so they get no campus filter. */
export const canFilterByCampus = (viewer: ApiResponse['viewer'] | null | undefined) => {
  const role = roleFromViewer(viewer);
  return role === 'accounting' || role === 'management' || role === 'admin';
};

/** The portal page where each role acts on what the dashboards show. Roles without portal access have no entry, so no button is shown to them. */
const PORTAL_LINK: Partial<Record<RoleKey, { label: string; url: string }>> = {
  pastor: { label: 'Open the old view', url: '/approvals_list/' },
  cashier: { label: 'Open the old view', url: '/' },
};
export const portalLinkFor = (viewer: ApiResponse['viewer'] | null | undefined) => PORTAL_LINK[roleFromViewer(viewer)] ?? null;
