# Dashboard: suggested database adjustments (production-safe)

Nothing here has been applied. The dashboard runs today on existing data. Leaders are out of scope. Ops Admin is the existing Management role (`MGMT`, `management`); only the on-screen label changed.

## Live today from existing data (no database change)
Alerts, Reconcile, Service roster and Arrivals, Live board, read-only Fare matrix (new read-only endpoint `/reports/api/fares/`), and recommendation feedback (kept in the browser only).

## Rules that keep production safe
1. **Additive only.** New tables, and new nullable columns if any. Never rename, drop or retype an existing column or table.
2. **Do not touch `cashier` or `Account` models.** Put every new model in the `ops_reports` app, so the only new migration is `ops_reports/migrations/0001_initial.py`. The cashier desk and the leader app keep working unchanged.
3. **Never block the cashier path.** Audit writes happen after the main save, inside `try/except`, so a failure in logging cannot stop an approval or a payment.
4. **Leave `usertype_choices` alone.** Renaming "Management" to "Ops Admin" in the model would generate a migration for no benefit. The label is changed in the dashboard only.
5. **No backfill.** New tables start empty and fill from go-live.
6. **Every endpoint tolerates a missing table** until the migration runs (return empty, not a 500), so code and migration can be deployed in either order.

## Proposed tables (all new, in `ops_reports`)
| Table | Columns | Used by |
|---|---|---|
| `RecommendationFeedback` | user (FK, SET_NULL), role, campus, rec_key, rec_kind (check or forecast), verdict (helpful or not_relevant), note, created_at; index on (rec_key, created_at) | Recommendation feedback (the Helpful and Not relevant buttons) |
| `AuditLog` | actor (FK, SET_NULL), actor_email, action, model, object_id, old_value (JSON), new_value (JSON), created_at; index on (created_at), (actor, created_at) | Audit log |
| `Notification` | user (FK, CASCADE), kind, message, link, created_at, read_at; index on (user, read_at) | Alerts delivery and read state |
| `Issue` and `IssueMessage` | Issue: campus, subject, status, assigned_to (FK, SET_NULL), created_at, resolved_at. Message: issue (FK), author (FK, SET_NULL), body, created_at | Issues |
| `MatrixHistory` | matrix (FK, SET_NULL), old_price, new_price, changed_by (FK, SET_NULL), changed_at | Fare matrix edits |
| `Backup` | file, size, taken_at, status | Backups |
| `LoginAttempt` | email, ip, success, at; or use django-axes | System health |

Use `SET_NULL` on user foreign keys so removing a user never deletes history. Store `actor_email` as text for the same reason.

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
