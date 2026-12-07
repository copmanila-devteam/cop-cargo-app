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

export function buildChecks(a: Agg, ap: ApprovalCounts, unpaidFlag: 'short' | 'zero', role: RoleKey): Rec[] {
  const out: Rec[] = [];
  const w = (k: string) => WEIGHT[k][role];
  if (a.unpaidN > 0 && role !== 'pastor') out.push({
    id: 'check-unpaid', source: 'check', score: w('unpaid') + Math.min(a.unpaidN, 20) / 4,
    title: `${a.unpaidN} booking${a.unpaidN === 1 ? '' : 's'} still unpaid`,
    detail: unpaidFlag === 'short' ? 'Released below the subsidy amount.' : 'Nothing released yet.',
    impact: `${peso(a.unpaidAmt)} unpaid · ${pct(a.unpaidAmt, a.requested)} of requested`,
    action: { label: 'Review unpaid records', view: 'records', filter: { flag: unpaidFlag } },
  });
  if (a.late > 0) out.push({
    id: 'check-late', source: 'check', score: w('late') + Math.min(a.late, 20) / 4,
    title: `${a.late} late arrival${a.late === 1 ? '' : 's'} on record`,
    detail: 'Late without a valid reason releases 0% of the subsidy; check which late trips were still paid.',
    impact: `${a.late} trip${a.late === 1 ? '' : 's'} with a late remark`,
    action: { label: 'See late records', view: 'records', filter: { flag: 'late' } },
  });
  if (a.voucherGaps > 0 && role !== 'pastor') out.push({
    id: 'check-voucher', source: 'check', score: w('voucher') + Math.min(a.voucherGaps, 20) / 4,
    title: `${a.voucherGaps} released payout${a.voucherGaps === 1 ? '' : 's'} without a voucher`,
    detail: 'Verify proof before the next weekly close; released payouts should carry a voucher reference.',
    impact: `${peso(a.voucherGapAmt)} released without a voucher`,
    action: { label: 'Close the documentation loop', view: 'records', filter: { flag: 'novoucher' } },
  });
  if (a.small > 0) out.push({
    id: 'check-small', source: 'check', score: w('small') + Math.min(a.small, 20) / 4,
    title: `${a.small} group${a.small === 1 ? '' : 's'} under 10 members`,
    detail: 'Small groups may not need a full vehicle.',
    impact: `${pct(a.small, a.trips)} of this period's trips`,
    action: { label: 'See small groups', view: 'records', filter: { flag: 'small' } },
  });
  if (ap.known && ap.pending > 0) out.push({
    id: 'check-pending', source: 'check', score: w('pending') + Math.min(ap.pending, 20) / 4,
    title: `${ap.pending} booking${ap.pending === 1 ? '' : 's'} waiting for approval`,
    detail: 'Still pending a decision.',
    impact: `${ap.rate.toFixed(0)}% of ${ap.submitted} submitted are approved`,
    action: { label: `See the ${ap.pending} pending booking${ap.pending === 1 ? '' : 's'}`, view: 'approvals' },
  });
  if (ap.known && ap.rejected > 0) out.push({
    id: 'check-rejected', source: 'check', score: w('rejected') + Math.min(ap.rejected, 20) / 4,
    title: `${ap.rejected} booking${ap.rejected === 1 ? '' : 's'} rejected`,
    detail: 'Worth checking why they were turned down.',
    impact: `${pct(ap.rejected, ap.submitted)} of submitted bookings`,
    action: { label: 'Open the approvals summary', view: 'approvals' },
  });
  return out;
}

/** Pending bookings per campus, so a forecast can say what is already waiting. */
export type PendingByCampus = Record<string, number>;

/** Rewords a campus forecast for the person reading it. Other model insights keep the server's wording. */
function forecastFor(i: Insight, role: RoleKey, pending: PendingByCampus): Pick<Rec, 'title' | 'detail' | 'impact' | 'action'> {
  const d = i.data;
  if (!d) return { title: i.title, detail: i.detail, action: i.action };
  const range = `${d.low}–${d.high}`;
  const move = d.expected > d.last ? `up from ${d.last}` : d.expected < d.last ? `down from ${d.last}` : `the same as last week (${d.last})`;
  const waiting = pending[d.campus] ?? 0;
  switch (role) {
    case 'pastor':
      return {
        title: `${d.campus}: expect about ${d.expected} people next week`,
        detail: `Attendance is ${d.trend} (${move} last week, likely range ${range}). Bookings need approving before the service so every group has transport.`,
        impact: waiting ? `${waiting} ${d.campus} booking${waiting === 1 ? ' is' : 's are'} still waiting for approval` : `No ${d.campus} bookings waiting for approval`,
        action: { label: waiting ? 'Review pending approvals' : 'See pending approvals', view: 'approvals', filter: undefined },
      };
    case 'cashier':
    case 'accounting':
      return {
        title: `${d.campus}: about ${d.bookings} bookings to pay out next week`,
        detail: `Expect about ${d.expected} attendees (range ${range}) in groups averaging ${d.avg_group}. Have subsidy cash ready for roughly ${d.bookings} bookings.`,
        action: i.action,
      };
    case 'management':
      return {
        title: `${d.campus}: attendance heading to about ${d.expected}`,
        detail: `${d.trend[0].toUpperCase() + d.trend.slice(1)} trend, ${move} last week (range ${range}). About ${d.bookings} bookings at ${d.avg_group} per group: check vehicle capacity.`,
        action: i.action,
      };
    default:
      return { title: i.title, detail: i.detail, action: i.action };
  }
}

export function modelRecs(insights: Insight[], role: RoleKey, pending: PendingByCampus = {}): Rec[] {
  return insights.filter(i => KIND_ROLES[i.kind].includes(role)).map(i => {
    const w = i.kind === 'forecast' ? forecastFor(i, role, pending) : { title: i.title, detail: i.detail, impact: undefined, action: i.action };
    return { id: 'model-' + i.id, source: SOURCE_OF_KIND[i.kind], ...w, score: SEVERITY_BASE[i.severity] + KIND_BONUS[i.kind][role] };
  });
}

/** Highest score first; ties keep their order. */
export const rank = (l: Rec[]) => [...l].sort((x, y) => y.score - x.score);
