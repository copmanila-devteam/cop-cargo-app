"""CarGo Operations Reports (React app) — included from cargo_reports/urls.py:

    path('reports/', include('ops_reports.urls')),
"""
from django.urls import path

from . import views

urlpatterns = [
    path("", views.reports_app, name="ops-reports"),
    path("<slug:view>/", views.reports_app, name="ops-reports-page"),
    path("api/records/", views.records_api, name="ops-reports-api"),
    path("api/users/", views.users_api, name="ops-reports-users-api"),
    path("api/insights/", views.insights_api, name="ops-reports-insights-api"),
    path("api/fares/", views.fares_api, name="ops-reports-fares-api"),
    path("api/management-email/", views.management_email_api, name="ops-reports-management-email-api"),
]
