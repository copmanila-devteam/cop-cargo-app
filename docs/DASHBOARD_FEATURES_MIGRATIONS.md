# Dashboard: suggested database adjustments (production-safe)

Nothing here has been applied. The dashboard runs today on existing data. Leaders are out of scope. Operations Admin is the existing Management role (`MGMT`, `management`); only the on-screen label changed.

## Live today from existing data (no database change)
Alerts, Reconcile, Service roster and Arrivals, Live board, read-only Fare matrix (new read-only endpoint `/reports/api/fares/`), and recommendation feedback (kept in the browser only).

## Rules that keep production safe
1. **Additive only.** New tables, and new nullable columns if any. Never rename, drop or retype an existing column or table.
2. **Do not touch `cashier` or `Account` models.** Put every new model in the `ops_reports` app, so the only new migration is `ops_reports/migrations/0001_initial.py`. The cashier desk and the leader app keep working unchanged.
3. **Never block the cashier path.** Audit writes happen after the main save, inside `try/except`, so a failure in logging cannot stop an approval or a payment.
4. **Leave `usertype_choices` alone.** Renaming "Management" to "Operations Admin" in the model would generate a migration for no benefit. The label is changed in the dashboard only.
5. **No backfill.** New tables start empty and fill from go-live.
6. **Every endpoint tolerates a missing table** until the migration runs (return empty, not a 500), so code and migration can be deployed in either order.

## Proposed tables (all new, in `ops_reports`)
| Table | Columns | Used by |
|---|---|---|
| `RecommendationFeedback` | user (FK, SET_NULL), role, campus, rec_key, rec_kind (check or forecast), verdict (helpful or not_relevant), note, created_at; index on (rec_key, created_at) | Recommendation feedback (the Helpful and Not relevant buttons) |
| `AuditLog` | actor (FK, SET_NULL), actor_email, action, model, object_id, old_value (JSON), new_value (JSON), created_at; index on (created_at), (actor, created_at) | Audit log |
| `Notification` | user (FK, CASCADE), kind, message, link, created_at, read_at; index on (user, read_at) | Alerts delivery and read state |
| `Issue` and `IssueMessage` | Issue: campus, subject, status, assigned_to (FK, SET_NULL), created_at, resolved_at. Message: issue (FK), author (FK, SET_NULL), body, created_at | Issues |
| `TeamsAlertSetting` | one row (id 1): is_enabled, webhook_url, minimum_level, last_sent_at, last_result, updated_by (FK, SET_NULL), updated_at | Sending Alerts to a Microsoft Teams channel (migration `ops_reports/0003_teams_alert_setting.py`) |
| `MatrixHistory` | matrix (FK, SET_NULL), old_price, new_price, changed_by (FK, SET_NULL), changed_at | Fare matrix edits |
| `Backup` | file, size, taken_at, status | Backups |
| `LoginAttempt` | email, ip, success, at; or use django-axes | System health |

Use `SET_NULL` on user foreign keys so removing a user never deletes history. Store `actor_email` as text for the same reason.

## Teams alerts (release 1.13.0)
The System Admin keeps a Microsoft Teams webhook link on the Alerts page (or in Django admin under "Teams alert setting") and posts the alerts to a Teams channel.
- Migration `ops_reports/0003_teams_alert_setting.py` only creates the `TeamsAlertSetting` table. Run `python manage.py migrate ops_reports`. Until then the Alerts page shows a "needs a database update" message and nothing else changes.
- The webhook link is a secret. The API never returns it (only where it points, such as `https://contoso.webhook.office.com/…`), only `https` links on Teams webhook hosts are accepted (`ops_reports/teams_alerts.py`), and redirects are not followed.
- Rollback: `python manage.py migrate ops_reports 0002` drops only this table.

## Audit log, System health and Backups (release 1.16.0)
These three System Admin pages use tables already created by `ops_reports/0001_initial` (`AuditLog`, `LoginAttempt`, `Backup`, `MatrixHistory`), so **no new migration**. If `python manage.py migrate ops_reports` has run, they work.
- **What writes the tables** (`ops_reports/audit.py`, connected in `apps.py`): saves of `Cashier` (approve, reject, amount released, subsidy amount, remarks), `Matrix` (fare create and change, also `MatrixHistory`) and `UserType` (type, active, administrator) write an `AuditLog` entry after the save, inside try/except and a savepoint. Sign-ins and failed sign-ins write `LoginAttempt`. The acting person comes from `ops_reports.request_context.CurrentRequestMiddleware` (added to `MIDDLEWARE` after `AuthenticationMiddleware`).
- **Backups**: `ops_reports/backup_tools.py` makes, lists and restores backups in the `backups/` folder. `safe_migrate` now uses it, and `python manage.py record_backups` lists any backup file made by other scripts. The Backups page also lists new files on every open. Restore works for SQLite backups only, needs the file name typed, and takes a `before-restore` safety backup first.
- **Endpoints** (System Admin only): `/reports/api/audit/`, `/reports/api/health/`, `/reports/api/backups/` (GET list, POST back up now), `/reports/api/backups/restore/`. Until the migration has run they answer "setup_needed" instead of a 500.
- **Not covered**: the audit log starts empty and fills from go-live; changes made with raw SQL or `bulk_update` do not fire save signals; recent server (500) errors are not counted because that needs an error store.

## Optional later, only if wanted
- A `reconciliation reference` from each cashier record to the leader booking it came from. This is the only item that would add a nullable column to an existing table (`Cashier`), so do it last and on its own.
- Vehicle seat capacity exposed in `/reports/api/records/`: no database change, only a field in the API.

## Write endpoints (no table change, add after `AuditLog` exists)
Mark payout paid, approve or reject a booking inside the dashboard, and edit fares. Each is a CSRF-protected POST that reuses the existing approve and reject logic and writes an audit entry.

## Rollout steps
1. Back up the database (`dump_data.bat`, or `pg_dump` / a copy of the sqlite file) and keep that copy.
2. On staging with a copy of production: `python manage.py makemigrations ops_reports`, then `python manage.py sqlmigrate ops_reports 0001`. Check that it contains only `CREATE TABLE` and `CREATE INDEX`.
3. `python manage.py makemigrations --check --dry-run` must report no changes for `cashier` and `Account`.
4. `python manage.py migrate ops_reports` on staging, run `python manage.py test ops_reports cashier`, and click through the cashier desk, approvals and reports.
5. Repeat on production in a quiet window.
6. Rollback: `python manage.py migrate ops_reports zero` drops only the new tables. Nothing else is affected. Restore the backup only if something unexpected happened.
