from django.contrib import admin

from .models import Warehouse


# Register your models here.
@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "city", "is_active")
    search_fields = ("code", "name", "city", "street", "postal_code")
    list_editable = ("is_active",)

    def get_readonly_fields(self, request, obj=None):
        if obj is not None:
            return ("code",)
        return ()

    def has_delete_permission(self, request, obj=None):
        return False
