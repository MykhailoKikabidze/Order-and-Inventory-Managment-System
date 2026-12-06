from decimal import Decimal

from catalogue.models import Product
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from inventory.models import Stock, Warehouse

from tests.factories import create_stock


class StockTest(TestCase):
    def setUp(self):
        self.product = Product.objects.create(
            sku="ABC-1",
            name="Test Product",
            description="Test Description",
            base_unit="kg",
            is_active=True,
        )

        self.warehouse = Warehouse.objects.create(
            code="WH-1",
            name="Test Warehouse",
            street="Test Street",
            city="Test City",
            postal_code="00000",
            is_active=True,
        )

    def create_stock(self, **overrides):
        fields = {
            "product": self.product,
            "warehouse": self.warehouse,
            "quantity": Decimal("1.250"),
        }

        fields.update(**overrides)

        return create_stock(**fields)

    def test_stock_can_store_fractional_quantity(self):
        stock = self.create_stock()

        stock.refresh_from_db()
        self.assertEqual(stock.quantity, Decimal("1.250"))

    def test_quantity_cannot_be_negative(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_stock(quantity=Decimal("-1.250"))

    def test_quantity_cannot_be_NaN(self):
        with self.assertRaises(ValidationError):
            self.create_stock(quantity=Decimal("NaN"))

    def test_product_warehouse_pair_is_unique(self):
        self.create_stock()

        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_stock(quantity=Decimal("13.150"))

    def test_quantity_can_be_zero(self):
        stock = self.create_stock(quantity=Decimal(0))

        stock.refresh_from_db()

        self.assertEqual(stock.quantity, 0)

    def test_product_can_have_stock_in_different_warehouses(self):
        second_warehouse = Warehouse.objects.create(
            code="WH-2",
            name="Test Warehouse 2",
            street="Test Street 2",
            city="Test City 2",
            postal_code="11111",
            is_active=True,
        )

        stock = self.create_stock()

        second_stock = self.create_stock(warehouse=second_warehouse)

        self.assertEqual(stock.product, second_stock.product)

    def test_warehouse_can_have_stock_of_different_products(self):
        second_product = Product.objects.create(
            sku="ABC-2",
            name="Test Product 2",
            description="Test Description 2",
            base_unit="each",
            is_active=True,
        )

        stock = self.create_stock()

        second_stock = self.create_stock(product=second_product, quantity=Decimal(2))

        self.assertEqual(stock.warehouse, second_stock.warehouse)

    def test_product_protect_rule(self):
        self.create_stock()

        with self.assertRaises(ProtectedError), transaction.atomic():
            self.product.delete()

    def test_warehouse_protect_rule(self):
        self.create_stock()

        with self.assertRaises(ProtectedError), transaction.atomic():
            self.warehouse.delete()

    def test_fractional_quantity_when_unit_is_each(self):
        self.product.base_unit = "each"
        self.product.save()

        stock = Stock(
            product=self.product,
            warehouse=self.warehouse,
            quantity=Decimal("1.250"),
        )

        with self.assertRaises(ValidationError) as error:
            stock.full_clean()
        self.assertIn("quantity", error.exception.message_dict)

    def test_whole_quantity_when_unit_is_each(self):
        self.product.base_unit = "each"
        self.product.save()

        stock = self.create_stock(quantity=Decimal("2.000"))
        stock.full_clean()

    def test_fractional_quantity_when_unit_is_measured(self):
        stock = self.create_stock()
        stock.full_clean()

    def test_product_with_stock_cannot_change_base_unit(self):
        self.create_stock()

        self.product.base_unit = "each"

        with self.assertRaises(ValidationError) as error:
            self.product.full_clean()
        self.assertIn("base_unit", error.exception.message_dict)

    def test_product_with_zero_stock_cannot_change_base_unit(self):
        self.create_stock(quantity=Decimal(0))
        self.product.base_unit = "each"

        with self.assertRaises(ValidationError) as error:
            self.product.full_clean()
        self.assertIn("base_unit", error.exception.message_dict)

    def test_product_with_stock_can_update_other_fields(self):
        self.create_stock()
        self.product.name = "Updated Product"

        self.product.full_clean()

    def test_product_without_stock_can_change_base_unit(self):
        self.product.base_unit = "each"

        self.product.full_clean()
