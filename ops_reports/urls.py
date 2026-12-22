"""CarGo Operations Reports (React app) — included from cargo_reports/urls.py:

    path('reports/', include('ops_reports.urls')),
"""
from django.urls import path

from . import issues_views, manage_views, report_email_views, notification_views, reauth, system_views, teams_alert_views, views

urlpatterns = [
    path("", views.reports_app, name="ops-reports"),
    path("<slug:view>/", views.reports_app, name="ops-reports-page"),
    path("api/records/", views.records_api, name="ops-reports-api"),
    path("api/users/", views.users_api, name="ops-reports-users-api"),
    path("api/insights/", views.insights_api, name="ops-reports-insights-api"),
    path("api/fares/", views.fares_api, name="ops-reports-fares-api"),
    path("api/issues/", issues_views.issues_api, name="ops-reports-issues-api"),
    path("api/issues/report/", issues_views.report_issue_api, name="ops-reports-issue-report-api"),
    path("api/issues/report-anonymous/", issues_views.report_issue_anonymous_api, name="ops-reports-issue-report-anonymous-api"),
    path("api/reauth/", reauth.reauth_api, name="ops-reports-reauth-api"),
    path("api/permissions/", manage_views.permissions_api, name="ops-reports-permissions-api"),
    path("api/manage/", manage_views.manage_index_api, name="ops-reports-manage-index-api"),
    path("api/manage/cities/hide-unused/", manage_views.hide_unused_origins_api, name="ops-reports-hide-unused-origins-api"),  # 1.24.53, before the list pattern
    path("api/manage/<slug:table_key>/", manage_views.manage_table_api, name="ops-reports-manage-table-api"),
    path("api/manage/<slug:table_key>/<int:row_id>/", manage_views.manage_row_api, name="ops-reports-manage-row-api"),
    path("api/manage/<slug:table_key>/<int:row_id>/delete-preview/", manage_views.delete_preview_api, name="ops-reports-manage-delete-preview-api"),
    path("api/notifications/", notification_views.notification_preferences_api, name="ops-reports-notifications-api"),
    path("api/system/api-history/", system_views.api_history_api, name="ops-reports-api-history-api"),
    path("api/updates/", notification_views.updates_api, name="ops_reports_updates_api"),
    path("api/alerts/feed/", notification_views.alert_feed_api, name="ops-reports-alert-feed-api"),
    path("api/alerts/read/", notification_views.alerts_read_api, name="ops-reports-alerts-read-api"),
    path("api/issues/<int:pk>/", issues_views.issue_detail_api, name="ops-reports-issue-api"),
    path("api/issues/<int:pk>/screenshot/", issues_views.issue_screenshot, name="ops-reports-issue-screenshot"),
    path("api/audit/", system_views.audit_api, name="ops-reports-audit-api"),
    path("api/health/", system_views.health_api, name="ops-reports-health-api"),
    path("api/health/endpoints/run/", system_views.run_endpoint_checks_api, name="ops-reports-run-endpoint-checks-api"),  # 1.24.54
    path("api/sign-ins/", system_views.sign_ins_api, name="ops-reports-sign-ins-api"),
    path("api/exports/log/", system_views.export_log_api, name="ops-reports-export-log-api"),
    path("api/server-logs/", system_views.server_logs_api, name="ops-reports-server-logs-api"),
    path("api/backups/", system_views.backups_api, name="ops-reports-backups-api"),
    path("api/backups/restore/", system_views.restore_backup_api, name="ops-reports-backups-restore-api"),
    path("api/server-settings/", system_views.server_settings_api, name="ops-reports-server-settings-api"),
    path("api/server-settings/brevo-key/", system_views.brevo_key_api, name="ops-reports-brevo-key-api"),
    path("api/server-settings/brevo-test/", system_views.brevo_test_api, name="ops-reports-brevo-test-api"),
    path("api/maintenance/", system_views.maintenance_api, name="ops-reports-maintenance-api"),
    path("api/alerts/teams/", teams_alert_views.teams_alert_settings_api, name="ops-reports-teams-alerts-api"),
    path("api/alerts/teams/test/", teams_alert_views.teams_alert_test_api, name="ops-reports-teams-alerts-test-api"),
    path("brief/<str:token>.png", report_email_views.summary_image, name="ops-reports-summary-image"),
    path("api/report-email/send/", report_email_views.send_report_email_api, name="ops-reports-report-email-send-api"),
    path("api/alerts/teams/send/", teams_alert_views.teams_alert_send_api, name="ops-reports-teams-alerts-send-api"),
]
