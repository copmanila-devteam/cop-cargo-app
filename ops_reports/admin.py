from django.contrib import admin

from .models import MaintenanceSetting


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
