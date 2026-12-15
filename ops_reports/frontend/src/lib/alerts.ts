import type { Dataset } from './dataset';
import type { DateRange, Period, RecordFilter, View } from './types';
import type { RoleKey } from './roles';
import { matchFilter, tierOf } from './metrics';
import { num } from './format';

/** The kind of alert, used by the filter chips on the Alerts page. The first two also exist on the server (they are emailed). */
export const ALERT_CATEGORY_LABEL: Record<string, string> = {
  trip_approvals: 'Trip approvals', account_approvals: 'Account approvals', issues: 'Issues',
  arrivals: 'Arrivals', late_arrivals: 'Late arrivals', unpaid: 'Unpaid trips', partial: 'Partial releases',
};

/** `range` / `period`: the dates the alert counts, so opening it shows exactly those records. */
export interface Alert { id: string; category: string; level: 'bad' | 'warn' | 'info'; title: string; detail: string; view: View; filter?: RecordFilter; range?: DateRange; period?: Period }

const ALL: RoleKey[] = ['cashier', 'accounting', 'pastor', 'management', 'admin'];

/**
 * Alerts the dashboard can raise from data it already has: no table is written, nothing is pushed.
 * Each alert names the roles it is for and opens the view behind it.
 */
export function buildAlerts(dataset: Dataset, role: RoleKey): Alert[] {
  const out: (Alert & { roles: RoleKey[] })[] = [];
  const today = dataset.dmax;
  const day = dataset.rows.filter(trip => trip.date === today);
  const late = day.filter(trip => matchFilter(trip, { flag: 'late' }));
  const pending = (dataset.approvals ?? []).filter(booking => booking.status === 'pending');
  const weekStart = day[0]?.weekStart ?? '';
  const week = dataset.rows.filter(trip => trip.weekStart === weekStart);
  const todayRange: DateRange = { d0: today, d1: today };
  const weekPeriod: Period = weekStart ? 'w' + weekStart : 'all';
  const unpaid = week.filter(trip => trip.releasedAmount === 0 && trip.lateMinutes == null);
  const partial = week.filter(trip => tierOf(trip) === 'partial');

  if (pending.length) {
    const oldest = pending.map(booking => booking.date).sort()[0];
    const age = Math.max(0, Math.round((Date.parse(today) - Date.parse(oldest)) / 864e5));
    out.push({ id: 'pending', category: 'trip_approvals', roles: ['pastor', 'management', 'admin'], level: age > 3 ? 'bad' : 'warn', view: 'approvals', period: 'all',
      title: `${num(pending.length)} booking${pending.length === 1 ? '' : 's'} waiting for approval`, detail: `The oldest has waited ${age} day${age === 1 ? '' : 's'}.` });
  }
  if (day.length) out.push({ id: 'arrivals', category: 'arrivals', roles: ['pastor', 'management', 'admin'], level: late.length ? 'warn' : 'info', view: 'roster', range: todayRange,
    title: `${num(day.length)} leader${day.length === 1 ? '' : 's'} arrived on ${today}`, detail: late.length ? `${late.length} arrived late.` : 'All on time.' });
  if (late.length) out.push({ id: 'late', category: 'late_arrivals', roles: ['cashier', 'accounting', 'management', 'admin'], level: 'warn', view: 'records', filter: { flag: 'late' }, range: todayRange,
    title: `${late.length} late arrival${late.length === 1 ? '' : 's'} on ${today}`, detail: 'Late without a valid reason releases nothing.' });
  if (unpaid.length) out.push({ id: 'unpaid', category: 'unpaid', roles: ['cashier', 'accounting', 'management', 'admin'], level: 'warn', view: 'reconcile', period: weekPeriod,
    title: `${num(unpaid.length)} on-time trip${unpaid.length === 1 ? '' : 's'} this week released nothing`, detail: 'Check whether they were absent or still need paying.' });
  if (partial.length) out.push({ id: 'partial', category: 'partial', roles: ['accounting', 'management', 'admin'], level: 'info', view: 'records', filter: { flag: 'partial' }, period: weekPeriod,
    title: `${num(partial.length)} trip${partial.length === 1 ? '' : 's'} released below 50% this week`, detail: 'Fewer registered members than the vehicle holds.' });
  return out.filter(alert => alert.roles.includes(role) && ALL.includes(role)).map(({ roles: _roles, ...publicAlert }) => publicAlert);
}
