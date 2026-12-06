from decimal import Decimal

from catalogue.models import Product
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from inventory.models import Warehouse


class OrderStatus(models.TextChoices):
    DRAFT = "draft", "Draft"


class Currency(models.TextChoices):
    USD = "USD", "USD"
    EUR = "EUR", "EUR"


class Order(models.Model):
    customer_name = models.CharField(max_length=100)
    customer_email = models.EmailField(max_length=254, blank=True)
    customer_phone = models.CharField(max_length=32, blank=True)
    customer_tax_identifier = models.CharField(max_length=50, blank=True)

    delivery_building_number = models.CharField(max_length=30, blank=True)
    delivery_street = models.CharField(max_length=100, blank=True)
    delivery_city = models.CharField(max_length=100, blank=True)
    delivery_country = models.CharField(max_length=100, blank=True)
    delivery_postal_code = models.CharField(max_length=20, blank=True)

    status = models.CharField(
        choices=OrderStatus.choices, max_length=10, default=OrderStatus.DRAFT
    )
    currency = models.CharField(
        choices=Currency.choices, max_length=3, default=Currency.USD
    )

    warehouse = models.ForeignKey(
        Warehouse, null=True, blank=True, on_delete=models.PROTECT
    )
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = (
            models.CheckConstraint(
                condition=~models.Q(customer_name__regex=r"^\s*$"),
                name="order_customer_name_not_empty",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=OrderStatus.values),
                name="order_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(currency__in=Currency.values),
                name="order_currency_valid",
            ),
        )


class OrderItem(models.Model):
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    order = models.ForeignKey(Order, on_delete=models.CASCADE)
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)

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
            models.CheckConstraint(
                condition=models.Q(unit_price__gte=0),
                name="order_item_unit_price_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name="order_item_quantity_greater_than_zero",
            ),
            models.UniqueConstraint(
                fields=["product", "order"],
                name="unique_product_order",
            ),
        )
