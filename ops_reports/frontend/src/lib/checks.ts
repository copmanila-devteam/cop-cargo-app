import type { Agg, DateRange, Insight, RecordFilter, View } from './types';
import type { ApprovalCounts } from './metrics';
import type { RoleKey } from './roles';
import { pct, peso } from './format';

/** One card in "Recommended for you". Checks are facts from this period; forecasts come from the models. */
export interface Rec {
  id: string;
  /** Check = a fact from this period. Forecast = a model's prediction. Plan = an optimised suggestion. */
  source: 'check' | 'forecast' | 'plan';
  title: string;
  detail: string;
  /** Computed from the data on screen, never estimated. */
  impact?: string;
  score: number;
  action: { label: string; view: View; filter?: RecordFilter; range?: DateRange };
}

/** How much each check matters to each role (0–100). */
const WEIGHT: Record<string, Record<RoleKey, number>> = {
  unpaid:   { cashier: 100, accounting: 95, pastor: 50, management: 60, admin: 80 },
  late:     { cashier: 60, accounting: 80, pastor: 55, management: 70, admin: 65 },
  small:    { cashier: 35, accounting: 40, pastor: 60, management: 90, admin: 70 },
  pending:  { cashier: 70, accounting: 45, pastor: 100, management: 55, admin: 75 },
  voucher:  { cashier: 70, accounting: 90, pastor: 0, management: 65, admin: 70 },
  rejected: { cashier: 50, accounting: 40, pastor: 85, management: 45, admin: 60 },
};

const KIND_BONUS: Record<Insight['kind'], Record<RoleKey, number>> = {
  anomaly:   { cashier: 5, accounting: 10, pastor: 0, management: 5, admin: 5 },
  forecast:  { cashier: 0, accounting: 5, pastor: 5, management: 15, admin: 10 },
  rightsize: { cashier: 0, accounting: 0, pastor: 5, management: 15, admin: 10 },
  risk:      { cashier: 15, accounting: 15, pastor: 0, management: 5, admin: 10 },
  noshow:     { cashier: 10, accounting: 0, pastor: 20, management: 10, admin: 10 },
  allocation: { cashier: 10, accounting: 20, pastor: 0, management: 10, admin: 10 },
  membership: { cashier: 0, accounting: 0, pastor: 20, management: 10, admin: 10 },
  quality:    { cashier: 10, accounting: 20, pastor: 0, management: 5, admin: 15 },
};
const ALL_ROLES: RoleKey[] = ['cashier', 'accounting', 'pastor', 'management', 'admin'];
const WITH_AMOUNTS: RoleKey[] = ['cashier', 'accounting', 'management', 'admin'];
/** Which roles see each kind of model card. Pastors never see subsidy amounts, so nothing that shows them reaches a Pastor. */
const KIND_ROLES: Record<Insight['kind'], RoleKey[]> = {
  anomaly: ALL_ROLES, forecast: ALL_ROLES, rightsize: ALL_ROLES,
  risk: WITH_AMOUNTS, allocation: WITH_AMOUNTS, quality: WITH_AMOUNTS,
  noshow: ['pastor', 'cashier', 'management', 'admin'],
  membership: ['pastor', 'management', 'admin'],
};
const SOURCE_OF_KIND: Record<Insight['kind'], Rec['source']> = {
  anomaly: 'forecast', forecast: 'forecast', rightsize: 'forecast', risk: 'forecast', noshow: 'forecast', membership: 'forecast',
  allocation: 'plan', quality: 'check',
};
const SEVERITY_BASE = { high: 80, medium: 60, info: 40 } as const;

export function buildChecks(totals: Agg, approvalTotals: ApprovalCounts, unpaidFlag: 'short' | 'zero', role: RoleKey): Rec[] {
  const out: Rec[] = [];
  const weightOf = (key: string) => WEIGHT[key][role];
  if (totals.unpaidN > 0 && role !== 'pastor') out.push({
    id: 'check-unpaid', source: 'check', score: weightOf('unpaid') + Math.min(totals.unpaidN, 20) / 4,
    title: `${totals.unpaidN} booking${totals.unpaidN === 1 ? '' : 's'} still unpaid`,
    detail: unpaidFlag === 'short' ? 'Released below the subsidy amount.' : 'Nothing released yet.',
    impact: `${peso(totals.unpaidAmt)} unpaid · ${pct(totals.unpaidAmt, totals.requested)} of requested`,
    action: { label: 'Review unpaid records', view: 'records', filter: { flag: unpaidFlag } },
  });
  if (totals.late > 0) out.push({
    id: 'check-late', source: 'check', score: weightOf('late') + Math.min(totals.late, 20) / 4,
    title: `${totals.late} late arrival${totals.late === 1 ? '' : 's'} on record`,
    detail: 'Late without a valid reason releases 0% of the subsidy; check which late trips were still paid.',
    impact: `${totals.late} trip${totals.late === 1 ? '' : 's'} with a late remark`,
    action: { label: 'See late records', view: 'records', filter: { flag: 'late' } },
  });
  if (totals.voucherGaps > 0 && role !== 'pastor') out.push({
    id: 'check-voucher', source: 'check', score: weightOf('voucher') + Math.min(totals.voucherGaps, 20) / 4,
    title: `${totals.voucherGaps} released payout${totals.voucherGaps === 1 ? '' : 's'} without a voucher`,
    detail: 'Verify proof before the next weekly close; released payouts should carry a voucher reference.',
    impact: `${peso(totals.voucherGapAmt)} released without a voucher`,
    action: { label: 'Close the documentation loop', view: 'records', filter: { flag: 'novoucher' } },
  });
  if (totals.small > 0) out.push({
    id: 'check-small', source: 'check', score: weightOf('small') + Math.min(totals.small, 20) / 4,
    title: `${totals.small} group${totals.small === 1 ? '' : 's'} under 10 members`,
    detail: 'Small groups may not need a full vehicle.',
    impact: `${pct(totals.small, totals.trips)} of this period's trips`,
    action: { label: 'See small groups', view: 'records', filter: { flag: 'small' } },
  });
  if (approvalTotals.known && approvalTotals.pending > 0) out.push({
    id: 'check-pending', source: 'check', score: weightOf('pending') + Math.min(approvalTotals.pending, 20) / 4,
    title: `${approvalTotals.pending} booking${approvalTotals.pending === 1 ? '' : 's'} waiting for approval`,
    detail: 'Still pending a decision.',
    impact: `${approvalTotals.rate.toFixed(0)}% of ${approvalTotals.submitted} submitted are approved`,
    action: { label: `See the ${approvalTotals.pending} pending booking${approvalTotals.pending === 1 ? '' : 's'}`, view: 'approvals' },
  });
  if (approvalTotals.known && approvalTotals.rejected > 0) out.push({
    id: 'check-rejected', source: 'check', score: weightOf('rejected') + Math.min(approvalTotals.rejected, 20) / 4,
    title: `${approvalTotals.rejected} booking${approvalTotals.rejected === 1 ? '' : 's'} rejected`,
    detail: 'Worth checking why they were turned down.',
    impact: `${pct(approvalTotals.rejected, approvalTotals.submitted)} of submitted bookings`,
    action: { label: 'Open the approvals summary', view: 'approvals' },
  });
  return out;
}

/** Pending bookings per campus, so a forecast can say what is already waiting. */
export type PendingByCampus = Record<string, number>;

/** The campus filter value that means "no campus picked". */
export const EVERY_CAMPUS = 'All';
/** The name the server gives the forecast that adds every campus up. */
export const ALL_CAMPUSES_LABEL = 'All campuses';

/** The campus a model card is about, or '' when it is about no single campus. */
export const campusOfInsight = (insight: Insight): string => insight.data?.campus ?? insight.action.filter?.campus ?? '';

/**
 * Model cards for the campus picked in the filter. With no campus picked: every card, the All campuses forecast included.
 * With one campus picked: that campus's cards plus the cards about no single campus; other campuses and the combined forecast are left out.
 */
export function insightsForCampus(insights: Insight[], pickedCampus: string): Insight[] {
  if (pickedCampus === EVERY_CAMPUS) return insights;
  return insights.filter(insight => { const campus = campusOfInsight(insight); return !campus || campus === pickedCampus; });
}

/** Rewords a campus forecast for the person reading it. Other model insights keep the server's wording. */
function forecastFor(insight: Insight, role: RoleKey, pending: PendingByCampus): Pick<Rec, 'title' | 'detail' | 'impact' | 'action'> {
  const forecast = insight.data;
  if (!forecast) return { title: insight.title, detail: insight.detail, action: insight.action };
  const range = `${forecast.low}–${forecast.high}`;
  const move = forecast.expected > forecast.last ? `up from ${forecast.last}` : forecast.expected < forecast.last ? `down from ${forecast.last}` : `the same as last week (${forecast.last})`;
  const isCombined = forecast.campus === ALL_CAMPUSES_LABEL;
  const waiting = isCombined ? Object.values(pending).reduce((total, count) => total + count, 0) : pending[forecast.campus] ?? 0;
  const waitingWhere = isCombined ? 'across all campuses' : `at ${forecast.campus}`;
  switch (role) {
    case 'pastor':
      return {
        title: `${forecast.campus}: expect about ${forecast.expected} people next week`,
        detail: `Attendance is ${forecast.trend} (${move} last week, likely range ${range}). Bookings need approving before the service so every group has transport.`,
        impact: waiting ? `${waiting} booking${waiting === 1 ? ' is' : 's are'} still waiting for approval ${waitingWhere}` : `No bookings waiting for approval ${waitingWhere}`,
        action: { label: waiting ? 'Review pending approvals' : 'See pending approvals', view: 'approvals', filter: undefined },
      };
    case 'cashier':
    case 'accounting':
      return {
        title: `${forecast.campus}: about ${forecast.bookings} bookings to pay out next week`,
        detail: `Expect about ${forecast.expected} attendees (range ${range}) in groups averaging ${forecast.avg_group}. Have subsidy cash ready for roughly ${forecast.bookings} bookings.`,
        action: insight.action,
      };
    case 'management':
      return {
        title: `${forecast.campus}: attendance heading to about ${forecast.expected}`,
        detail: `${forecast.trend[0].toUpperCase() + forecast.trend.slice(1)} trend, ${move} last week (range ${range}). About ${forecast.bookings} bookings at ${forecast.avg_group} per group: check vehicle capacity.`,
        action: insight.action,
      };
    default:
      return { title: insight.title, detail: insight.detail, action: insight.action };
  }
}

export function modelRecs(insights: Insight[], role: RoleKey, pending: PendingByCampus = {}): Rec[] {
  return insights.filter(insight => KIND_ROLES[insight.kind].includes(role)).map(insight => {
    const wording = insight.kind === 'forecast' ? forecastFor(insight, role, pending) : { title: insight.title, detail: insight.detail, impact: undefined, action: insight.action };
    return { id: 'model-' + insight.id, source: SOURCE_OF_KIND[insight.kind], ...wording, score: SEVERITY_BASE[insight.severity] + KIND_BONUS[insight.kind][role] };
  });
}

/** Highest score first; ties keep their order. */
export const rank = (recommendations: Rec[]) => [...recommendations].sort((first, second) => second.score - first.score);
