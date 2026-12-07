import type { ApiResponse, InsightsResponse } from './types';

/** Signed-in viewer from the last records response; null when data came from an upload. */
export let VIEWER: ApiResponse['viewer'] | null = null;

/** Override at build time with VITE_API_URL if the endpoint lives elsewhere. */
export const API_URL: string = import.meta.env.VITE_API_URL ?? '/reports/api/records/';

/**
 * Fetch cashier records from the Django portal. The request carries the portal's session cookie,
 * so the user must be signed in to cop-cargo.com.
 */
export async function fetchRecords(params: { start?: string; end?: string } = {}, signal?: AbortSignal): Promise<ApiResponse> {
  const url = new URL(API_URL, window.location.origin);
  if (params.start) url.searchParams.set('start_date', params.start);
  if (params.end) url.searchParams.set('end_date', params.end);
  const res = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' }, signal });
  if (res.status === 401 || res.status === 403) throw new Error('Not signed in to the CarGo portal.');
  if (!res.ok) throw new Error(`The CarGo API returned ${res.status}.`);
  const body = (await res.json()) as ApiResponse;
  if (!Array.isArray(body?.records)) throw new Error('The CarGo API response has no "records" list.');
  VIEWER = body.viewer ?? null;
  return body;
}

export interface PortalUser {
  id: number; name: string; email: string; type: string; role: string; campus: string;
  active: boolean; active_leader: boolean; reports_access: boolean; all_campuses: boolean; last_login: string | null; admin_url: string | null;
}
export interface UsersResponse {
  can_list: boolean; me: string; users: PortalUser[];
  access: { allowed_types: string[]; user_admin_types: string[]; all_campus_types: string[]; roles: { code: string; name: string }[] };
}

/** Portal accounts for Settings & permissions (read-only; managed in Django admin). */
export async function fetchUsers(signal?: AbortSignal): Promise<UsersResponse> {
  const url = new URL(API_URL.replace(/records\/?$/, 'users/'), window.location.origin);
  const res = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' }, signal });
  if (res.status === 401 || res.status === 403) throw new Error('Your account cannot see portal users.');
  if (!res.ok) throw new Error(`The CarGo API returned ${res.status}.`);
  return (await res.json()) as UsersResponse;
}

export async function fetchInsights(signal?: AbortSignal): Promise<InsightsResponse> {
  const url = new URL(API_URL.replace(/records\/?$/, 'insights/'), window.location.origin);
  const res = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' }, signal });
  if (!res.ok) throw new Error(`The insights service returned ${res.status}.`);
  return (await res.json()) as InsightsResponse;
}
