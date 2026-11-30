from inventory.models import Warehouse
from django.db import IntegrityError, transaction
from django.test import TestCase


class WarehouseTest(TestCase):
    def test_code_is_unique_ignoring_case(self):
        test_warehouse = Warehouse(
            code="WH-1",
            name="Warehouse 1",
            street="Street 1",
            city="City 1",
            postal_code="00000",
            is_active=True,
        )
        test_warehouse.save()

        with self.assertRaises(IntegrityError), transaction.atomic():
            duplicate_warehouse = Warehouse(
                code="wh-1",
                name="Warehouse 2",
                street="Street 2",
                city="City 2",
                postal_code="11111",
                is_active=True,
            )
            duplicate_warehouse.save()

    def test_code_is_unique_ignoring_case_for_inactive_warehouse(self):
        test_warehouse = Warehouse(
            code="WH-1",
            name="Warehouse 1",
            street="Street 1",
            city="City 1",
            postal_code="00000",
            is_active=False,
        )
        test_warehouse.save()

        with self.assertRaises(IntegrityError), transaction.atomic():
            duplicate_warehouse = Warehouse(
                code="wh-1",
                name="Warehouse 2",
                street="Street 2",
                city="City 2",
                postal_code="11111",
                is_active=True,
            )
            duplicate_warehouse.save()

    def test_warehouse_code_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            test_warehouse = Warehouse(
                code="\t\n",
                name="Warehouse 1",
                street="Street 1",
                city="City 1",
                postal_code="00000",
                is_active=True,
            )
            test_warehouse.save()

    def test_warehouse_name_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            test_warehouse = Warehouse(
                code="WH-1",
                name="\t\n",
                street="Street 1",
                city="City 1",
                postal_code="00000",
                is_active=True,
            )
            test_warehouse.save()

    def test_warehouse_street_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            test_warehouse = Warehouse(
                code="WH-1",
                name="Warehouse 1",
                street="\t\n",
                city="City 1",
                postal_code="00000",
                is_active=True,
            )
            test_warehouse.save()

    def test_warehouse_city_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            test_warehouse = Warehouse(
                code="WH-1",
                name="Warehouse 1",
                street="Street 1",
                city="\t\n",
                postal_code="00000",
                is_active=True,
            )
            test_warehouse.save()

    def test_warehouse_postal_code_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            test_warehouse = Warehouse(
                code="WH-1",
                name="Warehouse 1",
                street="Street 1",
                city="City 1",
                postal_code="\t\n",
                is_active=True,
            )
            test_warehouse.save()

    def test_warehouse_code_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            test_warehouse = Warehouse(
                code="",
                name="Warehouse 1",
                street="Street 1",
                city="City 1",
                postal_code="000000",
                is_active=True,
            )
            test_warehouse.save()

    def test_warehouse_name_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            test_warehouse = Warehouse(
                code="WH-1",
                name="",
                street="Street 1",
                city="City 1",
                postal_code="000000",
                is_active=True,
            )
            test_warehouse.save()

    def test_warehouse_street_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            test_warehouse = Warehouse(
                code="WH-1",
                name="Warehouse 1",
                street="",
                city="City 1",
                postal_code="000000",
                is_active=True,
            )
            test_warehouse.save()

    def test_warehouse_city_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            test_warehouse = Warehouse(
                code="WH-1",
                name="Warehouse 1",
                street="Street 1",
                city="",
                postal_code="000000",
                is_active=True,
            )
            test_warehouse.save()

    def test_warehouse_postal_code_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            test_warehouse = Warehouse(
                code="WH-1",
                name="Warehouse 1",
                street="Street 1",
                city="City 1",
                postal_code="",
                is_active=True,
            )
            test_warehouse.save()
