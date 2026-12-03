/**
 * Page registry — the one place to add, rename or hide a page.
 *
 * To add a page:
 *   1. Create the component in src/pages/.
 *   2. Add its id to `View` and `VIEWS` in src/lib/types.ts.
 *   3. Add an entry below. TypeScript will refuse to build until every View has one.
 */
import type { ComponentType } from 'react';
import type { View } from './lib/types';
import { Overview } from './pages/Overview';
import { Campuses, Definitions, Leaders, Payouts, Vehicles } from './pages/ReportPages';
import { Records } from './pages/Records';
import { Settings } from './pages/Settings';
import { ReleaseNotes } from './pages/ReleaseNotes';
import { EmailDraft } from './pages/EmailDraft';

export interface PageConfig {
  /** Page heading. */
  title: string;
  /** Sidebar label and breadcrumb. */
  label: string;
  component: ComponentType;
  /** 'reports' = top sidebar group; 'admin' = lower group; 'none' = not in the sidebar. */
  nav: 'reports' | 'admin';
  /** Only accounts with viewer.can_settings (Admin) can open it. */
  adminOnly?: boolean;
  /** Show the period/campus filters and Export button. */
  reportTools?: boolean;
  /** Breadcrumb goes through "Reports /". */
  underReports?: boolean;
}

export const ROUTES: Record<View, PageConfig> = {
  overview:    { title: 'Operations overview', label: 'Overview', component: Overview, nav: 'reports', reportTools: true },
  campuses:    { title: 'Campus reports', label: 'Campus reports', component: Campuses, nav: 'reports', reportTools: true, underReports: true },
  payouts:     { title: 'Subsidy payouts', label: 'Subsidy payouts', component: Payouts, nav: 'reports', reportTools: true, underReports: true },
  leaders:     { title: 'Leader attendance', label: 'Leader attendance', component: Leaders, nav: 'reports', reportTools: true, underReports: true },
  vehicles:    { title: 'Vehicle bookings', label: 'Vehicle bookings', component: Vehicles, nav: 'reports', reportTools: true, underReports: true },
  records:     { title: 'Cashier dashboard', label: 'Cashier records', component: Records, nav: 'reports' },
  settings:    { title: 'Settings & permissions', label: 'Settings & permissions', component: Settings, nav: 'admin', adminOnly: true },
  email:       { title: 'Management email', label: 'Management email', component: EmailDraft, nav: 'admin', adminOnly: true },
  definitions: { title: 'Data definitions', label: 'Data definitions', component: Definitions, nav: 'admin' },
  releases:    { title: 'Release notes', label: 'Release notes', component: ReleaseNotes, nav: 'admin' },
};

/** Sidebar order follows the order of ROUTES above. */
export const navItems = (group: PageConfig['nav'], isAdmin: boolean) =>
  (Object.keys(ROUTES) as View[]).filter(v => ROUTES[v].nav === group && (!ROUTES[v].adminOnly || isAdmin));

/** Falls back to the overview when a page is not allowed. */
export const allowedView = (v: View, isAdmin: boolean): View => (ROUTES[v].adminOnly && !isAdmin ? 'overview' : v);
