from django.contrib import admin

from .models import Product


# Register your models here.
@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("sku", "name", "base_unit", "is_active")
    search_fields = ("sku", "name")
    list_editable = ("is_active",)

    def get_readonly_fields(self, request, obj = None):
        if obj is not None:
            return ("sku",)
        return ()

    def has_delete_permission(self, request, obj=None):
        return False
      