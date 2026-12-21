"""1.24.39: members keep a mobile number and email. Members approved from an invite sign-up get theirs filled in."""
from django.db import migrations, models


def copy_contact_details_from_sign_ups(apps, schema_editor):
    InviteClaim = apps.get_model("cashier", "InviteClaim")
    Attendees = apps.get_model("cashier", "Attendees")
    approved_sign_ups = InviteClaim.objects.filter(status="selected", attendee__isnull=False).order_by("id")
    for sign_up in approved_sign_ups:
        Attendees.objects.filter(pk=sign_up.attendee_id).update(mobile=sign_up.mobile or "", email=sign_up.email or "")


class Migration(migrations.Migration):

    dependencies = [("cashier", "0007_hidden_dropdown_choices")]

    operations = [
        migrations.AddField(model_name="attendees", name="mobile", field=models.CharField(blank=True, default="", max_length=20)),
        migrations.AddField(model_name="attendees", name="email", field=models.EmailField(blank=True, default="", max_length=254)),
        migrations.RunPython(copy_contact_details_from_sign_ups, migrations.RunPython.noop),
    ]
