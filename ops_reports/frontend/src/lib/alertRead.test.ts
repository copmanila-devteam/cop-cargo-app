import { describe, expect, it } from 'vitest';
import { dataAlertKey, isAlertShown, mergeAlerts, unreadKeysOf } from './alertRead';

describe('alert read state', () => {
  it('gives a browser alert a key that changes with the day and the numbers in its title', () => {
    const first = dataAlertKey('2026-12-20', { id: 'late', title: '2 late arrivals' });
    expect(first).toBe('data:2026-12-20:late:2 late arrivals');
    expect(dataAlertKey('2026-12-20', { id: 'late', title: '3 late arrivals' })).not.toBe(first);
    expect(dataAlertKey('2026-12-21', { id: 'late', title: '2 late arrivals' })).not.toBe(first);
    expect(dataAlertKey('2026-12-20', { id: 'late', title: 'x'.repeat(400) }).length).toBe(200);
  });
  it('hides read alerts unless All is chosen', () => {
    const readKeys = new Set(['a']);
    expect(isAlertShown('a', readKeys, 'unread')).toBe(false);
    expect(isAlertShown('a', readKeys, 'all')).toBe(true);
    expect(isAlertShown('b', readKeys, 'unread')).toBe(true);
  });
  it('lists what is still unread', () => {
    expect(unreadKeysOf(['a', 'b', 'c'], new Set(['b']))).toEqual(['a', 'c']);
  });
  it('merges portal and browser alerts, most urgent first, without counting approvals twice', () => {
    const dataAlerts = [
      { id: 'pending', category: 'trip_approvals', level: 'warn' as const, title: '5 bookings waiting', detail: '', view: 'approvals' as const },
      { id: 'late', category: 'late', level: 'bad' as const, title: '1 late arrival', detail: '', view: 'records' as const },
    ];
    const portalAlerts = [{ id: 'trip:Main', key: '2026-12-20:trip_approvals:Main:2', category: 'trip_approvals', campus: 'Main', count: 2, level: 'warn' as const, title: '2 bookings waiting at Main', detail: '', view: 'approvals' as const }];
    const merged = mergeAlerts(dataAlerts, portalAlerts, '2026-12-20');
    expect(merged.map(alert => alert.key)).toEqual(['data:2026-12-20:late:1 late arrival', '2026-12-20:trip_approvals:Main:2']);
    expect(merged[1].filter).toEqual({ campus: 'Main' });
    expect(mergeAlerts(dataAlerts, [{ ...portalAlerts[0], when: 'Latest booking: 20 Dec 2026, 09:40 AM' }], '2026-12-20', 'Checked 21 Dec 2026, 12:40 AM').map(alert => alert.when))
      .toEqual(['Checked 21 Dec 2026, 12:40 AM', 'Latest booking: 20 Dec 2026, 09:40 AM']);
    // Without the portal's answer the browser's own approval alert stays.
    expect(mergeAlerts(dataAlerts, null, '2026-12-20').map(alert => alert.id)).toEqual(['late', 'pending']);
    expect(unreadKeysOf(merged.map(alert => alert.key), new Set(['data:2026-12-20:late:1 late arrival']))).toHaveLength(1);
  });
});
