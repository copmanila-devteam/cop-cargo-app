import { describe, expect, it } from 'vitest';
import { dataAlertKey, isAlertShown, unreadKeysOf } from './alertRead';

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
});
