from django.contrib import admin

from .forms import OrderItemForm
from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    form = OrderItemForm


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "customer_name",
        "status",
        "warehouse__code",
        "warehouse__name",
        "currency",
        "created_at",
    )
    search_fields = (
        "customer_name",
        "customer_email",
        "customer_tax_identifier",
    )
    list_filter = ("status", "warehouse", "currency")
    readonly_fields = ("created_by",)
    inlines = (OrderItemInline,)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        return super().save_model(request, obj, form, change)
