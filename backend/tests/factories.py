from catalogue.models import Product
from inventory.models import Warehouse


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
