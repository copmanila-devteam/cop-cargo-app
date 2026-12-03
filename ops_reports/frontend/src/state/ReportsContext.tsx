import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import type { Agg, DateRange, Period, RecordFilter, Trip, UnpaidRule, View } from '../lib/types';
import { VIEWS } from '../lib/types';
import type { Dataset } from '../lib/dataset';
import { prevPeriod } from '../lib/dataset';
import { agg, base, compare, type Comparison, type Scope } from '../lib/metrics';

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

const viewFromHash = (): View => {
  const h = window.location.hash.slice(1) as View;
  return VIEWS.includes(h) ? h : 'overview';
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

export function ReportsProvider(props: { ds: Dataset; source: 'api' | 'upload'; reload: () => void; replaceData: () => void; children: ReactNode }) {
  const { ds } = props;
  const [settings, setSettingsState] = useState<Settings>(initialSettings);
  const [ui, setUiState] = useState<UiState>(() => ({
    view: viewFromHash(), period: 'all', campus: 'All', service: 'All', f: {}, d0: '', d1: '', q: '',
    sort: { k: 'ts', d: -1 }, page: 1, per: 12, open: null, mode: 'view', lq: '', ls: { k: 'trips', d: -1 },
  }));

  const setUi = useCallback<Ctx['setUi']>(patch => {
    setUiState(s => ({ ...s, ...(typeof patch === 'function' ? patch(s) : patch) }));
  }, []);
  const setSettings = useCallback((patch: Partial<Settings>) => setSettingsState(s => ({ ...s, ...patch })), []);

  useEffect(() => {
    const on = () => setUi({ view: viewFromHash() });
    window.addEventListener('hashchange', on);
    return () => window.removeEventListener('hashchange', on);
  }, [setUi]);

  const go = useCallback<Ctx['go']>((view, f, dr) => {
    setUi({ view, f: f ?? {}, d0: dr?.d0 ?? '', d1: dr?.d1 ?? '', page: 1, q: '', open: null });
    if (window.location.hash.slice(1) !== view) window.location.hash = view;
    window.scrollTo(0, 0);
  }, [setUi]);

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
