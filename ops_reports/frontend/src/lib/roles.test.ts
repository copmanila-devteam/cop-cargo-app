import { describe, expect, it } from 'vitest';
import { canFilterByCampus, canSeeAmounts, opensOnRecords, portalLinkFor, roleFromViewer } from './roles';

const viewer = (type: string, role = '') => ({ email: 'x@example.test', type, role, can_settings: false });

describe('roles', () => {
  it('maps portal user types to dashboards', () => {
    expect(['FI', 'ACNT', 'PTR', 'MGMT'].map(type => roleFromViewer(viewer(type)))).toEqual(['cashier', 'accounting', 'pastor', 'management']);
    expect(roleFromViewer(viewer('FI', 'Admin'))).toBe('admin');
  });
  it('hides amounts from Pastors only', () => {
    expect(canSeeAmounts(viewer('PTR'))).toBe(false);
    expect(canSeeAmounts(viewer('FI'))).toBe(true);
  });
  it('keeps Pastor and Cashier on their own campus records', () => {
    for (const type of ['PTR', 'FI']) {
      expect(opensOnRecords(viewer(type))).toBe(true);
      expect(canFilterByCampus(viewer(type))).toBe(false);
    }
    expect(canFilterByCampus(viewer('MGMT'))).toBe(true);
    expect(portalLinkFor(viewer('MGMT'))).toBeNull();
  });
});
