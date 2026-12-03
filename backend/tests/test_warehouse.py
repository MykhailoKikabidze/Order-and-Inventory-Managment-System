from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from inventory.models import Stock
from tests.factories import create_product, create_warehouse


class WarehouseTest(TestCase):
    def test_code_is_unique_ignoring_case(self):
        create_warehouse()

        with self.assertRaises(IntegrityError), transaction.atomic():
            create_warehouse(code="wh-1")

    def test_code_is_unique_ignoring_case_for_inactive_warehouse(self):
        create_warehouse(is_active=False)

        with self.assertRaises(IntegrityError), transaction.atomic():
            create_warehouse(code="wh-1")

    def test_warehouse_code_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_warehouse(code="\t\n")

    def test_warehouse_name_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_warehouse(name="\t\n")

    def test_warehouse_street_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_warehouse(street="\t\n")

    def test_warehouse_city_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_warehouse(city="\t\n")

    def test_warehouse_postal_code_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_warehouse(postal_code="\t\n")

    def test_warehouse_code_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_warehouse(code="")

    def test_warehouse_name_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_warehouse(name="")

    def test_warehouse_street_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_warehouse(street="")

    def test_warehouse_city_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_warehouse(city="")

    def test_warehouse_postal_code_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_warehouse(postal_code="")

    def test_rejecting_warehouse_deactivation_when_has_a_nonzero_stock(self):
        product = create_product()
        warehouse = create_warehouse()

        Stock.objects.create(
            product=product, warehouse=warehouse, quantity=Decimal("1.2")
        )

        warehouse.is_active = False

        with self.assertRaises(ValidationError) as error:
            warehouse.full_clean()

        self.assertIn("is_active", error.exception.message_dict)

    def test_confirming_warehouse_deactivation_when_has_a_zero_stock(self):
        product = create_product()
        warehouse = create_warehouse()

        Stock.objects.create(product=product, warehouse=warehouse, quantity=Decimal(0))

        warehouse.is_active = False

        warehouse.full_clean()
