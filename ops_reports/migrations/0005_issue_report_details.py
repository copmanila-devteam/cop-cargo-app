from django.db import migrations, models

import ops_reports.storage


class Migration(migrations.Migration):
    """Report a problem: the page, the browser and a screenshot are kept with the issue. Existing issues keep empty values."""

    dependencies = [
        ('ops_reports', '0004_permissions_notifications'),
    ]

    operations = [
        migrations.AddField(model_name='issue', name='page_url', field=models.CharField(blank=True, default='', max_length=300)),
        migrations.AddField(model_name='issue', name='browser', field=models.CharField(blank=True, default='', max_length=400)),
        migrations.AddField(model_name='issue', name='screenshot',
                            field=models.FileField(blank=True, storage=ops_reports.storage.IssueScreenshotStorage(), upload_to='%Y/%m/')),
    ]
