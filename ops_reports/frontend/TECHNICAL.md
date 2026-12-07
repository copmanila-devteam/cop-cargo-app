# CarGo Operations Reports — Technical Document

| | |
|---|---|
| **Owner** | COP IT (Frances Emmanuel Callado) |
| **Status** | Prototype live on claude.ai; React port in this repository |
| **Last updated** | 17 Nov 2026 |
| **Live prototype** | "CarGo Operations Reports" artifact (claude.ai, shared with the organization) |
| **Source system** | CarGo portal, `https://cop-cargo.com` (Django) |

---

## 1. Purpose

CarGo Operations Reports gives operations, finance and campus leads drill-down reporting on CarGo campus transport: trips, attendees, leaders, subsidy requested vs released, and vehicle bookings. Every figure opens the cashier records behind it.

There are two implementations:

| | Prototype (claude.ai artifact) | React app (this repository) |
|---|---|---|
| Runs | claude.ai, as a single HTML page | Served by Django at `/reports/` |
| Data | A copy of the cashier export, embedded in the page | Live, from `GET /api/cashier-records/` using the portal session |
| Refresh | Scheduled task, Fri/Sat/Sun 11:31 PM (Asia/Manila) | Every page load, plus a **Refresh** button |
| Sign-in | claude.ai organization sharing | CarGo portal sign-in (Django session) |
| Excel export | `downloads` capability (viewer confirms) | Browser download |

The React app is the target. Once it is wired into Django, the scheduled sync described in §5 is no longer needed.

---

## 2. Data source

### 2.1 Cashier export (used by the prototype)

The portal's accounting page, `/accounting/`, produces `Cashier Report <start> - <end>.xlsx` when its Export form is submitted.

- The form is a `POST /accounting/` with `start_date` and `end_date` (`YYYY-MM-DD`) plus a CSRF token.
- **Submitting without dates returns HTTP 500.** Always send both dates.
- The export covers every campus **only when an accounting account is signed in**. A cashier account is redirected to `/` (the Cashier Dashboard), which exports only that cashier's campus.

Columns, in order (the import checks this exact layout):

| # | Column | Example | Notes |
|---|---|---|---|
| 1 | Leader Name | Kristina Balibalita | Blank → shown as "(No name)" |
| 2 | Origin | Main (Pasay) | Pick-up area |
| 3 | Campus | Campus Main | The "Campus " prefix is stripped |
| 4 | Service Schedule | Campus Main \| Sunday \| 03:00 PM | Split on `\|` into day and time |
| 5 | Date & Time Arrived | November 08, 2026 03:47 PM | Parsed as Asia/Manila local time |
| 6 | Vehicle Type | Jeep | |
| 7 | Number of Members | 20 | Attendees |
| 8 | Subsidy Amount | 200 | "Requested" |
| 9 | Amount Released | 850 | "Paid". Independent of column 8 |
| 10 | Remarks | (LATE - 62 mins) | `LATE - N mins` is parsed into a late flag |

### 2.2 Portal JSON feeds (discovered, not yet used)

The accounting dashboard (Vue/Quasar) loads its data from two same-origin endpoints. Both need the `X-Requested-With: XMLHttpRequest` header and a signed-in accounting session.

| Endpoint | Returns |
|---|---|
| `GET /accounting/` | `{status, count, data[]}`. One row per trip: id, leader, campus, date_time_arrived, service_schedule, vehicle, subsidy_amount, amount_released, completed, is_late, image_count, voucher, remarks |
| `GET /accounting/{id}/details/` | `{status, data}`, which adds `images[] {url, uploaded_at}`, `plate_num`, `subsidy_type`, `users[]` (passengers: first, middle and last name, cop_id), `role_remarks {PTR, FI, ACNT}` (Pastor, Cashier, Accounting: description, user_name, timestamp), `start_location`, `rejected` |

These feeds carry every field the View and Remarks panels show as "Not in this export". The React app's API contract (§4.2) should be built from the same queryset.

---

## 3. Data model and metrics

### 3.1 Normalised record (`Trip`, `src/lib/types.ts`)

Derived fields: `svc` ("Sun 10:00 AM"), `date`, `dow` (0 = Monday), `wk` (the week's Monday), `mi` (0-based month), `late` (minutes or `null`).

Reports cover **one calendar year**, the newest year present in the data.

### 3.2 Definitions (`src/lib/metrics.ts`)

| Metric | Definition |
|---|---|
| Trips / groups | Number of cashier records |
| Attendees | Sum of Number of Members |
| Leaders attending | Distinct leader names in scope |
| Subsidy paid | Sum of Amount Released |
| Requested | Sum of Subsidy Amount |
| Paid count / payment rate | Records with Amount Released > 0, over all records |
| Unpaid subsidy (default rule `short`) | Σ (Subsidy − Released) where Released < Subsidy |
| Unpaid subsidy (rule `zero`, in Settings) | Σ Subsidy where Released = 0 |
| Unreleased gap % | Unpaid ÷ Requested |

### 3.3 Comparisons

- **WoW:** the latest week (Mon–Sun) in the selected period vs the week before.
- **MoM:** month-to-date vs the same days of the previous month. When the month is complete, full month vs full month.
- **Weekly view:** when a single week is selected, **MoM is hidden** from the KPI tiles, the summary strip, the campus table and the filter note.
- The comparison labels (for example "02–08 Nov 2026 vs 26 Oct–01 Nov 2026") always show next to the filters.

### 3.4 Colour coding

| Tone | Rule |
|---|---|
| Good (green) | Improving trend; payment rate ≥ 90%; unpaid ≤ 10% of requested |
| Watch (amber) | Payment rate 75–90%; unpaid 10–25% |
| Needs action (red) | Worsening trend; payment rate < 75%; unpaid > 25% |
| Flat (grey) | No change or nothing to compare |

For "bad-is-up" metrics such as unpaid subsidy, a rise is red.

### 3.5 Periods and drill-down

- **Reporting period** dropdown: All dates, any month, or any week.
- **Chart drill-down:** in All dates, clicking a month opens that month. In a month view, the chart shows Monday weeks clipped to the month, and clicking one opens that week. In a week view, it shows days, and clicking a day opens that day's cashier records.

### 3.6 Excel export

| Sheet | Contents |
|---|---|
| Cashier records | The records in the current view (filters applied) |
| By campus | Trips, leaders, attendees, subsidy, released and unpaid per campus |
| WoW last 3 weeks | Three comparisons (W0 vs W-1, W-1 vs W-2, W-2 vs W-3), each with the current value, the previous value and WoW % for trips, attendees, leaders, released and unpaid. Overall first, then per campus when all campuses are selected. The anchor is the latest week in the selected period |

---

## 4. Architecture

### 4.1 React app (this repository)

```
src/
  main.tsx                 Loads data (API, or .xlsx upload fallback) → <ReportsProvider>
  App.tsx                  Shell: sidebar, header, page switch, Export
  state/ReportsContext.tsx UI state (view, period, campus, service, filters, drawer), settings, derived aggregates
  lib/types.ts             ApiRecord (API contract), Trip, Agg, Period
  lib/dataset.ts           toTrip, buildDataset, periods, buckets (+ drill targets), monthWeeks, isWeekly
  lib/metrics.ts           matchFilter, agg, compare (WoW/MoM), tones, leaderStats
  lib/xlsxio.ts            .xlsx import (layout check) and export (3 sheets)
  lib/api.ts               fetchRecords() → /api/cashier-records/
  components/              AttendanceChart, CampusTable, Cards, Deltas, Filters, Pivot, RecordDrawer
  pages/                   Overview, ReportPages (Campuses, Payouts, Leaders, Vehicles), Records, Settings
django/cargo_reports/      API view + URL + contract test (copy into the portal project)
```

### 4.2 API contract

`GET /api/cashier-records/?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD` (session-authenticated)

```json
{ "exported_at": "2026-11-17",
  "records": [ { "leader_name": "", "origin": "", "campus": "Main", "service_day": "Sunday",
                 "service_time": "10:00 AM", "arrived_at": "2026-11-15T09:40", "vehicle_type": "Van",
                 "members": 12, "subsidy_amount": 500, "amount_released": 500, "remarks": "" } ] }
```

`cashier_queryset()` in `views.py` must use the same queryset as the accounting Export, so the report and the .xlsx always agree. `tests.py` checks the field contract.

**Planned additions** (to fill the View and Remarks panels): `id`, `plate_num`, `subsidy_type`, `images[]`, `passenger_count` and optionally `passengers[]`, and `role_remarks {pastor, cashier, accounting}`.

### 4.3 Deploying the React app

1. Copy `django/cargo_reports/` into the portal project and add it to `INSTALLED_APPS`.
2. Implement `cashier_queryset()` and `to_record()`.
3. Include `cargo_reports.urls`.
4. `npm ci && npm run build`, then serve `dist/` at `/reports/` (Django static or Nginx).
5. Restrict the view to accounting and operations roles (there's a TODO in `views.py`). Campus coordinators should see only their campus.

---

## 5. Prototype sync process (claude.ai)

### 5.1 Flow

The scheduled task "CarGo report refresh – end of service days" runs at `CRON_TZ=Asia/Manila 31 23 * * 0,5,6` on device COPITDEV, with Downloads attached:

1. Open `https://cop-cargo.com/accounting/` in the Claude desktop app's built-in browser. **Stop** if it lands anywhere other than the Accountant Dashboard (a login page, or a cashier account at `/`).
2. Submit the Export form with `2026-01-01` to today.
3. Wait for `Cashier Report … .xlsx` in `C:\Users\Emman Callado\Downloads` and stage it to the cloud workspace.
4. Convert the rows to the page's `RAW` array (same rules as `xlsxio.ts`). **Stop** if the columns differ or if the row count is lower than the page's current count.
5. Update the live page with `edit_version`, replacing only the `const RAW=` and `const EXPORTED=` lines. If the RAW line exceeds 64 KB, republish the full page with any outer wrapper stripped.
6. Push a notification with records before → after.

### 5.2 Known risks

| # | Risk | Status / mitigation |
|---|---|---|
| 1 | Portal signed in as a cashier account | **Happened 17 Nov.** Runs now stop. Use a dedicated read-only accounting account on COPITDEV |
| 2 | Computer asleep or app closed at 11:31 PM | Sunday 15 Nov's run fired late and did nothing. Keep COPITDEV awake on service nights and add a stale-data check |
| 3 | Full-page republish nests the HTML in a wrapper | **Happened 16–17 Nov.** Runs now edit only the data lines |
| 4 | RAW line passes 64 KB (57.6 KB at 454 records) | Expected in about 4–6 weeks. Move the data to `data.json` (§6) |
| 5 | Several editors on one artifact (design chat, other chats, the sync) | Make design changes in one chat only. The sync touches only data |
| 6 | Portal export layout changes | Runs stop with a column-mismatch report |
| 7 | Exports accumulate in Downloads | Move each one to `Downloads\CarGo exports\` |
| 8 | Export lacks photos, plate, passengers and role remarks | Use the JSON feeds (§2.2) or the React app |

---

## 6. Recommendations

1. **Ship the React app inside the portal.** That gives live data, the portal's own sign-in, and no scheduled sync. This retires risks 1–7.
2. Until then, **split the prototype's data into `data.json`** so the sync replaces one file and never the page.
3. **Use a dedicated read-only accounting account** for any automation.
4. **Extend the API** with the detail fields (§4.2) so the View and Remarks panels are complete.
5. **Add a stale-data alert:** notify if the export date is older than the last service day.
6. **Optional insights:** have a scheduled agent post a short weekly evaluation to Teams, or have the app call Claude server-side for an "explain this week" panel. Neither exists today, since all insights are rule-based.

---

## 7. Privacy and security

- The data includes leader names and remarks; the detail feed adds passenger names. Keep the artifact shared only within the organization, and restrict `/reports/` to authorised roles.
- **Never commit exports or JSON snapshots to Git.** `.gitignore` excludes `*.xlsx` and `data*.json`.
- Automation never types passwords and never signs out of the portal.
- `xlsx@0.18.5` (npm) has published advisories for untrusted files. Uploads come only from the portal; consider the SheetJS CDN build 0.20.3.

---

## 8. Change log

| Date | Change |
|---|---|
| 12 Nov 2026 | Prototype from wireframes; real data from the cashier export; Settings & permissions; WoW/MoM; colour coding |
| 12 Nov 2026 | Separate View/Remarks panels; Excel export; arrival date and time; passenger counts |
| 15 Nov 2026 | Scheduled sync from the portal (after each service, then end of each service day) |
| 16 Nov 2026 | React + TypeScript port with a Django API stub |
| 17 Nov 2026 | Weekly view hides MoM; 3-week WoW export sheet; chart drill-down (month → week → day); sync hardened (account check, data-line-only edits, no-shrink guard) |

---

## 7. Recommendation models (server side, scikit-learn and SciPy)

`/reports/api/insights/` reads a year of approved records (`MODEL_HISTORY_WEEKS`), cached for 5 minutes per user, and runs these models. All of them live in `ops_reports/insights.py` and `ops_reports/insights_models.py`, run on the server only, and return counts and campus names, never a member's name. No database change is needed.

| Card | Model | Guard before it speaks | Shown to |
|---|---|---|---|
| Forecast (headcount, bookings, vehicles) | Ridge or Random Forest on lagged weekly attendance | at least 16 active weeks, and it must beat the 3-week average in a rolling 4-week test; otherwise the linear trend is used | everyone |
| Attendance (who may miss next week) | Logistic Regression or Gradient Boosting per member | cross-validated AUC of at least 0.6 | Pastor, Cashier, Operations Admin, Admin |
| Subsidy plan | Linear programming (SciPy `linprog`): most members settled within the budget, each campus guaranteed half its proportional share | needs unpaid bookings and a budget | Accounting, Cashier, Operations Admin, Admin |
| Membership (active, seasonal, lapsing, drifting) | K-Means groups, Random Forest for drift | at least 30 repeat riders, AUC of at least 0.6 for the drift part | Pastor, Operations Admin, Admin |
| Data quality | Rule checks (duplicates, release above subsidy, unknown tier), Isolation Forest, Kolmogorov-Smirnov drift test | at least 60 paid records for the statistical checks | Accounting, Cashier, Operations Admin, Admin |

- **Budget:** set `OPS_REPORTS_SUBSIDY_BUDGET` (pesos per week) in Django settings. Without it the plan uses the recent weekly average released.
- **Pastors:** the API drops the subsidy plan, data quality and unpaid-risk cards for them, and the screen filters them again.
- **Engagement signal:** member groups and attendance come from CarGo ridership only. Cancellations are not recorded, so "may miss" means "likely not to ride", not a cancelled booking.
- **Pandera or Great Expectations:** neither is installed. The data-quality rules are plain functions in `_record_problems`, written so they can move to either one later.
