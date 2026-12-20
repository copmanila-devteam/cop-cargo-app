import { describe, expect, it } from 'vitest';
import { campusTotals, daysOfWeekHolding, rosterDayChoices, todayOf } from './liveBoard';
import { recordsTabsFor } from './roles';

describe('live board', () => {
  it('uses the server date as today, even when the latest trip is older', () => {
    expect(todayOf({ exported: '2026-12-20T10:05', dmax: '2026-12-13' })).toBe('2026-12-20');
    expect(todayOf({ exported: '', dmax: '2026-12-13' })).toBe('2026-12-13');
  });
  it('totals each campus and keeps a campus with no trip yet', () => {
    const trips = [
      { campus: 'Main', memberCount: 9, lateMinutes: null }, { campus: 'Main', memberCount: 4, lateMinutes: 12 },
      { campus: 'North', memberCount: 10, lateMinutes: null },
    ];
    expect(campusTotals(trips, ['Main', 'North', 'South'])).toEqual([
      { campus: 'Main', trips: 2, members: 13, late: 1 }, { campus: 'North', trips: 1, members: 10, late: 0 },
      { campus: 'South', trips: 0, members: 0, late: 0 },
    ]);
  });
});

describe('service roster days', () => {
  it('lists Monday to Sunday of the week that holds a day', () => {
    expect(daysOfWeekHolding('2026-12-16')).toEqual(['2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19', '2026-12-20']);
  });
  it('offers the current week up to today even with no trips, then earlier days with trips', () => {
    expect(rosterDayChoices(['2026-12-13', '2026-12-11', '2026-12-13'], '2026-12-16')).toEqual(['2026-12-16', '2026-12-15', '2026-12-14', '2026-12-13', '2026-12-11']);
  });
});

describe('records tabs', () => {
  const ids = (role: Parameters<typeof recordsTabsFor>[0], permissions: string[]) => recordsTabsFor(role, permissions)?.map(tab => tab.id) ?? null;
  it('keeps the tabs each role always had', () => {
    expect(ids('pastor', ['approve_bookings', 'approve_accounts'])).toEqual(['records', 'pending', 'leaders', 'history']);
    expect(ids('cashier', ['release_vouchers'])).toEqual(['records', 'desk']);
    expect(ids('accounting', ['release_vouchers'])).toBeNull();
  });
  it('adds the Cashier desk for a Pastor who was given voucher release', () => {
    expect(ids('pastor', ['approve_bookings', 'approve_accounts', 'release_vouchers'])).toEqual(['records', 'pending', 'leaders', 'history', 'desk']);
  });
  it('adds the approval tabs for a Cashier who was given them', () => {
    expect(ids('cashier', ['release_vouchers', 'approve_bookings'])).toEqual(['records', 'pending', 'history', 'desk']);
    expect(ids('cashier', ['release_vouchers', 'approve_accounts'])).toEqual(['records', 'leaders', 'desk']);
  });
});
