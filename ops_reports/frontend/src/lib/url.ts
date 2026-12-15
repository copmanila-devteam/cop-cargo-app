import type { Flag, Period, RecordFilter, View } from './types';
import { VIEWS } from './types';
import { VIEWER } from './api';
import { opensOnRecords } from './roles';

/** Every page has its own address: /reports/ is the overview, /reports/<view>/ is the rest. Filters travel in the query string. */
export const REPORTS_BASE = '/reports/';

/** The period a page opens on when the address names none. Operations Admin and Admin open on the last complete week. */
let defaultPeriod: Period = 'all';
export const setDefaultPeriod = (period: Period) => { defaultPeriod = period; };

export interface UrlState { period?: Period; campus?: string; service?: string; f?: RecordFilter; d0?: string; d1?: string }

export function viewUrl(view: View, s: UrlState = {}): string {
  const q = new URLSearchParams();
  if (s.period && s.period !== defaultPeriod) q.set('period', s.period);
  if (s.campus && s.campus !== 'All') q.set('campus', s.campus);
  if (s.service && s.service !== 'All') q.set('service', s.service);
  const filter = s.f ?? {};
  if (filter.flag) q.set('flag', filter.flag);
  if (filter.leader != null) q.set('leader', filter.leader);
  if (filter.campus) q.set('fcampus', filter.campus);
  if (filter.vehicle) q.set('vehicle', filter.vehicle);
  if (filter.service) q.set('fservice', filter.service);
  if (s.d0) q.set('d0', s.d0);
  if (s.d1) q.set('d1', s.d1);
  // Pastor and Cashier open on their records, so the overview needs a flag the server lets through
  if (view === 'overview' && opensOnRecords(VIEWER)) q.set('overview', '1');
  const qs = q.toString();
  return REPORTS_BASE + (view === 'overview' ? '' : view + '/') + (qs ? '?' + qs : '');
}

/** The page named by the address, falling back to an old #view link, then the overview. */
export function viewFromLocation(loc: Pick<Location, 'pathname' | 'hash'> = window.location): View {
  const seg = loc.pathname.replace(/\/+$/, '').split('/').pop() as View;
  if (VIEWS.includes(seg) && seg !== 'overview') return seg;
  const h = loc.hash.slice(1) as View;
  return VIEWS.includes(h) ? h : 'overview';
}

/** Filters and scope carried by the address. */
export function stateFromLocation(loc: Pick<Location, 'search'> = window.location) {
  const q = new URLSearchParams(loc.search);
  const filter: RecordFilter = {};
  const flag = q.get('flag'); if (flag) filter.flag = flag as Flag;
  const leader = q.get('leader'); if (leader !== null) filter.leader = leader;
  const fc = q.get('fcampus'); if (fc) filter.campus = fc;
  const vh = q.get('vehicle'); if (vh) filter.vehicle = vh;
  const fs = q.get('fservice'); if (fs) filter.service = fs;
  return {
    period: q.get('period') || defaultPeriod, campus: q.get('campus') || 'All', service: q.get('service') || 'All',
    f: filter, d0: q.get('d0') || '', d1: q.get('d1') || '',
  };
}

/** 'Report an issue' opens the IT request form (also set as IT_REQUEST_FORM_URL in settings.py for the classic pages). */
export const IT_REQUEST_FORM_URL = 'https://cop-shortly.replit.app/form-it-request';
