from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponseNotAllowed
from django.shortcuts import redirect, render
from django.urls import path

from .forms import StockMovementForm
from .models import Stock, StockMovement, Warehouse
from .services import record_stock_movement


# Register your models here.
@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "city", "is_active")
    search_fields = ("code", "name", "city", "street", "postal_code")

    def get_readonly_fields(self, request, obj=None):
        if obj is not None:
            return ("code",)
        return ()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = (
        "stock",
        "movement_type",
        "quantity_change",
        "reason",
        "created_by",
        "created_at",
    )

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False

    def get_urls(self):
        return [
            path(
                "record/",
                self.admin_site.admin_view(self.record_movement),
                name="inventory_stockmovement_record",
            ),
        ] + super().get_urls()

    def record_movement(self, request):
        if not request.user.has_perm("inventory.add_stockmovement"):
            raise PermissionDenied

        if request.method not in ["GET", "POST"]:
            return HttpResponseNotAllowed(["GET", "POST"])

        if request.method == "GET":
            context = {
                **self.admin_site.each_context(request),
                "title": "Record stock movement",
                "form": StockMovementForm(),
            }

            return render(request, "admin/inventory/stockmovement/record.html", context)

        form = StockMovementForm(request.POST)
        if form.is_valid():
            fields = {
                "product": form.cleaned_data["product"],
                "warehouse": form.cleaned_data["warehouse"],
                "movement_type": form.cleaned_data["movement_type"],
                "quantity_change": form.cleaned_data["quantity_change"],
                "reason": form.cleaned_data["reason"],
                "user": request.user,
            }
            try:
                record_stock_movement(**fields)
            except ValidationError as error:
                for msg in error.messages:
                    form.add_error(None, msg)
            else:
                messages.success(request, "Record saved.")
                return redirect("admin:inventory_stockmovement_record")

        context = {
            **self.admin_site.each_context(request),
            "title": "Record stock movement",
            "form": form,
        }

        return render(request, "admin/inventory/stockmovement/record.html", context)


@admin.register(Stock)
class StockAdmin(admin.ModelAdmin):
    list_display = ("product", "warehouse", "quantity")

    list_filter = ("product", "warehouse")

    search_fields = (
        "product__sku",
        "product__name",
        "warehouse__code",
        "warehouse__name",
        "warehouse__city",
        "warehouse__street",
        "warehouse__postal_code",
    )

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_add_permission(self, request):
        return False
