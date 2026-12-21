"""1.24.47: times of day for the automatic Teams alert message."""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [("ops_reports", "0006_sign_in_details")]

    operations = [
        migrations.AddField(model_name="teamsalertsetting", name="send_times", field=models.CharField(blank=True, max_length=100, help_text="Times of day to post in Teams, for example 08:00,12:00,17:00. Leave empty to post as soon as an alert appears.")),
        migrations.AddField(model_name="teamsalertsetting", name="last_slot_checked_at", field=models.DateTimeField(blank=True, null=True)),
    ]
