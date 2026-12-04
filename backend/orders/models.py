from django.conf import settings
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
