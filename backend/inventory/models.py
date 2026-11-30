from decimal import Decimal

from catalogue.models import Product
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower


class Warehouse(models.Model):
    code = models.CharField(max_length=100)
    name = models.CharField(max_length=125)
    street = models.CharField(max_length=100)
    city = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    is_active = models.BooleanField(default=True)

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
