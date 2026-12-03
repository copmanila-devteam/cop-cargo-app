"""CarGo Operations Reports (React app) — included from cargo_reports/urls.py:

    path('ops-reports/', include('ops_reports.urls')),
"""
from django.urls import path

from . import views

urlpatterns = [
    path("", views.reports_app, name="ops-reports"),
    path("api/records/", views.records_api, name="ops-reports-api"),
    path("api/users/", views.users_api, name="ops-reports-users-api"),
    path("api/insights/", views.insights_api, name="ops-reports-insights-api"),
    path("api/management-email/", views.management_email_api, name="ops-reports-management-email-api"),
]
