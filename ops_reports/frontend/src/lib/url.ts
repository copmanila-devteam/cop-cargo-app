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

export function viewUrl(view: View, state: UrlState = {}): string {
  const query = new URLSearchParams();
  if (state.period && state.period !== defaultPeriod) query.set('period', state.period);
  if (state.campus && state.campus !== 'All') query.set('campus', state.campus);
  if (state.service && state.service !== 'All') query.set('service', state.service);
  const filter = state.f ?? {};
  if (filter.flag) query.set('flag', filter.flag);
  if (filter.leader != null) query.set('leader', filter.leader);
  if (filter.campus) query.set('fcampus', filter.campus);
  if (filter.vehicle) query.set('vehicle', filter.vehicle);
  if (filter.service) query.set('fservice', filter.service);
  if (state.d0) query.set('d0', state.d0);
  if (state.d1) query.set('d1', state.d1);
  // Pastor and Cashier open on their records, so the overview needs a flag the server lets through
  if (view === 'overview' && opensOnRecords(VIEWER)) query.set('overview', '1');
  const queryString = query.toString();
  return REPORTS_BASE + (view === 'overview' ? '' : view + '/') + (queryString ? '?' + queryString : '');
}

/** The page named by the address, falling back to an old #view link, then the overview. */
export function viewFromLocation(loc: Pick<Location, 'pathname' | 'hash'> = window.location): View {
  const seg = loc.pathname.replace(/\/+$/, '').split('/').pop() as View;
  if (VIEWS.includes(seg) && seg !== 'overview') return seg;
  const hashView = loc.hash.slice(1) as View;
  return VIEWS.includes(hashView) ? hashView : 'overview';
}

/** Filters and scope carried by the address. */
export function stateFromLocation(loc: Pick<Location, 'search'> = window.location) {
  const query = new URLSearchParams(loc.search);
  const filter: RecordFilter = {};
  const flag = query.get('flag'); if (flag) filter.flag = flag as Flag;
  const leader = query.get('leader'); if (leader !== null) filter.leader = leader;
  const campusFilter = query.get('fcampus'); if (campusFilter) filter.campus = campusFilter;
  const vehicleFilter = query.get('vehicle'); if (vehicleFilter) filter.vehicle = vehicleFilter;
  const serviceFilter = query.get('fservice'); if (serviceFilter) filter.service = serviceFilter;
  return {
    period: query.get('period') || defaultPeriod, campus: query.get('campus') || 'All', service: query.get('service') || 'All',
    f: filter, d0: query.get('d0') || '', d1: query.get('d1') || '',
  };
}

/** 'Report an issue' opens the IT request form (also set as IT_REQUEST_FORM_URL in settings.py for the classic pages). */
export let IT_REQUEST_FORM_URL = 'https://cop-shortly.replit.app/form-it-request';
/** The portal sends the address saved on the Settings page. */
export const setItRequestFormAddress = (address: string | undefined) => { if (address) IT_REQUEST_FORM_URL = address; };
