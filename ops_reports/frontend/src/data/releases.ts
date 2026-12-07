/**
 * Release notes, written from the portal's Git commit history (all branches), oldest commit 16 Oct 2026.
 * Newest version first. `date` is the day the changes were applied (commit date), YYYY-MM-DD.
 *
 * To add a release: copy the first entry, bump the version (minor for features, patch for fixes)
 * and describe each change in plain words for the people using the portal.
 */
import type { RoleKey } from '../lib/roles';

export interface Release {
  version: string;
  date: string;
  title: string;
  changes: string[];
  /** Who the release matters to. Leave out for everyone. Leaders do not use Operations Intelligence. */
  audience?: RoleKey[];
}

export const RELEASES: Release[] = [
  {
    version: '1.19.0', date: '2026-12-07', title: 'No Portal menu for Accounting, and an All option for Rows per page',
    changes: [
      'The Accounting account no longer has a Portal group in the sidebar, no Approval Pages page and no Open the Accountant dashboard button. It works from the Workspace pages, Reconcile and Subsidy payouts.',
      'Every Rows per page list now has an All option that shows every row on one page.',
      'No database update is needed for this release.',
    ],
  },
  {
    version: '1.18.1', date: '2026-12-07', title: 'Approval history and the other embedded portal pages open again',
    changes: [
      'The Approval history, Pending approvals, Leader approvals and Cashier desk tabs showed a blank grey box with a blocked sign. The site was refusing to show its own pages inside the dashboard. It now allows this, for pages of the same site only.',
    ],
  },
  {
    version: '1.18.0', date: '2026-12-07', title: 'The weekly management email now explains the week',
    audience: ['admin'],
    changes: [
      'The Management email has a new "What this means" section: a one-line verdict against the usual week, what caused the change (more or fewer trips, members per trip, or amount released per member), the campuses that moved most, the trend over the last weeks, unpaid and late patterns, and a likely range for next week.',
      'Every sentence is worked out from the booking records by fixed rules. Nothing is sent to an outside service, and it can be switched off with the new "Interpretation" checkbox before copying the email.',
      'No database update is needed for this release.',
    ],
  },
  {
    version: '1.17.0', date: '2026-12-07', title: 'Maintenance mode switch in Settings & permissions',
    audience: ['admin'],
    changes: [
      'The System Admin can now switch maintenance mode on or off, and set the message and expected time, from Settings & permissions. It still works from the Django admin page too.',
      'Switching it is recorded in the Audit log. Other admins can see the state but cannot change it, so nobody locks themselves out.',
      'No database update is needed for this release.',
    ],
  },
  {
    version: '1.16.0', date: '2026-12-07', title: 'Audit log, System health and Backups are live',
    audience: ['admin'],
    changes: [
      'Audit log now records approvals, rejections, released and subsidy amounts, remarks, fare changes and account role changes, with the person, the old value and the new value.',
      'System health checks the database, pending database updates, the latest backup, failed sign-ins in the last 24 hours, disk space and maintenance mode.',
      'Backups lists every backup on the server. Back up now takes a copy at once. Restore replaces the live database with a chosen backup after you type its file name, and takes a safety backup first.',
      'Sign-ins (successful and failed) are now recorded for System health.',
      'No new database update is needed if migration ops_reports 0001 is already applied. Entries appear from the moment this release is live.',
    ],
  },
  {
    version: '1.15.0', date: '2026-12-07', title: 'Unfinished pages hidden',
    changes: [
      'Audit log, System health and Backups are hidden from the menu and cannot be opened until their server side is built, so the "Not live yet" notes no longer appear anywhere.',
      'No database update is needed for this release.',
    ],
  },
  {
    version: '1.14.0', date: '2026-12-07', title: 'One consistent layout across the report pages',
    changes: [
      'Pending approvals, Approval Pages, Management email and Release notes now use the same page layout and spacing as Alerts, Fares, Reconcile and the other pages.',
      'Removed the "Not live yet" notes from Alerts, Fares, Live board and Reconcile. Those pages already work with the data we have, so the notes only listed optional extras.',
      'Audit log, System health and Backups still show what they need from the server, because they have no data yet.',
      'No database update is needed for this release.',
    ],
  },
  {
    version: '1.13.0', date: '2026-12-07', title: 'Alerts can be sent to Microsoft Teams',
    audience: ['admin'],
    changes: [
      'The System Admin can now paste a Microsoft Teams webhook link on the Alerts page (Workflows or Incoming Webhook) and send the alerts to a Teams channel.',
      'Choose which alerts go to Teams: everything, needs attention and urgent, or urgent only. A "Send test message" button checks the link works before any real alert is posted.',
      'The link is kept private: the page only shows where it points, only Teams addresses are accepted, and only the System Admin can see or change it. The same setting is also on the Django admin page "Teams alert setting".',
      'The page shows when alerts were last sent and, if Teams refused a message, the reason.',
      'Needs a database update: run the migration ops_reports 0003 (python manage.py migrate) before using it.',
    ],
  },
  {
    version: '1.12.0', date: '2026-12-07', title: 'Export for the Pastor in Operations Intelligence',
    audience: ['pastor', 'management', 'admin'],
    changes: [
      'The Pastor dashboard Records tab now has the same Week choice and Export button as the Approval history page. It downloads the same Excel file, with your campus bookings that have been approved for the chosen week.',
    ],
  },
  {
    version: '1.11.0', date: '2026-12-07', title: 'Pastor and Cashier open on their own records',
    audience: ['pastor', 'cashier', 'management', 'admin'],
    changes: [
      'Pastor and Cashier now open on their own records instead of the overview. The overview is one click away, and "Open the old view" takes you to the original portal page.',
      'The Pastor dashboard has tabs for Records, Pending approvals, Leader approvals and Approval history, with Approve and Reject in the same layout as the records. The Cashier dashboard has Records and the Cashier desk.',
      'Pastors and Cashiers now see their assigned campus where their role used to show (sidebar, title and records heading).',
      'Pending approvals and leader accounts now show only your own campus. The server limits them, so another campus cannot be requested.',
      'Reconcile now has the same View and Remarks buttons as the records. Remarks opens the side panel with the Pastor, Cashier, Accounting and System remarks, and the count includes all of them.',
      'On phones the menu folds into a hamburger button so the page starts near the top of the screen.',
      'Removed the portal shortcut buttons from the overview, the record panel and Reconcile.',
    ],
  },
  {
    version: '1.10.0', date: '2026-12-07', title: 'Faster loading and the weekly report on the dashboard',
    changes: [
      'Reports now open much faster: the server keeps the loaded trip data for a minute and refreshes it immediately whenever a trip, passenger, voucher, remark or photo is saved or deleted.',
      'Each page shows the data from your last visit straight away while the latest data loads in the background. This copy lasts only for the open tab, leaves out photos and passenger details, and is removed when you sign out.',
      'Operations Admin overview now carries the weekly report (disbursed vs usual week, 3-week table, late check-ins, unpaid trips, special events cost and insights), and the Management Email uses the same numbers.',
      'The sidebar is now grouped: PORTAL (Pastor, Cashier and Accounting pages, with a Classic view link to the old portal pages), WORKSPACE (the report pages) and JUST FOR YOU (extra pages), with Data definitions and Release notes at the bottom.',
      'Issues page is now live for Operations Admin and System Admin: log an issue, assign it, move it from open to in progress to resolved, and keep a message thread. Issues are also in the Django admin.',
      'Management email now follows the weekly report template: summary, year-to-date breakdown, 3-week table with notes, week-on-week table with campus rows, insights, model findings, numbered decisions drafted from the data, and the dashboard link.',
      'Trips now show seats offered, seat use, voucher code and the completed flag; trips without a voucher are flagged for checking.',
    ],
  },
  {
    version: '1.9.1', date: '2026-12-04', title: 'Maintenance mode',
    audience: ['admin', 'management'],
    changes: [
      'New maintenance mode with middleware: enables a 503 page for non-staff users during deployments or incidents.',
      'Staff and superusers bypass maintenance mode; admin panel, static files, and health checks remain accessible.',
      'Management command to toggle maintenance mode: `python manage.py maintenance --enable/--disable/--status`.',
    ],
  },
  {
    version: '1.9.0', date: '2026-12-03', title: 'Operations Intelligence and security hardening',
    changes: [
      'Operations Intelligence reports: live overview, campus, payout, leader, vehicle and Cashier dashboard with WoW/MoM indicators and Excel export.',
      'Admin and Management roles with full campus visibility, Settings & Permissions, and Management Email builder.',
      'Model-based recommendations on the Overview: unusual weeks, next-week attendance forecast, and slots most likely to end unpaid (26-week history).',
      'Management email includes model-based outlook for the latest complete week with an opt-out toggle.',
      'Skeleton loading on reports and Accountant Dashboard; "Operations Reports" button on Accountant Dashboard.',
      'Security: fixed PII leak in "Add another person" flow with async token regeneration.',
      'Reduced scikit-learn forecast window from 8 to 3 weeks for better accuracy.',
      'Go Group invite links: reusable per-leader links with regeneration, expiry, and leader approval gate.',
    ],
  },
  {
    version: '1.8.0', date: '2026-12-01', title: 'Booking approvals and recommendations',
    changes: [
      'Booking approvals tile on the overview and the Cashier dashboard, showing approved, pending and rejected bookings and the approval rate.',
      'Click-to-sort headings on the campus, pivot and user tables.',
      'Model-based recommendations on the overview: unusual weeks, next-week attendance, and slots most likely to end unpaid. They are computed on the portal server from the last 26 weeks and show only when there is enough history.',
      'The management email can include the same model-based outlook for the latest complete week, with a switch to leave it out.',
    ],
  },
  {
    version: '1.7.0', date: '2026-11-30', title: 'Operations Intelligence',
    changes: [
      'New Operations Intelligence reports: overview, campus, payout, leader and vehicle reports and the Cashier dashboard, read live from the portal.',
      'Week-on-week and month-on-month indicators, drill-down from year to month to week, and Excel export with up to 3 weeks of comparisons.',
      'New Admin and Management account types that open the reports on sign-in, see every campus and have a Log out button.',
      'Settings & permissions (Admin only) lists the real portal accounts.',
      'Management email page (Admin only) builds the weekly report email from live data.',
      'Skeleton loading on the reports and the Accountant Dashboard; "Operations Reports" button on the Accountant Dashboard.',
    ],
  },
  {
    version: '1.6.0', date: '2026-10-30', title: 'Go Group invite links',
    audience: ['admin', 'management'],
    changes: [
      'Each leader gets one reusable invite link and can regenerate it to switch off an old one. Links only work for active, approved leaders and can expire.',
      'Sign-ups through a link wait for the leader’s approval before they count toward the group’s members.',
      'New invite sign-up, thank-you and expired-link pages, and a reworked attendees page.',
      'Admin: more search fields on Leader Attendees.',
    ],
  },
  {
    version: '1.5.0', date: '2026-10-25', title: 'Service schedule and data tools',
    audience: ['admin', 'management', 'cashier'],
    changes: [
      'Special Events merged into the Service Schedule field; the separate Type of Event or Service was removed and Vehicle Type moved.',
      'Fixed how the event schedule is shown.',
      'The Remarks dialog now closes after saving and shows a confirmation.',
      'Cargo list loader, SQLite/Postgres copy scripts and a README for moving data.',
    ],
  },
  {
    version: '1.4.1', date: '2026-10-24', title: 'Event dropdown improvements',
    audience: ['admin'],
    changes: [
      'Events can be prioritised, and the Event dropdown filters and highlights the relevant event.',
    ],
  },
  {
    version: '1.4.0', date: '2026-10-23', title: 'Leader Portal updates',
    audience: ['admin'],
    changes: [
      'Leaders choose the Event or Service in the Leader Portal.',
      'Removed the vehicle capacity limit in the Leader Portal.',
      'Major update to the CarGo booking form.',
    ],
  },
  {
    version: '1.3.0', date: '2026-10-22', title: 'Approvals, security and the cashier list',
    audience: ['admin', 'pastor', 'cashier'],
    changes: [
      'Booking approvals locked down, and the service schedule day is now checked.',
      'Data feeds can no longer be opened in the browser address bar, and data access was tightened.',
      'Pastor and Cashier dialogs added; new entries now refresh properly.',
      'Merged Bro Cedric’s changes to the Accountant Dashboard, Pastor approvals, booking form and cashier pages.',
      'Cashier list: filter between the current and all campuses, with the export form and campus filter side by side.',
      'Empty values removed from Vehicle Type; fixed the Account page link and a typo in the Campus dropdown.',
    ],
  },
  {
    version: '1.2.1', date: '2026-10-21', title: 'Accounting refinements',
    audience: ['admin', 'management', 'accounting'],
    changes: [
      'Campus filters on the Accounting account, with clearer headers and labels.',
      'Default backup data for authorised routes.',
    ],
  },
  {
    version: '1.2.0', date: '2026-10-19', title: 'Accountant dashboard',
    audience: ['admin', 'management', 'accounting'],
    changes: [
      'First version of the Accountant user and dashboard, with remarks.',
      'Events now belong to a campus; Special Service removed from the campus list.',
      'Updated Event or Service dropdown, and optional event details.',
      'Fixed the Accounting export link and sign-in redirection.',
    ],
  },
  {
    version: '1.1.0', date: '2026-10-17', title: 'Events, remarks and accounting',
    changes: [
      'New Accounting user.',
      'Events added and linked to cashier records, with a first Events form.',
      'Remarks list and authorised routes, manageable in the admin.',
      'Finer search in the Fare Matrix admin; updated requirements.',
    ],
  },
  {
    version: '1.0.0', date: '2026-10-16', title: 'First release',
    changes: [
      'CarGo portal set up with its pages and libraries.',
      'People who are not signed in are sent to the login page.',
      'Cashier table actions split into separate buttons.',
    ],
  },
];
