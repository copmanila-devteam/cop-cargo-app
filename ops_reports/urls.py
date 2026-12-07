"""CarGo Operations Reports (React app) — included from cargo_reports/urls.py:

    path('reports/', include('ops_reports.urls')),
"""
from django.urls import path

from . import issues_views, system_views, teams_alert_views, views

urlpatterns = [
    path("", views.reports_app, name="ops-reports"),
    path("<slug:view>/", views.reports_app, name="ops-reports-page"),
    path("api/records/", views.records_api, name="ops-reports-api"),
    path("api/users/", views.users_api, name="ops-reports-users-api"),
    path("api/insights/", views.insights_api, name="ops-reports-insights-api"),
    path("api/fares/", views.fares_api, name="ops-reports-fares-api"),
    path("api/issues/", issues_views.issues_api, name="ops-reports-issues-api"),
    path("api/issues/<int:pk>/", issues_views.issue_detail_api, name="ops-reports-issue-api"),
    path("api/audit/", system_views.audit_api, name="ops-reports-audit-api"),
    path("api/health/", system_views.health_api, name="ops-reports-health-api"),
    path("api/backups/", system_views.backups_api, name="ops-reports-backups-api"),
    path("api/backups/restore/", system_views.restore_backup_api, name="ops-reports-backups-restore-api"),
    path("api/maintenance/", system_views.maintenance_api, name="ops-reports-maintenance-api"),
    path("api/alerts/teams/", teams_alert_views.teams_alert_settings_api, name="ops-reports-teams-alerts-api"),
    path("api/alerts/teams/test/", teams_alert_views.teams_alert_test_api, name="ops-reports-teams-alerts-test-api"),
    path("api/alerts/teams/send/", teams_alert_views.teams_alert_send_api, name="ops-reports-teams-alerts-send-api"),
]
