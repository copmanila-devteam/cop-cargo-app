import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    """Sign-in analytics: each sign-in try also keeps the account, the browser and the method. Rows saved earlier keep empty values."""

    dependencies = [
        ('ops_reports', '0005_issue_report_details'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(model_name='loginattempt', name='user',
                            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL)),
        migrations.AddField(model_name='loginattempt', name='browser', field=models.CharField(blank=True, default='', max_length=400)),
        migrations.AddField(model_name='loginattempt', name='method', field=models.CharField(blank=True, default='password', max_length=30)),
        migrations.AddIndex(model_name='loginattempt', index=models.Index(fields=['user', 'at'], name='opsrep_login_user_at')),
    ]
