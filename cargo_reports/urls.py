"""
URL configuration for cargo_reports project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views
import cashier
from cashier import pwa_views
from Account.password_reset_views import AuditedPasswordResetConfirmView, ThrottledPasswordResetView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('reports/', include('ops_reports.urls')),  # CarGo Operations Reports
    # 1.24.38: installable app (served from the root so the app covers every page)
    path('manifest.webmanifest', pwa_views.web_app_manifest, name='web-app-manifest'),
    path('service-worker.js', pwa_views.service_worker, name='service-worker'),
    path('offline/', pwa_views.offline_page, name='offline'),
    path('', include('cashier.urls')),
    # Password reset URLs
    path('password-reset/', ThrottledPasswordResetView.as_view(
        template_name='Authentication/password_reset.html',
        email_template_name='Authentication/password_reset_email.txt',
        html_email_template_name='Authentication/password_reset_email.html',
        subject_template_name='Authentication/password_reset_subject.txt',
    ), name='password_reset'),
    path('password-reset/done/', auth_views.PasswordResetDoneView.as_view(template_name='Authentication/password_reset_done.html'), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', AuditedPasswordResetConfirmView.as_view(template_name='Authentication/password_reset_confirm.html'), name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(template_name='Authentication/password_reset_complete.html'), name='password_reset_complete'),
    # Release Notes
    path('release-notes/', cashier.views.release_notes, name='release-notes'),
    # Report an issue (every signed-in role; the form sends to /reports/api/issues/report/)
    path('report-issue/', cashier.views.report_issue_page, name='report-issue'),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler403 = 'cashier.access.access_denied_page'

handler404 = 'cashier.views.page_404_view'

handler500 = 'cashier.views.page_500_view'

handler503 = 'cashier.views.page_503_view'
