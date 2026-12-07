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

/* ---------- Issues: leader problems that Operations Admin and System Admin work through ---------- */

export type IssueStatus = 'open' | 'in_progress' | 'resolved';
export interface IssueSummary {
  id: number; subject: string; campus: string; raised_by: string; status: IssueStatus;
  assigned_to: number | null; assigned_to_name: string; created_at: string; resolved_at: string; message_count: number;
}
export interface IssueMessage { id: number; author: string; body: string; created_at: string }
export interface IssueList { issues: IssueSummary[]; assignees: { id: number; name: string }[]; campuses: string[]; statuses: { code: IssueStatus; label: string }[] }
export interface IssueDetail { issue: IssueSummary; messages: IssueMessage[] }

const ISSUES_URL = API_URL.replace(/records\/?$/, 'issues/');

/** Sends JSON to a portal reports endpoint and returns the answer, or throws with the message the server gave. */
async function sendPortalJson<T>(url: string, payload?: object): Promise<T> {
  const response = await fetch(url, {
    method: payload ? 'POST' : 'GET', credentials: 'same-origin',
    headers: { Accept: 'application/json', ...(payload ? { 'Content-Type': 'application/json', 'X-CSRFToken': VIEWER?.csrf || '' } : {}) },
    body: payload ? JSON.stringify(payload) : undefined,
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body?.error || body?.message || `The portal returned ${response.status}.`);
  return body as T;
}

export const fetchIssues = () => sendPortalJson<IssueList>(ISSUES_URL);
export const fetchIssue = (issueId: number) => sendPortalJson<IssueDetail>(`${ISSUES_URL}${issueId}/`);
export const createIssue = (fields: { subject: string; campus: string; message: string }) => sendPortalJson<{ issue: IssueSummary }>(ISSUES_URL, fields);
export const updateIssue = (issueId: number, changes: { status?: IssueStatus; assigned_to?: number | null; message?: string }) =>
  sendPortalJson<IssueDetail>(`${ISSUES_URL}${issueId}/`, changes);

/* ---------- Teams alerts: the System Admin keeps the Teams webhook and sends the Alerts page's alerts to a channel ---------- */

export type AlertLevel = 'info' | 'warn' | 'bad';
export interface TeamsAlertSettings {
  is_enabled: boolean; is_configured: boolean;
  /** Where the saved webhook points, with the secret part hidden. The link itself never comes back to the browser. */
  webhook_preview: string; minimum_level: AlertLevel; levels: { code: AlertLevel; label: string }[];
  last_sent_at: string; last_result: string; updated_at: string;
}
export interface TeamsSendResponse { ok: boolean; message: string; sent?: number; settings: TeamsAlertSettings }

const TEAMS_ALERTS_URL = API_URL.replace(/records\/?$/, 'alerts/teams/');

export const fetchTeamsAlertSettings = () => sendPortalJson<TeamsAlertSettings>(TEAMS_ALERTS_URL);
/** Send only what changes. An empty `webhook_url` removes the saved link. */
export const saveTeamsAlertSettings = (changes: { is_enabled?: boolean; webhook_url?: string; minimum_level?: AlertLevel }) =>
  sendPortalJson<TeamsAlertSettings>(TEAMS_ALERTS_URL, changes);
export const sendTeamsTestMessage = () => sendPortalJson<TeamsSendResponse>(`${TEAMS_ALERTS_URL}test/`, {});
export const sendAlertsToTeams = (alerts: { level: AlertLevel; title: string; detail: string }[], dataDate: string) =>
  sendPortalJson<TeamsSendResponse>(`${TEAMS_ALERTS_URL}send/`, { alerts, data_date: dataDate });

/* ---------- Pastor approvals: the same Django endpoints the original approval pages call ---------- */

/** Result of a portal call that changes something: ok plus the message to show the person. */
export interface ActionResult { ok: boolean; message: string }

/** GET JSON from a portal page the way the original pages do. */
async function getPortalJson<T>(url: string): Promise<T> {
  const response = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json', 'X-Requested-With': 'XMLHttpRequest' } });
  if (response.status === 401 || response.status === 403) throw new Error('Your session has ended or you are not allowed to open this page. Sign in again.');
  if (!(response.headers.get('content-type') || '').includes('application/json')) throw new Error('The portal sent an unexpected response. Refresh the page and try again.');
  const body = await response.json();
  if (!response.ok) throw new Error(body?.message || body?.error || `The portal returned ${response.status}.`);
  return body as T;
}

/** POST to an approve or reject endpoint. The endpoints answer with success plus a message, or an error. */
async function postPortalAction(url: string): Promise<ActionResult> {
  try {
    const response = await fetch(url, { method: 'POST', credentials: 'same-origin', headers: { 'X-CSRFToken': VIEWER?.csrf || '', 'Content-Type': 'application/json' } });
    const body = await response.json().catch(() => ({}));
    const succeeded = response.ok && body.success === true;
    return { ok: succeeded, message: body.message || body.error || (succeeded ? 'Done.' : `The portal returned ${response.status}.`) };
  } catch {
    return { ok: false, message: 'Could not reach the portal. Check your connection and try again.' };
  }
}

export interface PendingBooking {
  id: number; leader_first_name: string; leader_last_name: string; date: string; time_arrived: string | null;
  start_location: string | null; campus: string | null; vehicle: string | null; plate_num: string; subsidy_type: string | null;
  service_schedule: string | null; event: string | null; remarks: string; images: string[];
  users: { id: number; cop_id: string | number; full_name: string }[]; users_count: number;
}
/** `serviceFilter` is '' (all), 'regular' or 'special'. */
export const fetchPendingBookings = (serviceFilter: string) =>
  getPortalJson<{ cashiers: PendingBooking[]; stats: { total: number; approved: number; pending: number } }>(`/api/list/${serviceFilter ? `?service_type=${encodeURIComponent(serviceFilter)}` : ''}`);
export const approveBooking = (bookingId: number) => postPortalAction(`/${bookingId}/approve/`);
export const rejectBooking = (bookingId: number) => postPortalAction(`/${bookingId}/reject/`);

export interface PendingLeader { id: number; go_group_id: string | number | null; first_name: string; last_name: string; email: string }
export const fetchPendingLeaders = () =>
  getPortalJson<{ leaders: PendingLeader[]; stats: { total: number; approved: number; pending: number } }>('/leaders/api/list/');
export const approveLeader = (leaderId: number) => postPortalAction(`/leader/${leaderId}/approve/`);
export const rejectLeader = (leaderId: number) => postPortalAction(`/leader/${leaderId}/reject/`);

/* ---------- System Admin pages: Audit log, System health, Backups ---------- */

/** What every System Admin endpoint answers while the ops_reports tables are not migrated yet. */
export interface SetupNeeded { setup_needed: true; message: string }
export const needsSetup = (answer: unknown): answer is SetupNeeded => Boolean((answer as SetupNeeded | undefined)?.setup_needed);

export interface AuditEntry { id: number; when: string; who: string; action: string; record: string; old_value: Record<string, unknown> | null; new_value: Record<string, unknown> | null }
export interface AuditLogResponse { rows: AuditEntry[]; total: number; truncated: boolean }
export const fetchAuditLog = () => sendPortalJson<AuditLogResponse | SetupNeeded>(API_URL.replace(/records\/?$/, 'audit/'));

export type HealthStatus = 'ok' | 'warn' | 'fail';
export interface HealthCheck { check: string; status: HealthStatus; last_run: string; detail: string }
export const fetchSystemHealth = () => sendPortalJson<{ checks: HealthCheck[] } | SetupNeeded>(API_URL.replace(/records\/?$/, 'health/'));

export interface BackupFile { id: number; file: string; taken: string; size: string; type: string; status: string; restorable: boolean }
export interface BackupList { backups: BackupFile[]; message?: string }
const BACKUPS_URL = API_URL.replace(/records\/?$/, 'backups/');
export const fetchBackups = () => sendPortalJson<BackupList | SetupNeeded>(BACKUPS_URL);
export const backUpNow = () => sendPortalJson<BackupList | SetupNeeded>(BACKUPS_URL, {});
/** `confirmation` must be the exact backup file name. */
export const restoreBackup = (backupId: number, confirmation: string) => sendPortalJson<BackupList | SetupNeeded>(`${BACKUPS_URL}restore/`, { id: backupId, confirm: confirmation });

/* ---------- Maintenance mode (System Admin) ---------- */

export interface MaintenanceState {
  is_enabled: boolean; message: string; expected_back: string; updated_at: string; updated_by: string;
  /** Only the System Admin (superuser) may switch it; other admins can see it. */
  can_change: boolean;
  /** MAINTENANCE_MODE = True in settings.py keeps maintenance on whatever this switch says. */
  forced_by_settings_file: boolean;
}
const MAINTENANCE_URL = API_URL.replace(/records\/?$/, 'maintenance/');
export const fetchMaintenance = () => sendPortalJson<MaintenanceState | SetupNeeded>(MAINTENANCE_URL);
export const saveMaintenance = (changes: { is_enabled: boolean; message: string; expected_back: string }) => sendPortalJson<MaintenanceState | SetupNeeded>(MAINTENANCE_URL, changes);
