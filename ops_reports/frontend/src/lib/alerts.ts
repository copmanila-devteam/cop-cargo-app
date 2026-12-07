import type { Dataset } from './dataset';
import type { RecordFilter, View } from './types';
import type { RoleKey } from './roles';
import { matchFilter, tierOf } from './metrics';
import { num } from './format';

export interface Alert { id: string; level: 'bad' | 'warn' | 'info'; title: string; detail: string; view: View; filter?: RecordFilter }

const ALL: RoleKey[] = ['cashier', 'accounting', 'pastor', 'management', 'admin'];

/**
 * Alerts the dashboard can raise from data it already has: no table is written, nothing is pushed.
 * Each alert names the roles it is for and opens the view behind it.
 */
export function buildAlerts(ds: Dataset, role: RoleKey): Alert[] {
  const out: (Alert & { roles: RoleKey[] })[] = [];
  const today = ds.dmax;
  const day = ds.rows.filter(t => t.date === today);
  const late = day.filter(t => matchFilter(t, { flag: 'late' }));
  const pending = (ds.approvals ?? []).filter(x => x.status === 'pending');
  const week = ds.rows.filter(t => t.weekStart === (day[0]?.weekStart ?? ''));
  const unpaid = week.filter(t => t.releasedAmount === 0 && t.lateMinutes == null);
  const partial = week.filter(t => tierOf(t) === 'partial');

  if (pending.length) {
    const oldest = pending.map(x => x.date).sort()[0];
    const age = Math.max(0, Math.round((Date.parse(today) - Date.parse(oldest)) / 864e5));
    out.push({ id: 'pending', roles: ['pastor', 'management', 'admin'], level: age > 3 ? 'bad' : 'warn', view: 'approvals',
      title: `${num(pending.length)} booking${pending.length === 1 ? '' : 's'} waiting for approval`, detail: `The oldest has waited ${age} day${age === 1 ? '' : 's'}.` });
  }
  if (day.length) out.push({ id: 'arrivals', roles: ['pastor', 'management', 'admin'], level: late.length ? 'warn' : 'info', view: 'roster',
    title: `${num(day.length)} leader${day.length === 1 ? '' : 's'} arrived on ${today}`, detail: late.length ? `${late.length} arrived late.` : 'All on time.' });
  if (late.length) out.push({ id: 'late', roles: ['cashier', 'accounting', 'management', 'admin'], level: 'warn', view: 'records', filter: { flag: 'late' },
    title: `${late.length} late arrival${late.length === 1 ? '' : 's'} on ${today}`, detail: 'Late without a valid reason releases nothing.' });
  if (unpaid.length) out.push({ id: 'unpaid', roles: ['cashier', 'accounting', 'management', 'admin'], level: 'warn', view: 'reconcile',
    title: `${num(unpaid.length)} on-time trip${unpaid.length === 1 ? '' : 's'} this week released nothing`, detail: 'Check whether they were absent or still need paying.' });
  if (partial.length) out.push({ id: 'partial', roles: ['accounting', 'management', 'admin'], level: 'info', view: 'records', filter: { flag: 'partial' },
    title: `${num(partial.length)} trip${partial.length === 1 ? '' : 's'} released below 50% this week`, detail: 'Fewer registered members than the vehicle holds.' });
  return out.filter(a => a.roles.includes(role) && ALL.includes(role)).map(({ roles: _r, ...a }) => a);
}
