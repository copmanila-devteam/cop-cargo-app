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
    version: '1.24.105', date: '2026-12-22', title: 'Server database records',
    changes: [
      "Keeps the two database records made on the live server, so the update installs cleanly. No screen changes.",
    ],
  },
  {
    version: '1.24.104', date: '2026-12-22', title: 'Phone pictures in the user guide',
    changes: [
      "User guide pictures are retaken from the current screens.",
      "On a phone, the Pastor, Cashier, Accountant, Admin and Management guides now show phone screens instead of computer screens.",
      "If you saved the guide for offline use, save it again.",
    ],
  },
  {
    version: '1.24.103', date: '2026-12-22', title: 'Why each step matters',
    changes: [
      "Every user guide step now says why it matters, with a short example.",
      "The user guide has a Questions tab for your role, with a search box. Sign-in help has Common questions.",
      "The guide greets you by name, with your role and campus. Guide wording matches the current screens. If you saved the guide for offline use, save it again.",
    ],
  },
  {
    version: '1.24.102', date: '2026-12-22', title: 'Report window closes after sending',
    changes: [
      "The Report an issue window now closes after the report is sent, and a short confirmation appears.",
      "The View and close buttons on pop-up notices show their labels again.",
    ],
  },
  {
    version: '1.24.101', date: '2026-12-22', title: 'Clearer sign-in buttons',
    changes: [
      "The sign-in page has one solid Sign in button, then Create account below it.",
      "Forgot password is now directly under the password box. Need help and Download app are links at the bottom.",
    ],
  },
  {
    version: '1.24.100', date: '2026-12-22', title: 'Simpler sign-in page',
    changes: [
      "The sign-in page no longer shows the What is new notice. The version number is now below the sign-in form.",
    ],
  },
  {
    version: '1.24.99', date: '2026-12-22', title: 'No data notice at the top',
    changes: [
      "The data source and freshness notice at the top of Operations Intelligence pages is removed.",
    ],
  },
  {
    version: '1.24.98', date: '2026-12-22', title: 'See all cards full screen on phones',
    changes: [
      "On phones, rows of cards such as Key figures show the first two, with a View all button that opens every card full screen.",
    ],
  },
  {
    version: '1.24.97', date: '2026-12-22', title: 'Accounting is view only',
    changes: [
      "Accounting can no longer verify or release vouchers, change amounts or add remarks. These stay with the Cashier.",
      "Accounting still sees every record, remark and report, and can still export.",
    ],
  },
  {
    version: '1.24.96', date: '2026-12-22', title: 'Drill-downs readable on phones',
    changes: [
      "On phones, opening a campus or service shows compact, indented cards, so the new entries are visible below the one you pressed.",
      "Where the subsidy went shows the share of each line again, and names in its trip list are no longer broken apart.",
      "The Expand button stays inside its card, and each card has its name as the title.",
      "Section headings no longer repeat the page title.",
      "Times, amounts, date ranges, the password box and the data notice line up and are no longer cut off.",
    ],
  },
  {
    version: '1.24.95', date: '2026-12-22', title: 'View buttons now read Expand',
    changes: [
      "Buttons that open a row in the side panel or window now read Expand, because it can hold actions as well as details.",
    ],
  },
  {
    version: '1.24.94', date: '2026-12-22', title: 'Approve is now Trips in the sidebar',
    changes: [
      "The sidebar item for Trip Approvals now reads Trips, so it is not confused with the Approvals page.",
    ],
  },
  {
    version: '1.24.93', date: '2026-12-22', title: 'Records page is now Approvals',
    changes: [
      "The Records page is now called Approvals in the sidebar and in its headings. Its tabs and address are unchanged.",
    ],
  },
  {
    version: '1.24.92', date: '2026-12-22', title: 'Readable service bars on phones',
    changes: [
      "On phones, the Leaders showing up bars run across the whole card, with the service and its count on one line.",
    ],
  },
  {
    version: '1.24.91', date: '2026-12-22', title: 'Verify vouchers in Operations Intelligence',
    changes: [
      "Finance and others allowed to release vouchers can verify a pending voucher from the record window, by typing the code the Leader presents.",
      "On phones, button text and page totals are smaller so they fit their boxes without breaking apart.",
    ],
  },
  {
    version: '1.24.90', date: '2026-12-22', title: 'One button style on phones',
    changes: [
      "On a phone, header buttons such as Export fill the width and read in full, for every role.",
      "Record tabs sit in two even columns, the Total card is tinted as one card, and the rows per page box is smaller.",
    ],
  },
  {
    version: '1.24.89', date: '2026-12-22', title: 'Phone menu lines and People cards',
    changes: [
      "On a phone, the menu shows a line between icons and a stronger line between sections.",
      "On a phone, the View button and the Action label in People and Manage data read normally.",
      "The People search box stays inside its card.",
    ],
  },
  {
    version: '1.24.88', date: '2026-12-22', title: 'Week columns, menu and spacing',
    changes: [
      "Full screen graphs and photos in Operations Intelligence show with their proper style again.",
      "The Last 3 weeks cards show the WoW change in its own column.",
      "The menu item of the open page is green with white text, and cards have more room inside.",
    ],
  },
  {
    version: '1.24.87', date: '2026-12-22', title: 'Full screen viewer',
    changes: [
      "Graphs have a Full screen button, and photos open full screen when pressed.",
      "In full screen you can drag and zoom. Press View only to lock the picture in place.",
    ],
  },
  {
    version: '1.24.86', date: '2026-12-22', title: 'Voucher code hidden from verifiers',
    changes: [
      "People who can verify vouchers no longer see the code until the trip is verified. They type the code that the Leader presents.",
    ],
  },
  {
    version: '1.24.85', date: '2026-12-22', title: 'Pastor export',
    changes: [
      "For a Pastor, the Export buttons in Operations Intelligence download the Pastor Excel sheet, with the System, Pastor, Cashier and Accounting remarks.",
      "The name of that Excel file shows the calendar week, such as CW50.",
    ],
  },
  {
    version: '1.24.84', date: '2026-12-22', title: 'Phone screens',
    changes: [
      "On a phone, tables in Operations Intelligence show one card per row, and figure cards stack, so nothing sits off the side.",
      "Cards, buttons and boxes have more room and larger text on a phone.",
      "Entry details, filters, the Cashier desk title and long email addresses stay inside the screen.",
      "The Accounting page loads again. The security setting added in 1.24.67 had left it empty.",
    ],
  },
  {
    version: '1.24.83', date: '2026-12-22', title: 'Sideways scrolling boxes',
    changes: [
      "In Operations Intelligence, a box with content wider than the screen can be scrolled sideways.",
    ],
  },
  {
    version: '1.24.82', date: '2026-12-22', title: 'Filter boxes stay inside their cards',
    changes: [
      "Search and filter boxes no longer run past their cards on narrow screens.",
    ],
  },
  {
    version: '1.24.81', date: '2026-12-22', title: 'Cashier desk phone cards',
    changes: [
      "On a phone the Cashier desk shows each record as one card with every column and its buttons.",
    ],
  },
  {
    version: '1.24.80', date: '2026-12-22', title: 'Pastor with Cashier work',
    changes: [
      "A Pastor who was given voucher releases sees the amounts in the records and can adjust them.",
    ],
  },
  {
    version: '1.24.79', date: '2026-12-22', title: 'Export follows the selected period',
    changes: [
      "The Pastor Export in Operations Intelligence covers the selected week, month or dates. The old view still exports by week.",
    ],
  },
  {
    version: '1.24.78', date: '2026-12-22', title: 'Green menu hover',
    changes: [
      "Menu items turn green with white text when the pointer is over them.",
    ],
  },
  {
    version: '1.24.77', date: '2026-12-22', title: 'One View, sidebar details',
    changes: [
      "Trip Approvals shows one View button; pressing a row opens the same details.",
      "Viewing a record opens a sidebar on a computer and a pop-up window on a phone.",
    ],
  },
  {
    version: '1.24.76', date: '2026-12-22', title: 'Campus limits on actions',
    changes: [
      "Approvals, rejections, amounts, vouchers, passenger details and the leader export are limited to your own campus.",
      "Only people who release vouchers can change the remarks of a trip.",
    ],
  },
  {
    version: '1.24.75', date: '2026-12-22', title: 'Own contact details for added people',
    changes: [
      "People added on an invite sign-up can each give their own mobile number and email. Both are optional.",
    ],
  },
  {
    version: '1.24.74', date: '2026-12-22', title: 'Member invite toast',
    changes: [
      "Leaders see a toast when a member invite has been sent to them.",
    ],
  },
  {
    version: '1.24.73', date: '2026-12-22', title: 'Brevo key and test email',
    changes: [
      "The Brevo email key can be changed on the Settings page. It is saved encrypted and never shown again.",
      "A Send test email button reports whether Brevo accepted it.",
    ],
  },
  {
    version: '1.24.72', date: '2026-12-22', title: 'Server settings on the Settings page',
    changes: [
      "The System Admin can change the check and backup timers, the email sender and the IT request form address, without a restart.",
      "Keys, passwords, hosts and server folders stay in the .env file.",
      "Needs the database update (migrate) when deployed.",
    ],
  },
  {
    version: '1.24.71', date: '2026-12-22', title: 'Easier to maintain code',
    changes: [
      "Short names in older parts of the code are spelled out. Nothing changes on screen.",
    ],
  },
  {
    version: '1.24.70', date: '2026-12-22', title: 'View button and phone cards on every table',
    changes: [
      "Operations Intelligence tables now look like Manage data: text on the left and a View button in the last column.",
      "On a phone each row of these tables is a card with the View button on the right. Sorting by column header is on the computer view.",
    ],
  },
  {
    version: '1.24.69', date: '2026-12-22', title: 'API checks on a timer with history',
    changes: [
      "System health checks the five APIs every 30 seconds and keeps the results for 24 hours.",
      "A history strip shows the recent checks of each API with the response time. Choose 30 seconds, 1 minute, 5 minutes or off.",
      "Needs the database update (migrate) when deployed.",
    ],
  },
  {
    version: '1.24.68', date: '2026-12-22', title: 'Pop-up notices for approvals, alerts and issues',
    changes: [
      "Operations Intelligence shows a pop-up when a booking or a leader account starts waiting for approval, when an issue is reported and when an address stops answering.",
      "The pop-up has a View button and follows the Notify me choices of each person. The list is checked every 30 seconds.",
    ],
  },
  {
    version: '1.24.67', date: '2026-12-22', title: 'Stronger browser protection',
    changes: [
      "Pages now tell the browser which websites they may load from, and that the camera, microphone and location are not used",
    ],
  },
  {
    version: '1.24.66', date: '2026-12-21', title: 'System health checks the APIs',
    changes: [
      "System health asks five APIs as a Leader, a Pastor and a Cashier: campuses, schedules, pending approvals, leader accounts and approved bookings.",
      "Each shows JSON OK, not this account, or error, with the response time.",
    ],
  },
  {
    version: '1.24.65', date: '2026-12-21', title: 'New invite sign-ups are shown to the Leader',
    changes: [
      "CarGO Members in the Leader menu shows how many new sign-ups are waiting, on every page, without reloading.",
      "The Trip page shows a notice with a link to review them.",
    ],
  },
  {
    version: '1.24.64', date: '2026-12-22', title: 'Easier to use on tablets and older phones',
    changes: [
      "Operations Intelligence now opens on older phones such as Android 5 and 6, once the phone's Chrome has updated at least to version 61",
      "Every touch screen, tablets included, gets buttons and menu items big enough for a finger",
      "The narrow side menu shows a short word under each icon",
      "On a phone, a record or its details open full screen instead of in a side panel",
      "No text on these pages is smaller than 12px",
    ],
  },
  {
    version: '1.24.63', date: '2026-12-22', title: 'One style for every Operations Intelligence page',
    changes: [
      "Operations Intelligence: every page now has the same button, field, label and table heading style, with larger buttons on phones",
      "Release notes no longer stretch far past the edge of the screen",
      "A voucher code is accepted in capital or small letters, and Trip History shows it exactly as issued",
      "User guide: the three steps for the old Accounting page were removed. Use Operations Intelligence",
    ],
  },
  {
    version: '1.24.62', date: '2026-12-22', title: 'The user guide shows only your own steps',
    changes: [
      "The user guide now needs you to sign in and shows only the steps for your own role. Other roles' steps and pictures are no longer shown.",
      "Signing in and getting help moved to the sign-in page: Need help signing in?, then Show me how to use CarGO. The guide has a Back to CarGO button.",
      "The guide has a new address, cop-cargo.com/user-guide/. The old address opens the new one.",
      "Signing out also erases a guide saved for offline use, so the next person on the same phone does not see it.",
      "Each guide step now has numbered instructions beside a new picture, with a zoom icon on the picture. There are 81 steps for all roles together.",
    ],
  },
  {
    version: '1.24.61', date: '2026-12-21', title: 'Same heading, search box and filter field sizes on every page',
    changes: [
      "Records, Trip Approvals and Account approvals use the same heading size as every other page",
      "Search boxes and table filters share one corner radius, padding and text weight",
    ],
  },
  {
    version: '1.24.60', date: '2026-12-21', title: 'Finance can change an amount with a remark, exports without usernames',
    changes: [
      "Finance: an Amount button in the Records drawer changes the amount released for an approved trip whose voucher is not verified, with an optional remark that says why",
      "Only people allowed to release vouchers can change an amount, and the server now checks it",
      "Excel exports show the remark text only, without the name or email of who wrote it",
    ],
  },
  {
    version: '1.24.59', date: '2026-12-21', title: 'View button on the right in Manage data and User permissions',
    changes: [
      "The View button is now in the last column, on the right, and text in these tables is left-aligned",
      "The first column (the email of an account) is bold so each row is easy to name",
      "On a phone each row is a card with its name on the left and the View button on the right",
    ],
  },
  {
    version: '1.24.58', date: '2026-12-21', title: 'Manage data: one View button, an Action column, rows named by email',
    changes: [
      "Manage data rows had two View buttons; there is now one, under its own Action heading",
      "A row window and its View button now name the row by its email (user accounts) instead of a number",
    ],
  },
  {
    version: '1.24.57', date: '2026-12-21', title: 'User guide with pictures for every role',
    changes: [
      "User guide with a picture and caption for each step, for Everyone, Pastor, Finance, Leader, Accountant, Admin and Management",
      "Open it from the User guide link at the bottom of each page or from Need help signing in",
      "Pictures are small WebP files; Save guide for offline use keeps them on the phone",
    ],
  },
  {
    version: '1.24.56', date: '2026-12-21', title: 'Static user guide with captions, saved for offline use',
    changes: [
      "Static user guide page: pick a role, press Show on a step to see its picture and caption",
      "Save the guide for offline use with one tap",
    ],
  },
  {
    version: '1.24.55', date: '2026-12-21', title: 'Clearer names in the code (no change for users)',
    changes: [
      "Clearer names inside the code: no change to what the app does or shows",
    ],
  },
  {
    version: '1.24.54', date: '2026-12-21', title: 'Endpoint health check',
    changes: [
      "System Admin: CarGO now opens a list of web addresses every 5 minutes and records whether each one answered and how fast.",
      "System health shows one row for each address. Check endpoints now opens them all at once.",
      "Manage data has a new list, Endpoint checks, to add, change, switch off or delete addresses. It starts with the CarGO sign-in page and the app manifest.",
      "An address that does not answer raises an urgent alert, which follows your alert settings for email and Teams.",
    ],
  },
  {
    version: '1.24.53', date: '2026-12-21', title: 'Hide origins that were never used',
    changes: [
      "Manage data, Cities: a new checkbox hides every origin that no trip ever started from. They leave the dropdowns in one step.",
      "Untick it to show them again. Origins used in at least one trip are never touched.",
      "A single origin is still hidden or shown from its own View window, with Hidden from dropdowns.",
    ],
  },
  {
    version: '1.24.52', date: '2026-12-21', title: 'View first, Edit and Delete inside',
    changes: [
      "User permissions and Manage data: the View button is now the first thing in each row, so it is reached without scrolling sideways.",
      "Manage data: Change and Delete left the rows. View opens the row in a window, where you change it or press Delete.",
      "User permissions: the side panel of a person has Edit account details and Delete account. Deleting still asks for the email and your password.",
      "Lists that cannot be changed, such as Trips and bookings, open in the same window to look at or delete.",
    ],
  },
  {
    version: '1.24.51', date: '2026-12-21', title: 'Edit member mobile number and email',
    changes: [
      "CarGO Members: each member has an Edit button. It opens a small window to change the mobile number and email. Both stay optional.",
      "You can only change members on your own list.",
      "System Admin: the audit log records that a member's contact details changed, without the number or the address.",
    ],
  },
  {
    version: '1.24.50', date: '2026-12-21', title: 'Reworded remarks in the audit log',
    changes: [
      "System Admin: the audit log now records when a remark on a trip is reworded, with the wording before and after.",
      "Saving the same wording again adds no entry.",
    ],
  },
  {
    version: '1.24.49', date: '2026-12-21', title: 'Enter password button on locked pages',
    changes: [
      "User permissions and Manage data: when the password window is closed without confirming, the page now shows an Enter password button. Before, the page had to be reloaded.",
      "When a page fails to load for another reason, the same place shows a Try again button.",
    ],
  },
  {
    version: '1.24.48', date: '2026-12-21', title: 'Report an issue without a description',
    changes: [
      "Report an issue: What happened is now optional. A short title is enough to send a report.",
      "This helps people who find it hard to describe the problem in more words. The page and the picture still go with the report.",
    ],
  },
  {
    version: '1.24.47', date: '2026-12-21', title: 'Teams alert send times',
    changes: [
      "System Admin: Alerts, Teams settings has a new box, Send times. Write times like 08:00, 12:00, 17:00 and the automatic Teams message goes out at those times only.",
      "Leave the box empty to keep posting as soon as an alert appears. The Send to Teams button still posts at once.",
      "Only alerts not yet posted are sent at each time. A time with nothing new posts nothing.",
    ],
  },
  {
    version: '1.24.46', date: '2026-12-21', title: 'Screenshot folder setting and screenshots in backups',
    changes: [
      "System Admin: the folder for the pictures sent with Report an issue is now a plain path. Set ISSUE_SCREENSHOT_ROOT in the .env file to move it; without it the folder stays where it was.",
      "Every database backup now saves those pictures too, in a file named screenshots.<kind>.<date-time>.zip beside the backup.",
      "Restoring a backup puts its pictures back. Pictures added after that backup are kept.",
      "Old hourly backups are removed together with their pictures file.",
    ],
  },
  {
    version: '1.24.45', date: '2026-12-21', title: 'Type the email to delete an account',
    changes: [
      "System Admin: deleting an account now shows a warning and asks you to type the account's email, then your password. The Delete button stays off until the email matches.",
      "The warning lists every record that goes with the account, such as its trips. To keep them, untick Active instead.",
      "The portal checks the typed email again before anything is deleted.",
    ],
  },
  {
    version: '1.24.44', date: '2026-12-21', title: 'Edit accounts and fares on their own pages',
    changes: [
      "System Admin: User permissions, Edit account details now opens the form right there. Name, role, campus, Go Group ID and the active switches are changed without leaving the page.",
      "Fare matrix: people who may edit fares get an Edit button on each fare of their own campus. Fares of another campus say Other campus.",
      "Adding and deleting fares stays in Manage data. The button on Fare matrix now says Add or delete fares.",
    ],
  },
  {
    version: '1.24.43', date: '2026-12-21', title: 'Leader account decision reason in Remarks',
    changes: [
      "The reason typed when approving or rejecting a leader account now shows in Remarks. It is filed under the role of the person who was signed in, for example Pastor Remarks.",
      "System Admin: User permissions, a leader's Account details show the decision, the remark, who decided and when.",
      "Pastor: Leader accounts has a Remarks column. It shows the earlier decision when an account comes back for approval.",
    ],
  },
  {
    version: '1.24.42', date: '2026-12-21', title: 'Finer audit log',
    changes: [
      "System Admin: the audit log now records the password reset email itself (who it went to and whether it was sent). The reset link is never stored.",
      "Trips: one entry for each member put on a trip, each photo uploaded and each remark written. A new trip entry now also shows the origin, vehicle and service.",
      "Accounts: a new account (sign-up or made by an administrator) and every sign-out are recorded.",
    ],
  },
  {
    version: '1.24.41', date: '2026-12-21', title: 'CarGO opens without internet',
    changes: [
      "The CarGO app now opens without an internet connection. Pages you opened before are shown again from a copy kept on your device.",
      "A dark bar at the bottom tells you when there is no connection. The page may be out of date, and changes cannot be saved until you are back online.",
      "Signing out erases the kept pages from the device, so the next person on the same phone does not see them.",
      "Download the CarGO app: on Android and on computers with Chrome or Edge, one press opens the install window on any page of the site.",
    ],
  },
  {
    version: '1.24.40', date: '2026-12-21', title: 'Simpler sign-in page',
    changes: [
      "Sign-in page: Login and Create Account are now side by side.",
      "Below them: Download the CarGO app, then Need help signing in. All buttons share one size and shape.",
      "Forgot password and Report an issue moved inside Need help signing in. The guide has a new choice: Something else is wrong (Report an issue).",
    ],
  },
  {
    version: '1.24.39', date: '2026-12-21', title: 'Member mobile number and email are kept',
    changes: [
      "CarGO Members and the Add Members window on the Trip page: the mobile number and email you type are now saved with the member. Both stay optional.",
      "CarGO Members list: new Mobile and Email columns.",
      "Approving an invite sign-up copies the person's mobile number and email to the member. Members approved before this update get theirs filled in.",
    ],
  },
  {
    version: '1.24.38', date: '2026-12-21', title: 'Download the CarGO app',
    changes: [
      "CarGO can be installed as an app on phones and computers. It opens from its own icon, without the browser bar.",
      "Sign-in page: a Download the CarGO app button, below the sign-in form. On Android and on computers with Chrome or Edge it opens the install window.",
      "On iPhone and iPad the button shows the Add to Home Screen steps, because Safari has no install window.",
      "With no internet connection the app shows a No internet connection page with Try again. It never keeps copies of your pages or data.",
    ],
  },
  {
    version: '1.24.37', date: '2026-12-21', title: 'Hide dropdown choices from Manage data',
    changes: [
      "Manage data: campuses, cities (origins), vehicles, service schedules, special events and subsidy types have a Hidden from dropdowns tick box.",
      "A hidden choice is left out of the Trip page dropdowns and of Create an Account. It stays in the database, in old trips and in the reports.",
      "A hidden special event is not shown on the Service Schedule and is not recorded on new trips.",
      "Needs the database update (migrate) when deployed.",
    ],
  },
  {
    version: '1.24.36', date: '2026-12-21', title: 'Leader page icons and the sign-up Campus field fixed',
    changes: [
      "Leaders: the Trip Details, CarGO Members and group leader icons on the Trip page are drawn whole. They were cut off at the edge.",
      "Leaders side menu: Trip shows a bus, CarGO Members shows people and Trip History shows a clock. Trip and Trip History used to share the same picture.",
      "Create an Account: the Campus field is as wide as the others, its label matches, and it glows until a campus is chosen.",
    ],
  },
  {
    version: '1.24.35', date: '2026-12-21', title: 'Upcoming Special Events show on the Service Schedule',
    changes: [
      "Trip page: a Special Event later this week now shows on the Service Schedule before its day, for example Special Event: Worthy Candlelight Communion on the Thursday services. Before, an event showed only on the day itself.",
      "Each service is matched to the event running on the date it next falls on, for that campus or for every campus.",
    ],
  },
  {
    version: '1.24.34', date: '2026-12-21', title: 'Invite and add members without leaving the Trip page',
    changes: [
      "Trip page: Invite Members opens your invite link right on the page, with Copy link, Share link on phones, and a QR code you can save.",
      "Trip page: Add Members opens a short form for a new member. They are saved to your list and selected for this trip, so the trip you are filling in is kept.",
      "The Add Members window has the same fields as the CarGO Members page, closes only with Cancel or the X, and keeps what you typed until the member is saved.",
      "Trip page: the members list is headed Select Members Who Will Join.",
      "Trip page: required fields carry a red star, a note explains it, and Plate Number no longer says Optional.",
      "Trip page: required fields glow softly until they are filled. Pressing Complete Entry with something missing scrolls to the first missing field, including Origin.",
    ],
  },
  {
    version: '1.24.33', date: '2026-12-21', title: 'Report an issue for Leaders and Sign in again on the no-access page',
    changes: [
      "Leaders: the button at the top of every page is now called Report an issue. It was Report a problem.",
      "The sign-in page help and the report window use the same name.",
      "No access page (error 403): a new Sign in again button signs you out and opens the sign-in page, so you can try another account. You come back to the same page after signing in.",
      "Removed old files that were never used: copies of page scripts, styles and the logo under cashier/static, and menu bar styles left over from before the side menu.",
      "Trip page: every dropdown now has the same arrow, shows its hint in grey until you choose, and Campus, Service, Subsidy and Vehicle look the same as Origin.",
      "Trip page: the members list is headed Select Members Who Will Join an Upcoming Service, and counts how many are selected.",
      "Leaders: Report an issue sits at the top right of every page.",
    ],
  },
  {
    version: '1.24.32', date: '2026-12-21', title: 'Row details panel, solid combo boxes, campus on sign-up',
    changes: [
      "Operations Intelligence: every table now keeps a few columns in the row. Press a row, or View, to see all of its details in a panel at the side, or in a pop-up window on a phone.",
      "Sign-ins: the row shows name, role and campus; last sign-in, device, browser, system, method and counts are in the panel.",
      "Combo boxes show the chosen value as solid text, also while the list is open. Type over it to filter.",
      "Create an Account asks for your campus, glows on required fields, and shows Login here in bold.",
    ],
  },
  {
    version: '1.24.31', date: '2026-12-21', title: 'Server logs page for the System Admin',
    changes: [
      "System Admin: a new Server logs page shows the newest 200 lines of the Apache error log or access log on the server.",
      "The page refreshes by itself every 10 seconds while it is open, and has a Refresh now button.",
      "The page only reads the log files. It saves nothing to the database.",
    ],
  },
  {
    version: '1.24.30', date: '2026-12-21', title: 'Menu button moved to the right, and one way to ask for help',
    changes: [
      "Original Pastor, Cashier and Accounting pages: the Menu button now sits at the right end of the header, where Logout used to be. Before, it sat next to Refresh.",
      "The Menu list opens under the button, lined up with its right edge.",
      "One way to ask for help for each person. Leaders report an issue inside CarGO. Pastors, Cashiers, Accounting and other staff raise a ticket to IT.",
      "Original Pastor, Cashier and Accounting pages: the Menu has one item, Raise a Ticket to IT, in place of Report an issue and Report a problem.",
      "Operations Intelligence: the menu and footer link is named Raise a Ticket to IT. It opens the same IT request form as before.",
      "Need help signing in: Pastors, Cashiers and staff are shown Raise a Ticket to IT only.",
    ],
  },
  {
    version: '1.24.29', date: '2026-12-21', title: 'Clearer approval wording, one Menu button, and your account on the small side menu',
    changes: [
      "Trip Approvals now says Trip approved successfully. Account approvals says Leader account approved successfully. Before, both said Cashier entry approved successfully.",
      "The windows that ask before a decision are named Trip approval, Trip rejection, Leader approval and Leader rejection.",
      "Leader approvals is renamed Account approvals in Operations Intelligence, to match the original Pastor pages.",
      "Original Pastor, Cashier and Accounting pages: View reports, Report an issue, Report a problem and Log out are now inside one Menu button, which also shows who is signed in. Refresh stays outside.",
      "Operations Intelligence side menu: when it shows icons only, press your initials to see your name, role and email, and to log out.",
      "Operations Intelligence side menu: long names now wrap onto the next line in smaller letters.",
    ],
  },
  {
    version: '1.24.28', date: '2026-12-21', title: 'Browser and system versions on Sign-ins, with graphs',
    changes: [
      "Sign-ins: the Browser column now shows the version, such as Chrome 131, and a new System column shows the system and its version, such as Android 14.",
      "Sign-ins: a new graph shows the sign-ins and the failed tries for each of the last 30 days. Show the numbers opens the same figures as a table.",
      "Sign-ins: three new lists show which browsers, systems and devices people signed in with.",
      "Windows 10 and Windows 11 show as Windows 10 or 11, because browsers describe both the same way.",
    ],
  },
  {
    version: '1.24.27', date: '2026-12-21', title: 'People and their details inside User permissions',
    changes: [
      "User permissions: the page now lists every account under People, with a search for name, email, role or campus.",
      "User permissions: press View on a person to open a panel on the right with their account details and their own permission matrix. Expand makes the panel wide. Close, Escape or a click outside closes it.",
      "The panel shows first and last name, email, role, campus, whether the account is active, Go Group ID, the date joined, the date approved and the last sign-in.",
      "Edit this account in Manage data opens the User accounts list, where names, roles and campuses are changed.",
    ],
  },
  {
    version: '1.24.26', date: '2026-12-21', title: 'Recommendations cover every campus',
    changes: [
      "Recommended for you: every campus with enough history now gets its own forecast. Before, only the two biggest campuses did.",
      "Recommended for you: a new All campuses forecast adds the campus forecasts up, so the whole picture shows first when no campus is picked.",
      "Recommended for you: picking a campus in the filter shows only the cards for that campus, plus the cards that are about no single campus.",
      "Small-group advice now shows for every campus it applies to, not only the first one.",
    ],
  },
  {
    version: '1.24.25', date: '2026-12-21', title: 'Live board shows when it is checking for new trips',
    changes: [
      "Live board: a thin bar under the title now moves while the portal is asked for new trips, and the line below it says Checking for new trips or when it last checked.",
      "The trips already on screen stay where they are during the check.",
    ],
  },
  {
    version: '1.24.24', date: '2026-12-21', title: 'Audit log records bookings, members, invite sign-ups, emails and exports',
    changes: [
      "System Admin: the audit log now also records a Leader booking a trip, a voucher being made, members added to and removed from a Leader's list, sign-ups through an invite link and the Leader's decision on them.",
      "It records every notification email: who it went to, its subject and whether it was sent. The text of the email is not stored.",
      "It records every file downloaded from the portal, such as the Excel reports and backups, and every export made in Operations Intelligence, with who made it.",
      "Voucher codes are never written to the audit log.",
    ],
  },
  {
    version: '1.24.23', date: '2026-12-21', title: 'Need help signing in? A short guide on the sign-in page',
    changes: [
      "The sign-in page has a new link: Need help signing in? It asks one question and gives the steps for you: forgot password, Leader who cannot sign in, Pastor, Cashier or staff who cannot sign in, or no account yet.",
      "Leaders are pointed to Report a problem. Pastors, Cashiers and staff are pointed to Raise a Ticket to IT, with Report a problem as a second way.",
      "Members without an account are told they do not need one and to ask their Leader for the invite link.",
    ],
  },
  {
    version: '1.24.22', date: '2026-12-21', title: 'Switch between the Pastor view and the Cashier view',
    changes: [
      "A person who serves as both Pastor and Cashier can now switch between the two views. A Switch to Pastor view or Switch to Cashier view button is at the top of the original pages, and both views are in the Operations Intelligence menu.",
      "System Admin: to give someone the second view, open User permissions, find the person, and tick Approve and reject bookings (for a Cashier) or Verify and release vouchers (for a Pastor) under This person. Tick Approve and reject leader accounts as well if the Cashier should also approve new leaders.",
      "Nothing changes for people with one role: they see no new button.",
    ],
  },
  {
    version: '1.24.21', date: '2026-12-21', title: 'Sign-ins page: last sign-in, device, browser and method for every account',
    changes: [
      "System Admin: a new Sign-ins page in Operations Intelligence shows, for every account, the last sign-in, the device (phone, tablet or computer), the browser, the sign-in method, and the sign-ins and failed tries of the last 30 days.",
      "The same page lists the newest 100 sign-in tries with the email typed and the address, so a locked-out person or an address guessing passwords is easy to spot.",
      "Sign-in records are kept for one year and then deleted by themselves.",
      "A problem report sent while signed in now also says how and on what device the person signed in.",
    ],
  },
  {
    version: '1.24.20', date: '2026-12-21', title: 'Sign up several people at once, and see sign-ups arrive live',
    changes: [
      "Invite link: one sign-up can now carry family or friends. Press Add another person on the form; they share your mobile number and email. Up to nine other people at a time.",
      "If one of them cannot be accepted, the form says which person and why, and nobody is sent until it is fixed.",
      "Leaders: people who sign up through your invite link now appear under Pending invitees by themselves, within 20 seconds, with a short notice. You no longer reload the page.",
    ],
  },
  {
    version: '1.24.19', date: '2026-12-21', title: 'Tick your saved members straight into a trip',
    changes: [
      "Leaders: your saved members are now listed in the CarGO Members card of the Trip page, all unticked. Tick who is riding and they are added to the trip; the Members Count follows.",
      "Untick a member, or press the bin beside their name, to take them out of the trip.",
      "The card has two buttons: Invite Members opens your invite link and QR code, and Add Members opens the page where you add a new member.",
      "With more than ten members a search box appears above the list.",
      "The menu item Manage Members is renamed CarGO Members.",
    ],
  },
  {
    version: '1.24.18', date: '2026-12-21', title: "Report a problem without signing in, and on the pages of every role",
    changes: [
      "Cannot sign in? The sign-in page now has a Report a problem button. Give your email, your COP ID or Go Group ID, or your first and last name, and say what happened.",
      "Pastor, Cashier and Accounting pages have the Report a problem button too, with the picture of the page.",
      "System Admin: a report from the sign-in page shows who the person says they are, whether an account fits and its state, the browser, the address, and the sign-in tries for that email in the last 24 hours.",
      "To stop misuse, one connection can send five reports an hour from the sign-in page, and the form gives the same answer whether or not an account exists.",
    ],
  },
  {
    version: '1.24.17', date: '2026-12-21', title: 'Pastor and Cashier pages fit a phone',
    changes: [
      "Pastor, Cashier and Accounting pages now fit a phone. Each row of a table shows as a card, with the column name on the left and the value on the right, so nothing is cut off or shrunk.",
      "The buttons in those cards, the search box and the page buttons are large enough to tap with a thumb.",
      "The page header buttons wrap onto their own lines on a phone, and Logout no longer runs off the edge of the Cashier page.",
      "Cashier / Pastor records in Operations Intelligence show as cards on a phone too, including Trip Approvals and Leader approvals.",
      "Nothing changes on a computer screen.",
    ],
  },
  {
    version: '1.24.16', date: '2026-12-21', title: 'Leaders get the collapsible side menu',
    changes: [
      "Leaders: the menu is now on the left side of every page, like in Operations Intelligence. It replaces the top bar and the three-line menu button.",
      "The arrow at the top collapses the menu to icons only, or expands it with the page names. A computer remembers your choice.",
      "On a phone the menu is a narrow column of icons, so the page keeps its width. Expanding it lays the full menu over the page; tap outside to close it.",
      "Report a problem stays at the top of every page.",
    ],
  },
  {
    version: '1.24.15', date: '2026-12-21', title: 'System Admin can delete any record, with a password confirmation',
    changes: [
      "System Admin: Manage data has a new list, Trips and bookings, where a trip can be deleted. It shows the newest 1,000 and can search every trip by number, date, leader or campus.",
      "System Admin: user accounts and rows that other records use can now be deleted. The window lists everything that would be deleted with it, such as a leader's trips and vouchers, before you confirm.",
      "Every delete in Manage data now asks for your password, each time. Five wrong passwords lock deleting for 15 minutes.",
      "You cannot delete your own account or the last System Admin account. Other roles keep the old rule: they cannot delete accounts or rows in use.",
      "Each delete is written to the audit log with what was deleted with it.",
    ],
  },
  {
    version: '1.24.14', date: '2026-12-21', title: 'Approve and Reject ask for Remarks',
    changes: [
      "Approve and Reject now show a confirmation with a Remarks box, on the Pastor pages and in Operations Intelligence.",
      "Remarks are optional when you approve. When you reject you must write the reason.",
      "For a trip, what you write is saved as your remark on that trip, so it shows in the Remarks window and in the exports. For a leader account it is kept in the audit log.",
      "The Approve and Reject buttons inside the details window now ask for confirmation too. Before, they acted at once.",
    ],
  },
  {
    version: '1.24.13', date: '2026-12-21', title: 'Report a problem from any Leader page, with a screenshot',
    changes: [
      "Leaders: a Report a problem button is now at the top of every page. On a phone it is the round ? beside the menu.",
      "Pressing it takes a picture of the page you are on and opens a short form. You can untick the picture before sending.",
      "The report goes to the System Admin under your name, with your campus, the page, your browser and when you last signed in.",
      "System Admin: the Issues page shows the page, the browser and the screenshot of each report. Only issue managers and the person who sent it can open the picture.",
    ],
  },
  {
    version: '1.24.12', date: '2026-12-21', title: 'Logo in the QR code, date and time on alerts, and no more spinner',
    changes: [
      "The invite QR code now has the CarGO logo in the middle. It scans the same way.",
      "Every alert on the Alerts page shows a date and time: the latest booking, sign-up or report behind it, or when the records were checked.",
      "The round spinner is gone. Pastor pages, the trip form and Operations Intelligence show the CarGO logo and the words Your data is on the way while they load.",
    ],
  },
  {
    version: '1.24.11', date: '2026-12-21', title: 'Share your invite link with a QR code',
    changes: [
      "Leaders: under your invite link on the Members page there are now buttons to Copy link, Share link (on phones) and Show QR code.",
      "Your members can point their phone camera at the QR code to open your invite link. Show full screen makes it large enough to scan from across a room.",
      "Save picture downloads the QR code so you can post it in your group chat or print it.",
      "The QR code always matches the link in the box. If you generate a new link, the old code stops working and a new one is drawn.",
    ],
  },
  {
    version: '1.24.10', date: '2026-12-21', title: 'Alerts badge counts unread only, and a failing page no longer blanks the screen',
    changes: [
      "The red number on the Alerts menu item now counts only the alerts you have not read, and it matches the Unread count on the Alerts page.",
      "If one page of Operations Intelligence cannot be shown, you now see a short message with a Reload button. The menu and the other pages keep working instead of the whole screen going blank.",
      "The Notify me settings on the Alerts page no longer break the page when the portal sends an incomplete answer.",
    ],
  },
  {
    version: '1.24.9', date: '2026-12-21', title: 'Mark alerts as read',
    changes: [
      "Each alert on the Alerts page has a Mark as read button, and there is a Mark all as read button at the top.",
      "The page opens on Unread. Choose All to see the alerts you already read.",
      "Read marks are yours alone and follow you to another device. An alert shows as new again when its numbers change or on the next day.",
      "Alerts were already limited to your role and campus, and the choices below the list still decide which ones reach your email and for which campuses.",
    ],
  },
  {
    version: '1.24.8', date: '2026-12-21', title: 'A sidebar you can collapse to icons, on computers and phones',
    changes: [
      "The arrow at the top of the sidebar collapses it to icons only, or expands it again with labels. Your choice is remembered on that computer.",
      "On a phone the sidebar is a narrow column of icons, so the report gets the width. Expanding it lays the full menu over the page. This replaces the three-line menu button.",
      "Hold the pointer over an icon to see the name of its page.",
    ],
  },
  {
    version: '1.24.7', date: '2026-12-20', title: 'Export weeks follow the calendar week, and Cashiers can read the Fare matrix',
    changes: [
      "Approval history and its Excel export now use calendar weeks, Monday to Sunday. Week 51 is the same CW 51 you see in the Period filter. Before, weeks ran Wednesday to Tuesday.",
      "The week list shows the dates of each week and opens on the current week. Years with 53 calendar weeks list Week 53.",
      "An export made for a week number before this update covers different days than the same week number now.",
      "Cashiers can open the Fare matrix to read it.",
    ],
  },
  {
    version: '1.24.6', date: '2026-12-20', title: 'Trip History is easier to read',
    changes: [
      "Trip History now shows Arrival Time (the date, then the time), Origin, Service Schedule, Voucher and a View button.",
      "Voucher shows the voucher code once the cashier has released it, and Unreleased until then.",
      "View opens the Trip Confirmation page for that trip.",
      "On a phone, each trip is a card with one fact per line.",
    ],
  },
  {
    version: '1.24.5', date: '2026-12-20', title: 'Fare matrix for Accounting, leader names on Trip Approvals and export weeks with dates',
    changes: [
      "Accounting and Operations can open the Fare matrix to read it. Only people allowed to edit fares see the Edit button.",
      "Trip Approvals shows the leader who booked each waiting trip, per campus, with a mark that the Pastor has not approved it yet.",
      "The Pastor export opens on the current week, and every week in the list shows its dates. Export weeks run Wednesday to Tuesday.",
    ],
  },
  {
    version: '1.24.4', date: '2026-12-20', title: 'Shared permissions show up, and the Live board shows today',
    changes: [
      "A permission given to one person in User permissions now shows in that person's pages. A Pastor given voucher release gets the Cashier desk tab, and a Cashier given approvals gets the Trip Approvals, Leader approvals and Approval history tabs.",
      "The Live board always shows today. Before, it showed the latest day that had trips, which could be last week.",
      "The Live board has a card for each campus. Select a card to see only that campus.",
      "The Service roster offers every day of the current week, also a day with no trips yet.",
    ],
  },
  {
    version: '1.24.3', date: '2026-12-20', title: 'Readable buttons, matching text boxes and searchable dropdowns',
    changes: [
      'Green link buttons such as View reports showed green text on a green background. The text is white again.',
      'Text boxes, dropdowns and text areas share one border, corner and focus colour on every page.',
      'A dropdown with more than 10 choices can be searched: type a few letters, then pick with the mouse or the arrow keys and Enter.',
      'Dropdowns with 10 choices or fewer are unchanged.',
    ],
  },
  {
    version: '1.24.2', date: '2026-12-20', title: 'Audit log names the person, and exports list remarks by owner',
    changes: [
      'The audit log now names the person who made each change. Before, many entries said System.',
      'Excel exports have one remarks column per owner: System, Pastor, Cashier and Accounting. Each role remark ends with who wrote it.',
      'Older entries stay as they were recorded.',
    ],
  },
  {
    version: '1.24.1', date: '2026-12-20', title: 'Clearer labels, a page for restricted access and in-app issue reports for Leaders',
    changes: [
      'Fields you may leave blank now say (Optional).',
      'COP ID no longer has to be 6 digits.',
      'The sign-in page shows what is new in the latest update.',
      'The password reset page explains that a link is sent only when the email is registered.',
      'Opening a page your account may not use now shows a clear "no access" page.',
      'The maintenance page uses the CarGO green and white, and shows when the portal is expected back.',
      'Leaders report a problem inside CarGO. Other roles still use the IT request form.',
      'Pending approvals is now called Trip Approvals.',
      'The loading screen says "Your data is on the way".',
    ],
  },
  {
    version: '1.24.0', date: '2026-12-20', title: 'Animated CarGO logo for the opening and loading screens',
    changes: [
      'The CarGO logo now plays a short animation when you first open the portal in your browser.',
      'On every other page, the logo keeps moving while the page loads and while the next page is on its way.',
      'The reports pages show the same logo while they start.',
      'Phones and computers set to reduce motion show the logo without movement.',
    ],
  },
  {
    version: '1.23.1', date: '2026-12-17', title: 'Automated checks before each update',
    changes: [
      'Buttons, fonts and colours now look the same on every page, including the maintenance page.',
      'The CarGO logo now shows as the icon on the browser tab.',
      'User permissions now shows a loading spinner until the page is ready, instead of other content.',
      'Each role\'s pages can now be opened and checked automatically before an update goes live. Nothing changes in how the portal works.',
    ],
  },
  {
    version: '1.23.0', date: '2026-12-15', title: 'Trip saved screen, clearer form errors and recipients typed per email',
    changes: [
      'After Complete Entry, the trip form shows a Trip saved screen with the reference number and the trip details. It stays until you choose Book another trip.',
      'The Trip saved screen opens Trip History and reminds the leader to present the confirmation to the Campus Pastor.',
      'Trip History lists every trip, including those still waiting for approval. Click a trip to open its confirmation with the status, approvers and voucher. The voucher shows once the Campus Pastor and the cashier have both approved.',
      'Complete Entry is always available. If something is missing, the page scrolls to the first gap and marks each missing field in red with a message.',
      'When a trip cannot be saved, a red banner shows the actual error and stays on screen. Copy details for IT support copies it for escalation.',
      'Cashier, accountant and approval pages show errors in a banner that stays, with details to copy for IT support, instead of a pop-up.',
      'Weekly report email: To and Cc start empty and are typed for every send. Addresses are no longer remembered.',
    ],
  },
  {
    version: '1.22.0', date: '2026-12-15', title: 'Weekly report email with the Ops Brief, sent with Brevo; Live board as a table',
    changes: [
      'The weekly report email shows a summary picture of the week in its body and attaches the full Ops Brief as a PNG.',
      'The full Ops Brief covers the headline, weekly tiles, service days, the last 12 weeks against the usual week, money and late trips by campus, special events and the decisions.',
      'Decisions are drawn from the data and the outlook models; they are no longer typed by hand.',
      'Edit email lets you change the text before sending. Copy email and Open in mail app were removed: send with Brevo instead.',
      'Emails show buttons instead of links, in CarGo green. Each button opens the sign-in page first, then the filtered page.',
      'Send with Brevo is shown only to people with the "Send the weekly report email" permission.',
      'The Live board lists vehicles in a table, newest first. Click a row to open that leader\'s records.',
      'Report an issue now opens the IT request form, from the sidebar, the footer and the Issues page.',
      'Every button in the weekly email opens the page already filtered: the week, unpaid trips, late check-ins, pending approvals, and the records behind each decision.',
      'Classic Cashier, Accounting and Pastor pages show View reports, Release notes and Report an issue as buttons beside Refresh.',
      'The Cashier desk tab shows the classic cashier page again instead of the reports.',
      'Clicks drill down to what you clicked: Live board and roster rows open that leader on that day, arrival cards open the roster for that day and service, campus chips open pending approvals for that campus, Payment rate and Unreleased gap open the paid and unpaid records.',
      'Alerts and cards open the same dates they count: pending approvals open every waiting booking (for that campus when the alert names one), arrivals and late arrivals open that day, weekly alerts open that week, and model findings open their date range.',
      'Pages opened from a click show a Showing card at the top: what was clicked, how many records and how much was released, with Back and Clear filter. On Records, Pending approvals and the Service roster.',
      'Campus performance drills down in place: click a campus to see its services, a service to see its leaders, and a leader to open their records.',
      'Every drop-down is now a searchable box: click to see the options, or type to filter them (the list updates a second after you stop typing). Arrow keys, Enter and Escape work as before.',
      'The reports open on the previous calendar week until the current week has a booking. The current week is always in the period list.',
      'The sidebar title shows your role (for example Cashier Operations Intelligence); Management keeps Operations Intelligence.',
      'The weekly email\'s week list shows only weeks with trips and opens on the current week, or the last week with trips.',
    ],
  },
  {
    version: '1.21.0', date: '2026-12-15', title: 'User permissions, Manage data, fine-grained alerts and hourly backups',
    changes: [
      'Everyone except Leaders now lands on the reports. Pastors and Cashiers keep a link to their classic page, and the classic pages link back to View reports.',
      'Settings & permissions is now User permissions: a role matrix, with changes for single people, decides who approves bookings and accounts, verifies vouchers, edits fares, reads the audit log and manages backups.',
      'New Manage data page replaces most of the Django admin site: accounts, fares (only for your own campus), campuses, cities, vehicles, services, events and subsidies. It asks for your password again, then stays open for 15 minutes.',
      'Alerts can be filtered by type and campus. You can choose to get alerts by email, by type, campus and level. The Teams channel receives the same alerts.',
      'The Live Board checks the portal every 30 seconds and shows a New badge and a message when a trip or a booking arrives.',
      'Every list in Operations Intelligence shows the latest entry first.',
      'The database is backed up automatically every hour (the last 72 hourly backups are kept).',
      'Report an issue: anyone can send a report to the System Admin from the footer or the sidebar. Reports arrive on the Issues page.',
      'The footer shows the version and links to Release notes on every page.',
      'Run python manage.py migrate once for this release.',
    ],
  },
  {
    version: '1.20.0', date: '2026-12-13', title: 'Clearer password pages and a readable audit log',
    changes: [
      'The password reset pages use the standard Bootstrap form style and no longer load files from outside sites.',
      'Reset emails are limited to 3 per address and 20 per network each hour.',
      'The audit log shows names, trips and fares in words instead of ID numbers.',
      'No database update is needed for this release.',
    ],
  },
  {
    version: '1.19.1', date: '2026-12-13', title: 'Reports open on the current calendar week',
    changes: [
      'Reports now open on the current calendar week (Monday to Sunday), even before it has approved records. The figures show zero until bookings are approved.',
      'The current week is now listed in the period selectors. Earlier weeks can still be picked as before.',
      'No database update is needed for this release.',
    ],
  },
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
