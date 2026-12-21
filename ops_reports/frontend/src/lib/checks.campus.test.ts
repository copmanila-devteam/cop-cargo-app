import { describe, expect, it } from 'vitest';
import { ALL_CAMPUSES_LABEL, campusOfInsight, insightsForCampus, modelRecs } from './checks';
import type { Insight } from './types';

const forecastOf = (campus: string, expected: number): Insight => ({
  id: `forecast-${campus}`, kind: 'forecast', severity: 'info', title: `${campus}: plan`, detail: 'd',
  action: { label: 'See', view: 'records', filter: campus === ALL_CAMPUSES_LABEL ? {} : { campus } },
  data: { campus, expected, low: expected - 5, high: expected + 5, last: expected - 2, avg_group: 10, bookings: 4, trend: 'rising' },
});
const INSIGHTS: Insight[] = [
  forecastOf(ALL_CAMPUSES_LABEL, 90), forecastOf('Main', 50), forecastOf('North', 40),
  { id: 'rightsize-North', kind: 'rightsize', severity: 'medium', title: 'North: small groups', detail: 'd', action: { label: 'Review', view: 'records', filter: { campus: 'North', flag: 'small' } } },
  { id: 'quality-1', kind: 'quality', severity: 'info', title: 'Data quality', detail: 'd', action: { label: 'Open', view: 'records' } },
];

describe('recommendations by campus', () => {
  it('reads the campus of a card from its numbers or its link', () => {
    expect(INSIGHTS.map(campusOfInsight)).toEqual([ALL_CAMPUSES_LABEL, 'Main', 'North', 'North', '']);
  });
  it('shows every card, the combined forecast first, when no campus is picked', () => {
    expect(insightsForCampus(INSIGHTS, 'All')).toEqual(INSIGHTS);
  });
  it('shows only the picked campus plus cards about no single campus', () => {
    expect(insightsForCampus(INSIGHTS, 'North').map(insight => insight.id)).toEqual(['forecast-North', 'rightsize-North', 'quality-1']);
  });
  it('counts waiting bookings across every campus on the combined card for a Pastor', () => {
    const [combined, main] = modelRecs(INSIGHTS.slice(0, 2), 'pastor', { Main: 2, North: 1 });
    expect(combined.impact).toBe('3 bookings are still waiting for approval across all campuses');
    expect(main.impact).toBe('2 bookings are still waiting for approval at Main');
  });
});
