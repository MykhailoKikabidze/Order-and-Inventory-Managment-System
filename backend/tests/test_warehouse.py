from django.db import IntegrityError, transaction
from django.test import TestCase
from catalogue.models import Product
from inventory.models import Warehouse, Stock
from decimal import Decimal
from django.core.exceptions import ValidationError


class WarehouseTest(TestCase):
    def create_warehouse(self, **overrides):
        fields = {
            "code": "WH-1",
            "name": "Warehouse 1",
            "street": "Street 1",
            "city": "City 1",
            "postal_code": "00000",
            "is_active": True,
        }

        fields.update(**overrides)

        return Warehouse.objects.create(**fields)

    def test_code_is_unique_ignoring_case(self):
        self.create_warehouse()

        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_warehouse(code="wh-1")

    def test_code_is_unique_ignoring_case_for_inactive_warehouse(self):
        self.create_warehouse(is_active=False)

        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_warehouse(code="wh-1")

    def test_warehouse_code_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_warehouse(code="\t\n")

    def test_warehouse_name_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_warehouse(name="\t\n")

    def test_warehouse_street_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_warehouse(street="\t\n")

    def test_warehouse_city_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_warehouse(city="\t\n")

    def test_warehouse_postal_code_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_warehouse(postal_code="\t\n")

    def test_warehouse_code_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_warehouse(code="")

    def test_warehouse_name_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_warehouse(name="")

    def test_warehouse_street_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_warehouse(street="")

    def test_warehouse_city_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_warehouse(city="")

    def test_warehouse_postal_code_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_warehouse(postal_code="")

    def test_rejecting_warehouse_deactivation_when_has_a_nonzero_stock(self):
        product = Product.objects.create(
            sku="ABC-1",
            name="Test Product",
            description="Test Description",
            base_unit="kg",
            is_active=True,
        )

        warehouse = self.create_warehouse()

        Stock.objects.create(
            product=product, warehouse=warehouse, quantity=Decimal("1.2")
        )

        warehouse.is_active = False

        with self.assertRaises(ValidationError) as error:
            warehouse.full_clean()

        self.assertIn("is_active", error.exception.message_dict)

    def test_confirming_warehouse_deactivation_when_has_a_zero_stock(self):
        product = Product.objects.create(
            sku="ABC-1",
            name="Test Product",
            description="Test Description",
            base_unit="kg",
            is_active=True,
        )

        warehouse = self.create_warehouse()

        Stock.objects.create(
            product=product, warehouse=warehouse, quantity=Decimal("0")
        )

        warehouse.is_active = False

        warehouse.full_clean()
