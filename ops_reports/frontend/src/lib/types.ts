/** One cashier record as the API (or the .xlsx import) delivers it. */
export interface ApiRecord {
  cashier_id?: number;     // the portal record, needed to release an amount
  leader_name: string;     // "" when blank → shown as "(No name)"
  origin: string;          // e.g. "Main (Pasay)"
  campus: string;          // without the leading "Campus ", e.g. "Main"
  service_day: string;     // e.g. "Sunday"
  service_time: string;    // e.g. "10:00 AM"
  arrived_at: string;      // local time, "YYYY-MM-DDTHH:MM"
  vehicle_type: string;
  members: number;
  subsidy_amount: number;
  amount_released: number;
  remarks: string;
  /** Absolute URLs of proof-of-attendance photos from the portal. Missing in old uploads. */
  images?: string[];
  /** Passengers on the record, from the portal. */
  passengers?: Passenger[];
  plate_num?: string;
  subsidy_type?: string;
  role_remarks?: RoleRemarks;
  /** Special event name; blank for a regular service. Missing in old uploads. */
  event?: string;
  /** Seats offered by the vehicle on this booking. */
  capacity?: number;
  /** Voucher code on the trip. */
  voucher?: string;
  /** The portal's own trip-completed flag (not proof of payment). */
  completed?: boolean;
}

/** A booking that has not been approved: waiting for a decision, or rejected. No personal data. */
export interface ApprovalItem {
  date: string;          // "YYYY-MM-DD"
  campus: string;
  service_day: string;
  service_time: string;
  status: 'pending' | 'rejected';
  /** Leader who booked. Missing in data saved before release 1.24.5. */
  leader?: string;
}

export interface ApiResponse {
  exported_at: string;     // ISO date the data was produced, e.g. "2026-11-16"
  records: ApiRecord[];
  /** Pending and rejected bookings in the same range (approved ones are in `records`). */
  approvals?: ApprovalItem[];
  /** Who is signed in (sent by the portal API). can_settings = may open Settings & permissions (Admin only). */
  viewer?: { email: string; name?: string; type: string; role: string; can_settings: boolean; permissions?: string[]; campus?: string; csrf?: string; logout_url?: string; it_request_form_url?: string;
    /** The original Pastor and Cashier pages this person may open. Two entries: they can switch between them. */
    role_views?: { key: string; label: string; url: string }[] };
}

/** A remark left on a record in the portal. */
export interface RoleRemark { text: string; by: string; at: string }
/** PTR = Pastor, FI = Cashier (Finance), ACNT = Accounting. */
export interface RoleRemarks { PTR: RoleRemark | null; FI: RoleRemark | null; ACNT: RoleRemark | null }

export interface Passenger { name: string; cop_id: number | null }

/** Normalised record used by every report. */
export interface Trip {
  id: number;
  cashierId: number;        // 0 when the source has no portal id (an uploaded export)
  driverName: string;
  origin: string;
  campus: string;
  serviceDay: string;
  serviceTime: string;
  serviceCode: string;      // "Sun 10:00 AM"
  timestamp: string;       // "YYYY-MM-DDTHH:MM"
  date: string;     // "YYYY-MM-DD"
  dayOfWeek: number;      // 0 = Monday
  weekStart: string;       // Monday of the week, "YYYY-MM-DD"
  weekOfMonth: number;     // 0-based week of month (days 1–7 = 0)
  monthIndex: number;      // 0-based month
  vehicle: string;
  memberCount: number;
  subsidyAmount: number;
  releasedAmount: number;
  remarks: string;
  lateMinutes: number | null; // minutes from "LATE - N mins" remark
  images: string[];    // proof-of-attendance photo URLs
  passengers: Passenger[];
  plate: string;
  subsidyType: string;
  roleRemarks: RoleRemarks;
  eventName: string;        // '' for a regular service
  isSpecialEvent: boolean;
  seatsOffered: number;
  voucherCode: string;
  isCompleted: boolean;
}

/** A pending or rejected booking, shaped so it can be filtered by period, campus and service like a Trip. */
export interface ApprovalRow {
  date: string; weekStart: string; monthIndex: number;
  campus: string; serviceCode: string;
  status: 'pending' | 'rejected';
  /** Leader who booked, "" when unknown. */
  leader: string;
}

export type Flag = 'paid' | 'zero' | 'over' | 'late' | 'small' | 'short' | 'absent' | 'partial' | 'notclaimed' | 'lateunpaid' | 'novoucher';

export interface RecordFilter {
  leader?: string;
  campus?: string;
  vehicle?: string;
  service?: string;
  flag?: Flag;
}

export interface DateRange { d0: string; d1: string }

/** 'all' | 'm<monthIndex>' | 'w<YYYY-MM-DD monday>' */
export type Period = string;

export type UnpaidRule = 'short' | 'zero';

export type View =
  | 'overview' | 'approvals' | 'campuses' | 'payouts' | 'leaders' | 'vehicles'
  | 'records' | 'settings' | 'definitions' | 'releases' | 'email'
  | 'alerts' | 'reconcile' | 'roster' | 'liveboard' | 'issues' | 'fares' | 'audit' | 'health' | 'signins' | 'backups' | 'manage' | 'reportissue' | 'serverlogs';

export const VIEWS: View[] = ['overview', 'approvals', 'campuses', 'payouts', 'leaders', 'vehicles', 'records', 'settings', 'definitions', 'releases', 'email',
  'alerts', 'reconcile', 'roster', 'liveboard', 'issues', 'fares', 'audit', 'health', 'signins', 'backups', 'manage', 'reportissue', 'serverlogs'];

export interface Agg {
  trips: number; att: number; requested: number; released: number;
  paidN: number; unpaidN: number; unpaidAmt: number; late: number; small: number; leaders: number;
  /** Disbursed split: reimbursed = released; notClaimed = late + absent + partial shortfall against 50% of the fare (see agg). */
  /** Released trips with no voucher code saved, and what was released on them. */
  voucherGaps: number; voucherGapAmt: number;
  reimbursed: number; notClaimed: number; notClaimedLate: number; notClaimedShort: number; notClaimedAbsent: number; notClaimedPartial: number;
}

/** One model-based recommendation from /api/insights/. */
export interface Insight {
  id: string;
  kind: 'anomaly' | 'forecast' | 'rightsize' | 'risk' | 'noshow' | 'allocation' | 'membership' | 'quality';
  severity: 'high' | 'medium' | 'info';
  title: string;
  detail: string;
  action: { label: string; view: View; filter?: RecordFilter; range?: DateRange };
  /** Forecast numbers, so each role's card can word them for its own job. */
  data?: { campus: string; expected: number; low: number; high: number; last: number; avg_group: number; bookings: number; trend: 'rising' | 'falling' | 'steady'; model?: string; vehicles?: { type: string; count: number }[] };
}
export interface InsightsResponse { available: boolean; reason?: string; insights: Insight[]; notes: string[]; weeks?: number; records?: number; last_week?: string }
