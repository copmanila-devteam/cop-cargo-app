import { setItRequestFormAddress } from './url';
import { requestPasswordConfirmation } from './reauth';
import { completePreferences } from './notificationPreferences';
import type { ApiResponse, InsightsResponse } from './types';

/** Signed-in viewer from the last records response; null when data came from an upload. */
export let VIEWER: ApiResponse['viewer'] | null = null;

/** Cached records carry the viewer too: without it a page first draws as if for a different role. */
export const rememberViewer = (viewer: ApiResponse['viewer'] | undefined) => { VIEWER = viewer ?? null; setItRequestFormAddress(viewer?.it_request_form_url); };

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
  rememberViewer(body.viewer);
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
  /** Filled by Report a problem. Older issues have them empty. */
  page_url?: string; browser?: string; has_screenshot?: boolean;
}
export interface IssueMessage { id: number; author: string; body: string; created_at: string }
export interface IssueList { issues: IssueSummary[]; assignees: { id: number; name: string }[]; campuses: string[]; statuses: { code: IssueStatus; label: string }[] }
export interface IssueDetail { issue: IssueSummary; messages: IssueMessage[] }

const ISSUES_URL = API_URL.replace(/records\/?$/, 'issues/');

/** Sends JSON to a portal reports endpoint and returns the answer, or throws with the message the server gave. */
type HttpMethod = 'GET' | 'POST' | 'PATCH' | 'DELETE';

async function sendPortalJson<T>(url: string, payload?: object, method?: HttpMethod): Promise<T> {
  const verb: HttpMethod = method ?? (payload ? 'POST' : 'GET');
  const sendOnce = async () => {
    const response = await fetch(url, {
      method: verb, credentials: 'same-origin',
      headers: { Accept: 'application/json', ...(verb !== 'GET' ? { 'Content-Type': 'application/json', 'X-CSRFToken': VIEWER?.csrf || '' } : {}) },
      body: payload ? JSON.stringify(payload) : undefined,
    });
    return { response, body: await response.json().catch(() => ({})) };
  };
  let { response, body } = await sendOnce();
  if (response.status === 403 && body?.reauth_required && await requestPasswordConfirmation()) ({ response, body } = await sendOnce());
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
  /** Times of day ("08:00") the automatic message goes out. Empty: as soon as an alert appears. */
  send_times?: string[];
}
export interface TeamsSendResponse { ok: boolean; message: string; sent?: number; settings: TeamsAlertSettings }

const TEAMS_ALERTS_URL = API_URL.replace(/records\/?$/, 'alerts/teams/');

export const fetchTeamsAlertSettings = () => sendPortalJson<TeamsAlertSettings>(TEAMS_ALERTS_URL);
/** Send only what changes. An empty `webhook_url` removes the saved link. */
export const saveTeamsAlertSettings = (changes: { is_enabled?: boolean; webhook_url?: string; minimum_level?: AlertLevel; send_times?: string }) =>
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
async function postPortalAction(url: string, remarks = ''): Promise<ActionResult> {
  try {
    const response = await fetch(url, {
      method: 'POST', credentials: 'same-origin', headers: { 'X-CSRFToken': VIEWER?.csrf || '', 'Content-Type': 'application/json' }, body: JSON.stringify({ remarks }),
    });
    const body = await response.json().catch(() => ({}));
    const succeeded = response.ok && body.success === true;
    return { ok: succeeded, message: body.message || body.error || (succeeded ? 'Done.' : `The portal returned ${response.status}.`) };
  } catch {
    return { ok: false, message: 'Could not reach the portal. Check your connection and try again.' };
  }
}

/** Finance only: sets the amount released for one approved trip. The remark is optional and says why the amount changed. */
export async function releaseAmount(cashierId: number, amountReleased: number, remarks = ''): Promise<ActionResult> {
  try {
    const response = await fetch(`/update_amount/${cashierId}/`, {
      method: 'POST', credentials: 'same-origin', headers: { 'X-CSRFToken': VIEWER?.csrf || '', 'Content-Type': 'application/json' },
      body: JSON.stringify({ amount_released: amountReleased, remarks }),
    });
    const body = await response.json().catch(() => ({}));
    const succeeded = response.ok && body.status === 'success';
    return { ok: succeeded, message: body.message || (succeeded ? 'Amount saved.' : `The portal returned ${response.status}.`) };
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
/** Remarks are optional when approving and required when rejecting; the portal refuses a rejection without a reason. */
export const approveBooking = (bookingId: number, remarks = '') => postPortalAction(`/${bookingId}/approve/`, remarks);
export const rejectBooking = (bookingId: number, remarks: string) => postPortalAction(`/${bookingId}/reject/`, remarks);

export interface PendingLeader { id: number; go_group_id: string | number | null; first_name: string; last_name: string; email: string }
export const fetchPendingLeaders = () =>
  getPortalJson<{ leaders: PendingLeader[]; stats: { total: number; approved: number; pending: number } }>('/leaders/api/list/');
export const approveLeader = (leaderId: number, remarks = '') => postPortalAction(`/leader/${leaderId}/approve/`, remarks);
export const rejectLeader = (leaderId: number, remarks: string) => postPortalAction(`/leader/${leaderId}/reject/`, remarks);

/* ---------- System Admin pages: Audit log, System health, Backups ---------- */

/** What every System Admin endpoint answers while the ops_reports tables are not migrated yet. */
export interface SetupNeeded { setup_needed: true; message: string }
export const needsSetup = (answer: unknown): answer is SetupNeeded => Boolean((answer as SetupNeeded | undefined)?.setup_needed);

export interface AuditEntry { id: number; when: string; who: string; action: string; record: string; old_value: Record<string, unknown> | null; new_value: Record<string, unknown> | null }
export interface AuditLogResponse { rows: AuditEntry[]; total: number; truncated: boolean }
export const fetchAuditLog = () => sendPortalJson<AuditLogResponse | SetupNeeded>(API_URL.replace(/records\/?$/, 'audit/'));

/** Sign-in analytics. `people` has one row per account; `latest` the newest tries, successful or not. */
export interface SignInPerson {
  id: number; name: string; email: string; role: string; campus: string; is_active: boolean; last_sign_in: string; device: string; browser: string; method: string;
  sign_ins_30_days: number; failed_30_days: number; last_failed: string;
  /** "Chrome 131" and "Android 14"; '' when nothing was recorded. */
  browser_detail: string; system_detail: string;
}
export interface SignInTry { id: number; when: string; email: string; succeeded: boolean; device: string; browser: string; address: string; method: string; browser_detail: string; system_detail: string }
export interface SignInDay { day: string; signed_in: number; failed: number }
export interface SignInShare { name: string; count: number }
export interface SignInGraph { daily: SignInDay[]; browsers: SignInShare[]; systems: SignInShare[]; devices: SignInShare[] }
export interface SignInAnalytics { people: SignInPerson[]; latest: SignInTry[]; graph?: SignInGraph; kept_days: number; recent_days: number; latest_limit: number }
export const fetchSignIns = () => sendPortalJson<SignInAnalytics | SetupNeeded>(API_URL.replace(/records\/?$/, 'sign-ins/'));

/** Tells the portal an Excel file was made in the browser, for the audit log. */
export const logExport = (fileName: string, rowCount: number) => sendPortalJson<{ ok: boolean }>(API_URL.replace(/records\/?$/, 'exports/log/'), { file: fileName, rows: rowCount });

export type HealthStatus = 'ok' | 'warn' | 'fail';
export interface HealthCheck { check: string; status: HealthStatus; last_run: string; detail: string }
export const fetchSystemHealth = () => sendPortalJson<{ checks: HealthCheck[] } | SetupNeeded>(API_URL.replace(/records\/?$/, 'health/'));
/** Opens every endpoint in the list now and answers with the whole health list. */
export const runEndpointChecks = () => sendPortalJson<{ checks: HealthCheck[]; message: string }>(API_URL.replace(/records\/?$/, 'health/endpoints/run/'), {});

/* ---------- Server logs: newest lines of the Apache error and access logs (read only) ---------- */
export type ServerLogName = 'error' | 'access';
export interface ServerLogResponse { log: ServerLogName; file: string; lines: string[]; updated: string; line_count: number; error: string }
export const fetchServerLog = (logName: ServerLogName) => sendPortalJson<ServerLogResponse>(`${API_URL.replace(/records\/?$/, 'server-logs/')}?log=${logName}&lines=200`);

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

/* ---------- Server settings (System Admin) ---------- */

export interface ServerSettingRow { key: string; label: string; help: string; kind: 'number' | 'text'; value: string; server_value: string; is_changed: boolean }
export interface BrevoKeyStatus { is_set: boolean; source: 'page' | 'server' | ''; ends_with: string }
export interface ServerSettings { can_change: boolean; brevo: BrevoKeyStatus | null; settings: ServerSettingRow[] }
const SERVER_SETTINGS_URL = API_URL.replace(/records\/?$/, 'server-settings/');
export const fetchServerSettings = () => sendPortalJson<ServerSettings>(SERVER_SETTINGS_URL);
export const saveServerSettings = (values: Record<string, string>) => sendPortalJson<ServerSettings>(SERVER_SETTINGS_URL, { values });
export const saveBrevoKey = (apiKey: string) => sendPortalJson<ServerSettings>(`${SERVER_SETTINGS_URL}brevo-key/`, { api_key: apiKey });
export const sendBrevoTestEmail = () => sendPortalJson<{ sent_to: string }>(`${SERVER_SETTINGS_URL}brevo-test/`, {});

/* ---------- User permissions matrix and Manage data (password re-confirmation applies) ---------- */

const API_ROOT = API_URL.replace(/records\/?$/, '');

export const confirmPassword = (password: string) => sendPortalJson<{ seconds_left: number }>(`${API_ROOT}reauth/`, { password });

export interface PermissionDefinition { code: string; label: string; group: string; is_system: boolean }
export interface MatrixCell { role: string; permission: string; allowed: boolean; default: boolean }
/** Account facts shown in the side panel of User permissions. Dates are text in portal time; '' means not recorded. */
export interface PersonDetails {
  first_name: string; last_name: string; role_name: string;
  is_active: boolean; is_active_leader: boolean; is_system_admin: boolean;
  go_group_id: number | null; date_joined: string; date_approved: string; last_sign_in: string;
  decision?: AccountDecision | null;
}
/** The latest approve or reject of a leader account; role is the role of the person who decided. */
export interface AccountDecision { decision: string; remarks: string; role: string; decided_by: string; decided_at: string }
export interface MatrixPerson {
  id: number; name: string; email: string; role: string; campus: string;
  details: PersonDetails;
  /** permission code -> true/false for this person only; a missing code follows the role. */
  changes: Record<string, boolean>;
  effective: Record<string, boolean>;
}
export interface PermissionMatrix { roles: { code: string; name: string }[]; permissions: PermissionDefinition[]; cells: MatrixCell[]; people: MatrixPerson[] }
export const fetchPermissionMatrix = () => sendPortalJson<PermissionMatrix>(`${API_ROOT}permissions/`);
/** Give either `role` or `user_id`. `allowed: null` on a person removes the personal change so they follow their role again. */
export const savePermission = (change: { role?: string; user_id?: number; permission: string; allowed: boolean | null }) =>
  sendPortalJson<{ ok: boolean }>(`${API_ROOT}permissions/`, change);

export interface ManageField { name: string; label: string; kind: string; required: boolean; choices: { value: string; label: string }[] }
export interface ManageRow { id: number; values: Record<string, unknown>; text: Record<string, string> }
/** What names a row in a window or a screen reader: the email of an account, else the first text field, else its number. */
export function rowNameOf(table: ManageTable, row: ManageRow): string {
  const emailText = row.text.email;
  if (emailText) return emailText;
  const firstField = table.fields.find(field => field.kind !== 'password' && row.text[field.name]);
  return firstField ? `${row.text[firstField.name]} (#${row.id})` : `#${row.id}`;
}

export interface ManageTable {
  key: string; label: string; fields: ManageField[]; rows: ManageRow[]; can_delete: boolean;
  /** False: rows are looked at and deleted only. */
  can_change?: boolean;
  /** Above 0 the portal sent only its newest rows; `total_rows` says how many match. */
  row_limit?: number; total_rows?: number;
  /** Cities only: origins no trip ever started from, and how many of them are hidden from the dropdowns. */
  unused_origins?: { count: number; hidden: number; all_hidden: boolean };
}
/** What deleting one row would also delete, and whether this person may delete it. */
export interface DeletePlan { label: string; related: { name: string; count: number }[]; related_total: number; can_delete: boolean; reason: string;
  /** Not empty for an account: its email, which must be typed before the delete. */
  confirm_text?: string }
export const fetchManageTables = () => sendPortalJson<{ tables: { key: string; label: string }[] }>(`${API_ROOT}manage/`);
export const fetchManageTable = (tableKey: string, searchText = '') =>
  sendPortalJson<ManageTable>(`${API_ROOT}manage/${tableKey}/${searchText ? `?search=${encodeURIComponent(searchText)}` : ''}`);
export const setUnusedOriginsHidden = (hidden: boolean) => sendPortalJson<{ ok: boolean; changed: number }>(`${API_ROOT}manage/cities/hide-unused/`, { hidden });
export const fetchDeletePlan = (tableKey: string, rowId: number) => sendPortalJson<DeletePlan>(`${API_ROOT}manage/${tableKey}/${rowId}/delete-preview/`);
export const createManageRow = (tableKey: string, values: Record<string, unknown>) => sendPortalJson<{ row: ManageRow }>(`${API_ROOT}manage/${tableKey}/`, values);
export const updateManageRow = (tableKey: string, rowId: number, values: Record<string, unknown>) =>
  sendPortalJson<{ row: ManageRow }>(`${API_ROOT}manage/${tableKey}/${rowId}/`, values, 'PATCH');
/** The portal checks the password on every delete, and that `confirmedRelated` is still the number of records that go with the row. */
export const deleteManageRow = (tableKey: string, rowId: number, password: string, confirmedRelated: number, confirmText = '') =>
  sendPortalJson<{ ok: boolean }>(`${API_ROOT}manage/${tableKey}/${rowId}/`, { password, confirmed_related: confirmedRelated, confirm_text: confirmText }, 'DELETE');

/* ---------- Notifications: alert feed, own email opt-in, live updates ---------- */

export interface AlertCategory { code: string; label: string }
export interface ServerAlert { id: string; category: string; campus: string; count: number; level: AlertLevel; title: string; detail: string; view: 'approvals' | 'issues'; key: string; when?: string }
export const fetchAlertFeed = () => sendPortalJson<{ alerts: ServerAlert[]; categories: AlertCategory[]; read_keys?: string[] }>(`${API_ROOT}alerts/feed/`);
/** Marks alerts as read for the signed-in person only. Answers every key they have marked lately. */
export const markAlertsRead = (keys: string[]) => sendPortalJson<{ read_keys: string[] }>(`${API_ROOT}alerts/read/`, { keys });

export interface NotificationPreferences {
  email: string; email_enabled: boolean; categories: string[]; campuses: string[]; minimum_level: AlertLevel;
  available_categories: AlertCategory[]; available_campuses: string[]; levels: { code: AlertLevel; label: string }[]; teams_channel_on: boolean;
}
export const fetchNotificationPreferences = () => sendPortalJson<Partial<NotificationPreferences>>(`${API_ROOT}notifications/`).then(completePreferences);
export const saveNotificationPreferences = (changes: Partial<Pick<NotificationPreferences, 'email_enabled' | 'categories' | 'campuses' | 'minimum_level'>>) =>
  sendPortalJson<Partial<NotificationPreferences>>(`${API_ROOT}notifications/`, changes).then(completePreferences);

export interface LiveUpdates { latest_trip_id: number; latest_trip_at: string; trips_today: number; pending_trips: number }
export interface ApiCheckPoint { at: string; status: HealthStatus; response_ms: number; detail: string }
export interface ApiCheckHistory { check: string; points: ApiCheckPoint[] }
export const fetchApiHistory = (seconds: number) => sendPortalJson<{ history: ApiCheckHistory[] }>(`${API_ROOT}system/api-history/?seconds=${seconds}`);

export const fetchLiveUpdates = () => sendPortalJson<LiveUpdates>(`${API_ROOT}updates/`);

/* ---------- Report an issue (any signed-in person) ---------- */

export interface ReportedIssue { id: number; subject: string; status: string; created_at: string; resolved_at: string }
export interface ReportedIssueList { issues: ReportedIssue[]; categories: string[] }
const REPORT_ISSUE_URL = `${API_ROOT}issues/report/`;
export const fetchReportedIssues = () => sendPortalJson<ReportedIssueList>(REPORT_ISSUE_URL);
export const reportIssue = (report: { category: string; subject: string; message: string; page: string }) => sendPortalJson<{ issue: ReportedIssue }>(REPORT_ISSUE_URL, report);

/** Weekly report email, sent through Brevo by the server (see ops_reports/report_email_views.py). */
export interface ReportEmailPayload {
  subject: string; html_body: string; text_body: string;
  to: string[]; cc: string[];
  /** The Ops Brief picture as base64 PNG, attached to the email. */
  ops_brief_png?: string; ops_brief_name?: string;
  /** The short summary picture shown inside the email body (the server hosts it, since Brevo cannot embed pictures). */
  summary_png?: string;
}
const REPORT_EMAIL_URL = API_URL.replace(/records\/?$/, 'report-email/send/');
export const sendReportEmail = (payload: ReportEmailPayload) => sendPortalJson<{ ok: boolean; message: string }>(REPORT_EMAIL_URL, payload);

/** Marks one trip completed when the typed code matches its voucher. */
export async function verifyVoucher(cashierId: number, voucherCode: string): Promise<ActionResult> {
  try {
    const response = await fetch(`/verify_voucher/${cashierId}/`, {
      method: 'POST', credentials: 'same-origin', headers: { 'X-CSRFToken': VIEWER?.csrf || '', 'Content-Type': 'application/json' },
      body: JSON.stringify({ voucher_code: voucherCode }),
    });
    const body = await response.json().catch(() => ({}));
    const succeeded = response.ok && body.status === 'success';
    return { ok: succeeded, message: body.message || (succeeded ? 'Voucher verified.' : `The portal returned ${response.status}.`) };
  } catch {
    return { ok: false, message: 'Could not reach the portal. Check your connection and try again.' };
  }
}
