from django.db import IntegrityError, transaction
from django.test import TestCase

from tests.factories import create_product


class ProductTest(TestCase):
    def test_sku_is_unique_ignoring_case(self):
        create_product()

        with self.assertRaises(IntegrityError), transaction.atomic():
            create_product(sku="abc-1")

    def test_sku_is_unique_ignoring_case_for_inactive_product(self):
        create_product(is_active=False)

        with self.assertRaises(IntegrityError), transaction.atomic():
            create_product(sku="abc-1")

    def test_invalid_base_unit_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_product(base_unit="box")

    def test_product_sku_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_product(sku="\t\n")

    def test_product_name_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_product(name="\t\n")

    def test_product_sku_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_product(sku="")

    def test_product_name_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_product(name="")
