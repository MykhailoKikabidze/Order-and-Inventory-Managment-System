from decimal import Decimal

from catalogue.models import Product
from django.core.exceptions import ValidationError
from django.db import transaction

from inventory.models import Stock, StockMovement, Warehouse


@transaction.atomic
def record_stock_movement(
    *, product, warehouse, movement_type, quantity_change, reason, user
):
    product = Product.objects.select_for_update().get(pk=product.pk)
    warehouse = Warehouse.objects.select_for_update().get(pk=warehouse.pk)

    if not warehouse.is_active:
        raise ValidationError(
            {"warehouse": "Cannot record stock movements at an inactive warehouse."}
        )

    stock, _ = Stock.objects.select_for_update().get_or_create(
        product=product,
        warehouse=warehouse,
        defaults={"quantity": Decimal("0")},
    )

    movement = StockMovement(
        stock=stock,
        quantity_change=quantity_change,
        movement_type=movement_type,
        reason=reason,
        created_by=user,
    )

    movement.full_clean()

    stock.quantity += movement.quantity_change
    stock.full_clean()

    stock.save(update_fields=["quantity"])
    movement.save()
    return movement
