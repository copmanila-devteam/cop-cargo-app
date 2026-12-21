"""1.24.54: endpoint health checks, with the portal's own sign-in page and app manifest as the first two."""
from django.conf import settings
from django.db import migrations, models


def add_own_pages(apps, schema_editor):
    EndpointCheck = apps.get_model("ops_reports", "EndpointCheck")
    site = (getattr(settings, "SITE_BASE_URL", "") or "https://cop-cargo.com").rstrip("/")
    for name, path in (("CarGO sign-in page", "/login/"), ("CarGO app manifest", "/manifest.webmanifest")):
        EndpointCheck.objects.get_or_create(name=name, defaults={"url": site + path})


class Migration(migrations.Migration):

    dependencies = [("ops_reports", "0007_teams_send_times")]

    operations = [
        migrations.CreateModel(
            name="EndpointCheck",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(help_text="What this address is, for example CarGO sign-in page.", max_length=100, unique=True)),
                ("url", models.URLField(help_text="The full address, starting with https://", max_length=300)),
                ("is_enabled", models.BooleanField(default=True, verbose_name="Check this address")),
                ("last_status", models.CharField(blank=True, choices=[("", "Not checked yet"), ("ok", "OK"), ("warn", "Slow"), ("fail", "Not answering")], editable=False, max_length=4)),
                ("last_checked_at", models.DateTimeField(blank=True, editable=False, null=True)),
                ("last_response_ms", models.PositiveIntegerField(blank=True, editable=False, null=True)),
                ("last_detail", models.CharField(blank=True, editable=False, max_length=200)),
            ],
            options={"verbose_name": "Endpoint check", "verbose_name_plural": "Endpoint checks", "ordering": ["name"]},
        ),
        migrations.RunPython(add_own_pages, migrations.RunPython.noop),
    ]
