from decimal import Decimal

from catalogue.models import Product
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import connection, models
from django.db.models.functions import Lower


class Warehouse(models.Model):
    code = models.CharField(max_length=100)
    name = models.CharField(max_length=125)
    street = models.CharField(max_length=100)
    city = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.code} - {self.name}"

    def clean(self):
        super().clean()

        if self.pk is not None and not self.is_active:
            active_warehouse = type(self).objects.filter(pk=self.pk, is_active=True)

            if connection.in_atomic_block:
                active_warehouse = active_warehouse.select_for_update()

            was_active = active_warehouse.exists()

            if was_active and self.stock_set.filter(quantity__gt=0).exists():
                raise ValidationError(
                    {"is_active": "Cannot deactivate a warehouse with nonzero stock."}
                )

    class Meta:
        constraints = (
            models.UniqueConstraint(Lower("code"), name="unique_lower_code_ci"),
            models.CheckConstraint(
                condition=~models.Q(code__regex=r"^\s*$"),
                name="warehouse_code_not_empty",
            ),
            models.CheckConstraint(
                condition=~models.Q(name__regex=r"^\s*$"),
                name="warehouse_name_not_empty",
            ),
            models.CheckConstraint(
                condition=~models.Q(street__regex=r"^\s*$"),
                name="warehouse_street_not_empty",
            ),
            models.CheckConstraint(
                condition=~models.Q(city__regex=r"^\s*$"),
                name="warehouse_city_not_empty",
            ),
            models.CheckConstraint(
                condition=~models.Q(postal_code__regex=r"^\s*$"),
                name="warehouse_postal_code_not_empty",
            ),
        )


class Stock(models.Model):
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT)
    quantity = models.DecimalField(max_digits=12, decimal_places=3)

    def __str__(self) -> str:
        return f"Warehouse: {self.warehouse}, Product: {self.product}"

    def clean(self):
        super().clean()
        if (
            isinstance(self.quantity, Decimal)
            and self.quantity.is_finite()
            and self.quantity != self.quantity.to_integral_value()
            and Product.objects.filter(pk=self.product_id, base_unit="each").exists()
        ):
            raise ValidationError({"quantity": "Items must have a whole quantity."})

    class Meta:
        constraints = (
            models.UniqueConstraint(
                fields=["product", "warehouse"],
                name="unique_product_warehouse",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gte=0),
                name="stock_quantity_non_negative",
            ),
        )


class MovementType(models.TextChoices):
    RECEIPT = "receipt", "Receipt"
    CORRECTION = "correction", "Correction"


class StockMovement(models.Model):
    stock = models.ForeignKey(Stock, on_delete=models.PROTECT)
    quantity_change = models.DecimalField(max_digits=12, decimal_places=3)
    movement_type = models.CharField(choices=MovementType.choices, max_length=10)
    reason = models.TextField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        super().clean()
        if (
            isinstance(self.quantity_change, Decimal)
            and self.quantity_change.is_finite()
            and self.quantity_change != self.quantity_change.to_integral_value()
            and Stock.objects.filter(
                pk=self.stock_id, product__base_unit="each"
            ).exists()
        ):
            raise ValidationError(
                {"quantity_change": "Movement must have a whole quantity."}
            )

    class Meta:
        constraints = (
            models.CheckConstraint(
                condition=models.Q(movement_type__in=MovementType.values),
                name="stock_movement_valid_movement_type",
            ),
            models.CheckConstraint(
                condition=~models.Q(quantity_change=0),
                name="stock_movement_quantity_change_not_zero",
            ),
            models.CheckConstraint(
                condition=~models.Q(movement_type="receipt")
                | models.Q(quantity_change__gt=0),
                name="stock_movement_receipt_positive",
            ),
            models.CheckConstraint(
                condition=~models.Q(reason__regex=r"^\s*$"),
                name="stock_movement_reason_not_empty",
            ),
        )
