import type { ApiResponse } from './types';

/** The dashboards a signed-in person can get. Leaders do not use Operations Intelligence. */
export type RoleKey = 'cashier' | 'accounting' | 'pastor' | 'management' | 'admin';

export const ROLE_KEYS: RoleKey[] = ['cashier', 'accounting', 'pastor', 'management', 'admin'];

export const ROLE_LABEL: Record<RoleKey, string> = {
  cashier: 'Cashier', accounting: 'Accounting', pastor: 'Pastor', management: 'Ops Admin', admin: 'Admin',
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
export const productName = (r: RoleKey) => `${ROLE_LABEL[r]} Operations Intelligence`;

/** Name of the records page: "Pastor records" for pastors, "Cashier records" for everyone else. */
export const recordsLabel = (viewer: ApiResponse['viewer'] | null | undefined) =>
  roleFromViewer(viewer) === 'pastor' ? 'Pastor records' : 'Cashier records';

/** Pastors do not see subsidy amounts (the API also withholds them). Cashier, Accounting, Ops Admin and Admin do. */
export const canSeeAmounts = (viewer: ApiResponse['viewer'] | null | undefined) => roleFromViewer(viewer) !== 'pastor';

/** Accounting, Ops Admin and Admin are not gated to a campus: they can pick any campus and drill down.
 *  Cashier and Pastor are tied to their own campus (the server enforces it), so they get no campus filter. */
export const canFilterByCampus = (viewer: ApiResponse['viewer'] | null | undefined) => {
  const role = roleFromViewer(viewer);
  return role === 'accounting' || role === 'management' || role === 'admin';
};

/** The portal page where each role acts on what the dashboards show. Roles without portal access have no entry, so no button is shown to them. */
const PORTAL_LINK: Partial<Record<RoleKey, { label: string; url: string }>> = {
  pastor: { label: 'Decide in the Portal', url: '/approvals_list/' },
  cashier: { label: 'Release in the Portal', url: '/' },
  accounting: { label: 'Open the Accountant dashboard', url: '/accounting/' },
};
export const portalLinkFor = (viewer: ApiResponse['viewer'] | null | undefined) => PORTAL_LINK[roleFromViewer(viewer)] ?? null;
