from decimal import Decimal

from catalogue.models import Product
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from inventory.models import Stock, Warehouse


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

    def test_stock_can_store_fractional_quantity(self):
        stock = Stock.objects.create(
            product=self.product,
            warehouse=self.warehouse,
            quantity="1.250",
        )

        stock.refresh_from_db()
        self.assertEqual(stock.quantity, Decimal("1.250"))

    def test_quantity_cannot_be_negative(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Stock.objects.create(
                product=self.product,
                warehouse=self.warehouse,
                quantity="-1.250",
            )

    def test_quantity_cannot_be_NaN(self):
        with self.assertRaises(ValidationError):
            Stock.objects.create(
                product=self.product,
                warehouse=self.warehouse,
                quantity=Decimal("NaN"),
            )

    def test_product_warehouse_pair_is_unique(self):
        Stock.objects.create(
            product=self.product,
            warehouse=self.warehouse,
            quantity="1.250",
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            Stock.objects.create(
                product=self.product,
                warehouse=self.warehouse,
                quantity="13.150",
            )

    def test_quantity_can_be_zero(self):
        stock = Stock.objects.create(
            product=self.product,
            warehouse=self.warehouse,
            quantity="0",
        )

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

        stock = Stock.objects.create(
            product=self.product,
            warehouse=self.warehouse,
            quantity="0",
        )

        second_stock = Stock.objects.create(
            product=self.product,
            warehouse=second_warehouse,
            quantity="0",
        )

        self.assertEqual(stock.product, second_stock.product)

    def test_warehouse_can_have_stock_of_different_products(self):
        second_product = Product.objects.create(
            sku="ABC-2",
            name="Test Product 2",
            description="Test Description 2",
            base_unit="each",
            is_active=True,
        )

        stock = Stock.objects.create(
            product=self.product, warehouse=self.warehouse, quantity="1.5"
        )

        second_stock = Stock.objects.create(
            product=second_product, warehouse=self.warehouse, quantity="55"
        )

        self.assertEqual(stock.warehouse, second_stock.warehouse)

    def test_product_protect_rule(self):
        Stock.objects.create(
            product=self.product, warehouse=self.warehouse, quantity="1.5"
        )

        with self.assertRaises(ProtectedError), transaction.atomic():
            self.product.delete()

    def test_warehouse_protect_rule(self):
        Stock.objects.create(
            product=self.product, warehouse=self.warehouse, quantity="1.5"
        )

        with self.assertRaises(ProtectedError), transaction.atomic():
            self.warehouse.delete()

    def test_fractional_quantity_when_unit_is_each(self):
        self.product.base_unit = "each"
        self.product.save()

        stock = Stock(
            product=self.product, warehouse=self.warehouse, quantity=Decimal("1.250")
        )

        with self.assertRaises(ValidationError) as error:
            stock.full_clean()
        self.assertIn("quantity", error.exception.message_dict)

    def test_whole_quantity_when_unit_is_each(self):
        self.product.base_unit = "each"
        self.product.save()

        stock = Stock(
            product=self.product,
            warehouse=self.warehouse,
            quantity=Decimal("2.000"),
        )
        stock.full_clean()

    def test_fractional_quantity_when_unit_is_measured(self):
        stock = Stock(
            product=self.product,
            warehouse=self.warehouse,
            quantity=Decimal("1.250"),
        )
        stock.full_clean()

    def test_product_with_stock_cannot_change_base_unit(self):
        Stock.objects.create(
            product=self.product, warehouse=self.warehouse, quantity="1.250"
        )

        self.product.base_unit = "each"

        with self.assertRaises(ValidationError) as error:
            self.product.full_clean()
        self.assertIn("base_unit", error.exception.message_dict)

    def test_product_with_zero_stock_cannot_change_base_unit(self):
        Stock.objects.create(
            product=self.product, warehouse=self.warehouse, quantity="0"
        )
        self.product.base_unit = "each"

        with self.assertRaises(ValidationError) as error:
            self.product.full_clean()
        self.assertIn("base_unit", error.exception.message_dict)

    def test_product_with_stock_can_update_other_fields(self):
        Stock.objects.create(
            product=self.product, warehouse=self.warehouse, quantity="1.250"
        )
        self.product.name = "Updated Product"

        self.product.full_clean()

    def test_product_without_stock_can_change_base_unit(self):
        self.product.base_unit = "each"

        self.product.full_clean()
