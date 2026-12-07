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
