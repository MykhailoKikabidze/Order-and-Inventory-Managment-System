from decimal import Decimal

from catalogue.models import Product
from inventory.models import Stock, Warehouse
from orders.models import Order, OrderItem


def create_product(**overrides):
    fields = {
        "sku": "ABC-1",
        "name": "Test Product",
        "description": "Test Description",
        "base_unit": "kg",
        "is_active": True,
    }

    fields.update(overrides)

    return Product.objects.create(**fields)


def create_warehouse(**overrides):
    fields = {
        "code": "WH-1",
        "name": "Warehouse 1",
        "street": "Street 1",
        "city": "City 1",
        "postal_code": "00000",
        "is_active": True,
    }

    fields.update(overrides)

    return Warehouse.objects.create(**fields)


def create_order(*, user, **overrides):
    fields = {
        "customer_name": "Customer 1",
        "created_by": user,
    }

    fields.update(overrides)
    return Order.objects.create(**fields)


def create_stock(*, product, warehouse, quantity=Decimal("1.25")):
    fields = {
        "product": product,
        "warehouse": warehouse,
        "quantity": quantity,
    }

    return Stock.objects.create(**fields)


def create_order_item(
    *, product, order, quantity=Decimal("1.5"), unit_price=Decimal(20)
):
    return OrderItem.objects.create(
        product=product,
        order=order,
        quantity=quantity,
        unit_price=unit_price,
    )
