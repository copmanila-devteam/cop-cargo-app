# ops_reports — CarGo Operations Reports

Drill-down reports on CarGo trips, attendees, leaders and subsidy, built into the portal.

| URL | What |
|---|---|
| `/reports/` | The reports app (React). Accountant, Finance and Pastor accounts; leaders are redirected |
| `/reports/api/records/?start_date=&end_date=` | JSON the app reads. Same records as the Accountant **Export** (approved trips; non-Main users see only their campus) |
| `/reports/api/alerts/teams/` (+ `test/`, `send/`) | System Admin only: the Teams webhook for Alerts, a test message, and posting the Alerts page's alerts to Teams. The webhook link is never returned. Needs migration `0003` |

Data is live: every page load reads the database, and **Refresh** reloads. The claude.ai prototype and its Sunday sync are no longer needed once this is deployed.

## Files

```
ops_reports/            Django app: views.py (API + page), urls.py, tests.py
ops_reports/frontend/   React + TypeScript source (Vite)
templates/ops_reports/index.html      built page (generated — do not edit by hand)
static/ops_reports/assets/            built JS/CSS (generated)
```

## Rebuild after changing the React code

```bash
cd ops_reports/frontend
npm ci
npm run build                       # writes dist/
# then copy the build into the portal:
#   dist/index.html      -> templates/ops_reports/index.html
#   dist/assets/*        -> static/ops_reports/assets/   (delete the old hashed files)
```

On the server, run `python manage.py collectstatic` after deploying so `/static/ops_reports/` is served.

## Tests

```bash
python manage.py test ops_reports
```

## Notes

- Keep `cashier_queryset()` in `views.py` in step with `AccountingView.post` (the Export button).
- Allowed roles are in `ALLOWED_TYPES` (`ACNT`, `FI`, `PTR`).
- Not yet in the app (available in `/accounting/<id>/details/`): photos, plate number, subsidy type, passenger names, and Pastor / Cashier / Accounting remarks. Add them to `to_record()` and `ApiRecord` (`frontend/src/lib/types.ts`) to fill the record panel.
- See `frontend/TECHNICAL.md` for metric definitions and design.
