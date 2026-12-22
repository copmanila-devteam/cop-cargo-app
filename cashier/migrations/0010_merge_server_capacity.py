from django.db import migrations


class Migration(migrations.Migration):
    """Joins the live server's capacity migrations with the 1.24 migrations. Changes nothing in the database."""

    dependencies = [
        ('cashier', '0007_merge_20261217_1812'),
        ('cashier', '0009_invite_contact_optional'),
    ]

    operations = [
    ]
