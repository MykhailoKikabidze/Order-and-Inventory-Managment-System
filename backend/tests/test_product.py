from catalogue.models import Product
from django.db import IntegrityError, transaction
from django.test import TestCase


class ProductTest(TestCase):
    def create_product(self, **overrides):
        fields = {
            "sku": "ABC-1",
            "name": "Test Product",
            "description": "Test Description",
            "base_unit": "kg",
            "is_active": True,
        }

        fields.update(**overrides)

        Product.objects.create(**fields)

    def test_sku_is_unique_ignoring_case(self):
        self.create_product()

        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_product(sku="abc-1")

    def test_sku_is_unique_ignoring_case_for_inactive_product(self):
        self.create_product(is_active=False)

        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_product(sku="abc-1")

    def test_invalid_base_unit_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_product(base_unit="box")

    def test_product_sku_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_product(sku="\t\n")

    def test_product_name_whitespace_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_product(name="\t\n")

    def test_product_sku_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_product(sku="")

    def test_product_name_empty_string_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_product(name="")
