from django.contrib import admin

from .models import Issue, IssueMessage, MaintenanceSetting, TeamsAlertSetting


class IssueMessageInline(admin.TabularInline):
    model = IssueMessage
    extra = 0
    readonly_fields = ("author", "created_at")


@admin.register(Issue)
class IssueAdmin(admin.ModelAdmin):
    """Issues are normally worked on the Issues page; this is the back-office view of the same records."""
    list_display = ("subject", "campus", "status", "assigned_to", "created_at", "resolved_at")
    list_filter = ("status", "campus")
    search_fields = ("subject",)
    inlines = [IssueMessageInline]


@admin.register(MaintenanceSetting)
class MaintenanceSettingAdmin(admin.ModelAdmin):
    """One-row page: tick 'Is enabled' and save to put the site into maintenance mode."""
    list_display = ("__str__", "is_enabled", "expected_back", "updated_by", "updated_at")
    list_editable = ("is_enabled",)
    fields = ("is_enabled", "message", "expected_back", "updated_by", "updated_at")
    readonly_fields = ("updated_by", "updated_at")

    def changelist_view(self, request, extra_context=None):
        MaintenanceSetting.objects.get_or_create(pk=MaintenanceSetting.SINGLE_ROW_ID)
        return super().changelist_view(request, extra_context)

    def has_add_permission(self, request):
        return not MaintenanceSetting.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(TeamsAlertSetting)
class TeamsAlertSettingAdmin(admin.ModelAdmin):
    """One-row page for the Teams webhook. The Alerts page in the reports shows the same settings to the System Admin."""
    list_display = ("__str__", "is_enabled", "minimum_level", "last_sent_at", "last_result", "updated_by", "updated_at")
    fields = ("is_enabled", "webhook_url", "minimum_level", "last_sent_at", "last_result", "updated_by", "updated_at")
    readonly_fields = ("last_sent_at", "last_result", "updated_by", "updated_at")

    def changelist_view(self, request, extra_context=None):
        TeamsAlertSetting.current()
        return super().changelist_view(request, extra_context)

    def has_add_permission(self, request):
        return not TeamsAlertSetting.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)
