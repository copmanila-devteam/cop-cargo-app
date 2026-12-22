"""
Tables that back the dashboard features that cannot run on existing data (feedback, audit log, notifications,
issues, fare history, backups, sign-in attempts).

Production safety: every model is new, so the only migration is ops_reports/0001_initial and it only creates
tables and indexes. Nothing in cashier or Account changes. User links use SET_NULL (or CASCADE for a user's own
notifications) so removing a user never removes history. Nothing reads or writes these tables yet; see
docs/DASHBOARD_FEATURES_MIGRATIONS.md for the rollout steps.
"""
from django.conf import settings
from django.db import models

from .teams_alerts import LEVEL_NAMES, validate_teams_webhook_url

from .storage import IssueScreenshotStorage

USER = settings.AUTH_USER_MODEL


class RecommendationFeedback(models.Model):
    """Helpful / Not relevant on a recommendation card, with an optional note."""
    KINDS = [("check", "Check"), ("forecast", "Forecast")]
    VERDICTS = [("helpful", "Helpful"), ("not_relevant", "Not relevant")]

    user = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    role = models.CharField(max_length=20, blank=True)
    campus = models.CharField(max_length=100, blank=True)
    rec_key = models.CharField(max_length=120)
    rec_kind = models.CharField(max_length=10, choices=KINDS)
    verdict = models.CharField(max_length=15, choices=VERDICTS)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["rec_key", "created_at"], name="opsrep_fb_key_created")]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.rec_key}: {self.verdict}"


class AuditLog(models.Model):
    """Who changed what. Written after the main save, never inside the cashier transaction."""
    actor = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    actor_email = models.CharField(max_length=254, blank=True)
    action = models.CharField(max_length=60)
    model = models.CharField(max_length=80)
    object_id = models.CharField(max_length=64, blank=True)
    old_value = models.JSONField(null=True, blank=True)
    new_value = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["created_at"], name="opsrep_audit_created"),
            models.Index(fields=["actor", "created_at"], name="opsrep_audit_actor"),
        ]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.actor_email} {self.action}"


class Notification(models.Model):
    """An alert delivered to one user, with read state."""
    user = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(max_length=40)
    message = models.CharField(max_length=300)
    link = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["user", "read_at"], name="opsrep_notif_user_read")]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.kind}: {self.message[:40]}"


class Issue(models.Model):
    """An issue or escalation for Operations Admin to resolve."""
    STATUSES = [("open", "Open"), ("in_progress", "In progress"), ("resolved", "Resolved")]

    campus = models.ForeignKey("cashier.Campus", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    raised_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    subject = models.CharField(max_length=200)
    status = models.CharField(max_length=15, choices=STATUSES, default="open")
    assigned_to = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)
    # Filled by "Report a problem": the page the person was on, their browser, and a picture of what they saw.
    page_url = models.CharField(max_length=300, blank=True, default="")
    browser = models.CharField(max_length=400, blank=True, default="")
    screenshot = models.FileField(upload_to="%Y/%m/", storage=IssueScreenshotStorage(), blank=True)

    class Meta:
        indexes = [models.Index(fields=["status", "created_at"], name="opsrep_issue_status")]
        ordering = ["-created_at"]

    def __str__(self):
        return self.subject


class IssueMessage(models.Model):
    """One message in an issue's thread."""
    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class MatrixHistory(models.Model):
    """Old and new fare each time a Matrix price is changed."""
    matrix = models.ForeignKey("cashier.Matrix", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    old_price = models.DecimalField(max_digits=10, decimal_places=2)
    new_price = models.DecimalField(max_digits=10, decimal_places=2)
    changed_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-changed_at"]
        verbose_name_plural = "Matrix histories"


class Backup(models.Model):
    """One backup file, recorded by the backup script."""
    file = models.CharField(max_length=255)
    size = models.BigIntegerField(default=0)
    taken_at = models.DateTimeField()
    status = models.CharField(max_length=20, default="ok")

    class Meta:
        ordering = ["-taken_at"]


class LoginAttempt(models.Model):
    """A sign-in attempt, for the System health view. Skip this table if django-axes is adopted instead."""
    email = models.CharField(max_length=254, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    success = models.BooleanField(default=False)
    at = models.DateTimeField(auto_now_add=True)
    # 1.24.21, for the Sign-ins page: the account that signed in (empty for a failed try), the browser as it named itself, and how.
    user = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    browser = models.CharField(max_length=400, blank=True, default="")
    method = models.CharField(max_length=30, blank=True, default="password")

    class Meta:
        indexes = [models.Index(fields=["at"], name="opsrep_login_at"), models.Index(fields=["user", "at"], name="opsrep_login_user_at")]
        ordering = ["-at"]


class MaintenanceSetting(models.Model):
    """The site-wide maintenance switch, edited on the Django admin page. There is only ever one row (id 1)."""
    SINGLE_ROW_ID = 1

    is_enabled = models.BooleanField(
        default=False,
        help_text="When ticked, everyone except the System Admin (superuser) sees the maintenance page.",
    )
    message = models.TextField(
        blank=True,
        help_text="Shown on the maintenance page. Leave blank to use the standard wording.",
    )
    expected_back = models.CharField(
        max_length=100, blank=True,
        help_text="Optional, for example 'around 4:30 PM'. Shown on the maintenance page.",
    )
    updated_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "maintenance mode"
        verbose_name_plural = "maintenance mode"

    def save(self, *args, **kwargs):
        self.pk = self.SINGLE_ROW_ID
        super().save(*args, **kwargs)
        from .maintenance import forget_cached_state
        forget_cached_state()

    def __str__(self):
        return "Maintenance mode: ON" if self.is_enabled else "Maintenance mode: OFF"


class TeamsAlertSetting(models.Model):
    """Where Alerts are also sent in Microsoft Teams, edited by the System Admin. There is only ever one row (id 1)."""
    SINGLE_ROW_ID = 1
    LEVELS = [("info", "Everything"), ("warn", f"{LEVEL_NAMES['warn']} and urgent"), ("bad", "Urgent only")]

    is_enabled = models.BooleanField(default=False, help_text="When ticked, 'Send to Teams' on the Alerts page posts to the channel.")
    webhook_url = models.CharField(
        max_length=500, blank=True, validators=[validate_teams_webhook_url],
        help_text="The Teams webhook link (Workflows or Incoming Webhook). Treat it like a password: anyone with it can post in the channel.",
    )
    minimum_level = models.CharField(
        max_length=4, choices=LEVELS, default="warn",
        help_text="Alerts below this level are left out of the Teams message.",
    )
    last_sent_at = models.DateTimeField(null=True, blank=True)
    last_result = models.CharField(max_length=200, blank=True)
    # 1.24.47: times of day the automatic Teams message goes out, like "08:00,12:00,17:00". Empty = as soon as an alert appears.
    send_times = models.CharField(max_length=100, blank=True, help_text="Times of day to post in Teams, for example 08:00,12:00,17:00. Leave empty to post as soon as an alert appears.")
    # When the scheduler last handled a send time, so one time never posts twice and a quiet time is not made up for later.
    last_slot_checked_at = models.DateTimeField(null=True, blank=True)
    updated_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Teams alert setting"
        verbose_name_plural = "Teams alert setting"

    @classmethod
    def current(cls):
        """The single settings row, created empty (alerts off) the first time it is needed."""
        setting, _created = cls.objects.get_or_create(pk=cls.SINGLE_ROW_ID)
        return setting

    @property
    def is_configured(self) -> bool:
        return bool(self.webhook_url)

    def save(self, *args, **kwargs):
        self.pk = self.SINGLE_ROW_ID
        super().save(*args, **kwargs)

    def __str__(self):
        return "Teams alerts: ON" if self.is_enabled and self.is_configured else "Teams alerts: OFF"


class RolePermission(models.Model):
    """A change to what one role may do. A role with no row for a permission follows the built-in default."""
    role = models.CharField(max_length=10)
    permission = models.CharField(max_length=40)
    allowed = models.BooleanField()
    updated_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["role", "permission"], name="opsrep_roleperm_unique")]
        ordering = ["role", "permission"]

    def __str__(self):
        return f"{self.role} {self.permission}: {'allowed' if self.allowed else 'denied'}"


class UserPermission(models.Model):
    """A change to what one person may do, on top of their role. Removing the row returns them to their role's setting."""
    user = models.ForeignKey(USER, on_delete=models.CASCADE, related_name="+")
    permission = models.CharField(max_length=40)
    allowed = models.BooleanField()
    updated_by = models.ForeignKey(USER, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "permission"], name="opsrep_userperm_unique")]
        ordering = ["user_id", "permission"]

    def __str__(self):
        return f"{self.user_id} {self.permission}: {'allowed' if self.allowed else 'denied'}"


class NotificationPreference(models.Model):
    """One person's choice to get alert emails. Empty categories or campuses mean all of them."""
    user = models.OneToOneField(USER, on_delete=models.CASCADE, related_name="+")
    email_enabled = models.BooleanField(default=False)
    categories = models.JSONField(default=list, blank=True)
    campuses = models.JSONField(default=list, blank=True)
    minimum_level = models.CharField(max_length=4, default="info")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user_id}: email {'on' if self.email_enabled else 'off'}"


class AlertDelivery(models.Model):
    """Remembers which alert went to whom, so the same alert is never sent twice."""
    key = models.CharField(max_length=200)
    recipient = models.CharField(max_length=254)
    channel = models.CharField(max_length=10)
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["key", "recipient", "channel"], name="opsrep_delivery_unique")]
        ordering = ["-sent_at"]


class EndpointCheck(models.Model):
    """
    1.24.54: a web address the portal opens every few minutes to see that it still answers.
    The System Admin keeps the list under Manage data; System health shows the last result of each.
    """
    STATUSES = [("", "Not checked yet"), ("ok", "OK"), ("warn", "Slow"), ("fail", "Not answering")]

    name = models.CharField(max_length=100, unique=True, help_text="What this address is, for example CarGO sign-in page.")
    url = models.URLField(max_length=300, help_text="The full address, starting with https://")
    is_enabled = models.BooleanField(default=True, verbose_name="Check this address")
    last_status = models.CharField(max_length=4, blank=True, choices=STATUSES, editable=False)
    last_checked_at = models.DateTimeField(null=True, blank=True, editable=False)
    last_response_ms = models.PositiveIntegerField(null=True, blank=True, editable=False)
    last_detail = models.CharField(max_length=200, blank=True, editable=False)

    class Meta:
        ordering = ["name"]
        verbose_name = "Endpoint check"
        verbose_name_plural = "Endpoint checks"

    def __str__(self):
        return self.name


class ApiCheckResult(models.Model):
    """1.24.69: one run of one API check, kept for a day so System health can show what happened."""
    check_name = models.CharField(max_length=100, db_index=True)
    status = models.CharField(max_length=4)
    response_ms = models.PositiveIntegerField(default=0)
    detail = models.CharField(max_length=500, blank=True)
    checked_at = models.DateTimeField(db_index=True)

    class Meta:
        ordering = ["-checked_at"]

    def __str__(self):
        return f"{self.check_name} {self.status} {self.checked_at:%Y-%m-%d %H:%M:%S}"


class ServerSetting(models.Model):
    """1.24.72: a value the System Admin changed on the Settings page. Without a row, settings.py (.env) applies."""
    key = models.CharField(max_length=60, primary_key=True)
    value = models.CharField(max_length=300)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    def __str__(self):
        return self.key
