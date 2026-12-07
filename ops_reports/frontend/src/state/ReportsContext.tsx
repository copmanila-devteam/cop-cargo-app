import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import type { Agg, DateRange, Period, RecordFilter, Trip, UnpaidRule, View } from '../lib/types';
import type { Dataset } from '../lib/dataset';
import { prevPeriod } from '../lib/dataset';
import { VIEWER } from '../lib/api';
import { canFilterByCampus } from '../lib/roles';
import { addDays, mondayIndex } from '../lib/format';
import { agg, base, compare, type Comparison, type Scope } from '../lib/metrics';
import { setDefaultPeriod, stateFromLocation, viewFromLocation, viewUrl } from '../lib/url';

export type SortKey = keyof Trip;
export interface UiState {
  view: View;
  period: Period;
  campus: string;
  service: string;
  f: RecordFilter;
  d0: string; d1: string;
  q: string;
  sort: { k: SortKey; d: 1 | -1 };
  page: number; per: number;
  open: number | null; mode: 'view' | 'rem';
  lq: string;
  ls: { k: 'name' | 'campus' | 'trips' | 'last' | 'released'; d: 1 | -1 };
}

export const ROLES = ['Operations admin', 'Campus coordinator', 'Cashier', 'Viewer'] as const;
export const PERMS: [string, string][] = [
  ['Overview and campus reports', 'view'], ['Subsidy payouts', 'view'], ['Leader attendance', 'view'],
  ['Vehicle bookings', 'view'], ['Cashier records', 'view'], ['Export records', 'export'],
  ['See leader names and remarks', 'pii'], ['Manage users and settings', 'admin'],
];
export interface User { n: string; e: string; r: string; c: string }
export interface Settings {
  unpaid: UnpaidRule;
  period: Period;
  grid: Record<string, number[]>;
  users: User[];
  saved: string;
}

const initialSettings: Settings = {
  unpaid: 'short', period: 'all',
  grid: {
    'Operations admin': [1, 1, 1, 1, 1, 1, 1, 1], 'Campus coordinator': [1, 1, 1, 1, 1, 0, 1, 0],
    Cashier: [0, 1, 0, 0, 1, 1, 1, 0], Viewer: [1, 0, 1, 1, 0, 0, 0, 0],
  },
  users: [
    { n: 'Jamie Dela Cruz', e: 'jamie@example.org', r: 'Operations admin', c: 'All' },
    { n: 'Sample coordinator', e: 'coordinator@example.org', r: 'Campus coordinator', c: 'South' },
    { n: 'Sample cashier', e: 'cashier@example.org', r: 'Cashier', c: 'Main' },
    { n: 'Sample viewer', e: 'viewer@example.org', r: 'Viewer', c: 'All' },
  ],
  saved: '',
};

interface Ctx {
  ds: Dataset;
  source: 'api' | 'upload';
  reload: () => void;
  replaceData: () => void;
  ui: UiState;
  setUi: (patch: Partial<UiState> | ((s: UiState) => Partial<UiState>)) => void;
  settings: Settings;
  setSettings: (patch: Partial<Settings>) => void;
  go: (view: View, f?: RecordFilter, dr?: Partial<DateRange> | null) => void;
  scope: Scope;
  cur: Trip[]; prev: Trip[] | null; a: Agg; p: Agg | null;
  C: Comparison;
}

const ReportsCtx = createContext<Ctx | null>(null);

export function useReports() {
  const c = useContext(ReportsCtx);
  if (!c) throw new Error('useReports must be used inside <ReportsProvider>');
  return c;
}

/** Every role opens on the current calendar week (Monday to Sunday). If that week has no records yet, on the newest week that does. */
function openingPeriod(ds: Dataset): Period {
  const now = new Date();
  const todayLocal = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
  const currentWeekMonday = addDays(todayLocal, -mondayIndex(todayLocal));
  if (ds.weeks.includes(currentWeekMonday)) return 'w' + currentWeekMonday;
  return ds.weeks[0] ? 'w' + ds.weeks[0] : 'all';
}

/** Cashier and Pastor are tied to their own campus, so a campus in the address or a click never narrows their view further. */
function withoutCampusFilter(state: UiState, campusFilterAllowed: boolean): UiState {
  if (campusFilterAllowed) return state;
  return { ...state, campus: 'All', f: { ...state.f, campus: undefined } };
}

export function ReportsProvider(props: { ds: Dataset; source: 'api' | 'upload'; reload: () => void; replaceData: () => void; children: ReactNode }) {
  const { ds } = props;
  const [openingPeriodChoice] = useState<Period>(() => { const choice = openingPeriod(ds); setDefaultPeriod(choice); return choice; });
  const [settings, setSettingsState] = useState<Settings>({ ...initialSettings, period: openingPeriodChoice });
  const campusFilterAllowed = canFilterByCampus(VIEWER);
  const [ui, setUiState] = useState<UiState>(() => withoutCampusFilter({
    view: viewFromLocation(), ...stateFromLocation(), q: '',
    sort: { k: 'timestamp', d: -1 }, page: 1, per: 12, open: null, mode: 'view', lq: '', ls: { k: 'trips', d: -1 },
  }, campusFilterAllowed));

  const setUi = useCallback<Ctx['setUi']>(patch => {
    setUiState(s => withoutCampusFilter({ ...s, ...(typeof patch === 'function' ? patch(s) : patch) }, campusFilterAllowed));
  }, [campusFilterAllowed]);
  const setSettings = useCallback((patch: Partial<Settings>) => setSettingsState(s => ({ ...s, ...patch })), []);

  // Keep the address in step with the filters so a reload or a copied link shows the same selection.
  useEffect(() => {
    const url = viewUrl(ui.view, { period: ui.period, campus: ui.campus, service: ui.service, f: ui.f, d0: ui.d0, d1: ui.d1 });
    if (url !== window.location.pathname + window.location.search) window.history.replaceState(null, '', url);
  }, [ui.view, ui.period, ui.campus, ui.service, ui.f, ui.d0, ui.d1]);

  /** Opening another page is a normal page load at that page's own address; the selection travels with it. */
  const go = useCallback<Ctx['go']>((view, f, dr) => {
    window.location.assign(viewUrl(view, { period: ui.period, campus: ui.campus, service: ui.service, f, d0: dr?.d0, d1: dr?.d1 }));
  }, [ui.period, ui.campus, ui.service]);

  const scope = useMemo(() => ({ campus: ui.campus, service: ui.service }), [ui.campus, ui.service]);
  const derived = useMemo(() => {
    const cur = base(ds, ui.period, scope)!;
    const prev = base(ds, prevPeriod(ds, ui.period), scope);
    return {
      cur, prev,
      a: agg(cur, settings.unpaid),
      p: prev && agg(prev, settings.unpaid),
      C: compare(ds, ui.period, scope, settings.unpaid),
    };
  }, [ds, ui.period, scope, settings.unpaid]);

  const value: Ctx = {
    ds, source: props.source, reload: props.reload, replaceData: props.replaceData,
    ui, setUi, settings, setSettings, go, scope, ...derived,
  };
  return <ReportsCtx.Provider value={value}>{props.children}</ReportsCtx.Provider>;
}
