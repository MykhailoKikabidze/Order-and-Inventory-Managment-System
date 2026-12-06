from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower

UNIT_CHOICES = (
    ("kg", "Kilogram"),
    ("litre", "Litre"),
    ("metre", "Metre"),
    ("each", "Each"),
)


class Product(models.Model):
    sku = models.CharField(max_length=100)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    base_unit = models.CharField(max_length=10, choices=UNIT_CHOICES)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.sku} - {self.name}"

    def clean(self):
        super().clean()
        if (
            self.pk
            and Product.objects.using(self._state.db)
            .filter(pk=self.pk)
            .exclude(base_unit=self.base_unit)
            .exists()
        ):
            message = ""
            if self.stock_set.exists():
                message = "The base unit cannot be changed while stock records exist."
            elif self.orderitem_set.exists():
                message = (
                    "The base unit cannot be changed while order item records exist."
                )

            if message:
                raise ValidationError({"base_unit": message})

    class Meta:
        constraints = (
            models.UniqueConstraint(Lower("sku"), name="unique_lower_sku_ci"),
            models.CheckConstraint(
                condition=models.Q(
                    base_unit__in=[value for value, label in UNIT_CHOICES]
                ),
                name="product_valid_base_unit",
            ),
            models.CheckConstraint(
                condition=~models.Q(sku__regex=r"^\s*$"),
                name="product_sku_not_empty",
            ),
            models.CheckConstraint(
                condition=~models.Q(name__regex=r"^\s*$"),
                name="product_name_not_empty",
            ),
        )
