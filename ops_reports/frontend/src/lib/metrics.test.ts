import { describe, expect, it } from 'vitest';
import { entitledOf, matchFilter, notClaimedOf, shortfallOf, tierOf } from './metrics';
import type { Trip } from './types';

const trip = (overrides: Partial<Trip>) => ({ subsidyAmount: 1000, releasedAmount: 500, lateMinutes: null, memberCount: 12, voucherCode: 'V1', ...overrides }) as Trip;

describe('release rule', () => {
  it('entitles a trip to half of the fare', () => {
    expect(entitledOf(trip({}))).toBe(500);
    expect(tierOf(trip({}))).toBeNull();
  });
  it('puts each shortfall in one tier', () => {
    expect(tierOf(trip({ releasedAmount: 0, lateMinutes: 5 }))).toBe('late');
    expect(tierOf(trip({ releasedAmount: 0 }))).toBe('absent');
    expect(tierOf(trip({ releasedAmount: 300 }))).toBe('partial');
    expect(notClaimedOf(trip({ releasedAmount: 300 }))).toEqual({ late: 0, absent: 0, partial: 200 });
  });
  it('never treats a release above half as a shortfall', () => {
    expect(shortfallOf(trip({ releasedAmount: 900 }))).toBe(0);
  });
  it('filters released trips that have no voucher', () => {
    expect(matchFilter(trip({ voucherCode: '' }), { flag: 'novoucher' })).toBe(true);
    expect(matchFilter(trip({}), { flag: 'novoucher' })).toBe(false);
  });
});
