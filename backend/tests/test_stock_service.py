from decimal import Decimal

from catalogue.models import Product
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from inventory.models import MovementType, Stock, StockMovement, Warehouse
from inventory.services import record_stock_movement


class StockServiceTest(TestCase):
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

        self.user = get_user_model().objects.create_user(
            username="staff",
            password="test-password",
            is_staff=True,
        )

    def create_stock(self, quantity=Decimal("1.25")):
        return Stock.objects.create(
            product=self.product,
            warehouse=self.warehouse,
            quantity=quantity,
        )

    def test_receipt_for_existing_stock(self):
        stock = self.create_stock()

        movement = record_stock_movement(
            product=self.product,
            warehouse=self.warehouse,
            movement_type=MovementType.RECEIPT,
            quantity_change=Decimal("2.5"),
            reason="Test Reason",
            user=self.user,
        )

        stock.refresh_from_db()
        movement.refresh_from_db()

        self.assertEqual(movement.created_by, self.user)
        self.assertEqual(movement.quantity_change, Decimal("2.5"))
        self.assertEqual(stock.quantity, Decimal("3.75"))

    def test_receipt_without_existing_stock(self):
        movement = record_stock_movement(
            product=self.product,
            warehouse=self.warehouse,
            movement_type=MovementType.RECEIPT,
            quantity_change=Decimal("2.5"),
            reason="Test Reason",
            user=self.user,
        )

        movement.refresh_from_db()

        stock = Stock.objects.filter(
            product=self.product, warehouse=self.warehouse
        ).get()

        self.assertEqual(stock.quantity, Decimal("2.5"))

    def test_correction_without_existing_stock(self):
        movement = record_stock_movement(
            product=self.product,
            warehouse=self.warehouse,
            movement_type=MovementType.CORRECTION,
            quantity_change=Decimal("5"),
            reason="Test Reason",
            user=self.user,
        )

        movement.refresh_from_db()

        stock = Stock.objects.filter(
            product=self.product, warehouse=self.warehouse
        ).get()

        self.assertEqual(stock.quantity, Decimal("5"))

    def test_correction_cannot_make_stock_negative(self):
        stock = self.create_stock()

        with self.assertRaises(ValidationError):
            record_stock_movement(
                product=self.product,
                warehouse=self.warehouse,
                movement_type=MovementType.CORRECTION,
                quantity_change=Decimal("-2.0"),
                reason="Test Reason",
                user=self.user,
            )

        stock.refresh_from_db()
        self.assertFalse(StockMovement.objects.filter(stock=stock).exists())
        self.assertEqual(stock.quantity, Decimal("1.25"))

    def test_valid_negative_correction_for_existing_stock(self):
        stock = self.create_stock()

        movement = record_stock_movement(
            product=self.product,
            warehouse=self.warehouse,
            movement_type=MovementType.CORRECTION,
            quantity_change=Decimal("-0.5"),
            reason="Test Reason",
            user=self.user,
        )

        stock.refresh_from_db()
        movement.refresh_from_db()

        self.assertEqual(movement.created_by, self.user)
        self.assertEqual(movement.quantity_change, Decimal("-0.5"))
        self.assertEqual(stock.quantity, Decimal("0.75"))

    def test_correction_is_allowed_for_inactive_product(self):
        stock = self.create_stock()

        self.product.is_active = False
        self.product.save(update_fields=["is_active"])

        movement = record_stock_movement(
            product=self.product,
            warehouse=self.warehouse,
            movement_type=MovementType.CORRECTION,
            quantity_change=Decimal("-0.5"),
            reason="Test Reason",
            user=self.user,
        )

        stock.refresh_from_db()
        movement.refresh_from_db()

        self.assertEqual(movement.created_by, self.user)
        self.assertEqual(movement.quantity_change, Decimal("-0.5"))
        self.assertEqual(stock.quantity, Decimal("0.75"))

    def test_receipt_is_allowed_for_inactive_product(self):
        stock = self.create_stock()

        self.product.is_active = False
        self.product.save(update_fields=["is_active"])

        movement = record_stock_movement(
            product=self.product,
            warehouse=self.warehouse,
            movement_type=MovementType.RECEIPT,
            quantity_change=Decimal("0.5"),
            reason="Test Reason",
            user=self.user,
        )

        stock.refresh_from_db()
        movement.refresh_from_db()

        self.assertEqual(movement.created_by, self.user)
        self.assertEqual(movement.quantity_change, Decimal("0.5"))
        self.assertEqual(stock.quantity, Decimal("1.75"))

    def test_fractional_movement_on_each_product(self):
        self.product.base_unit = "each"
        self.product.save(update_fields=["base_unit"])

        stock = self.create_stock(quantity=Decimal("1"))

        with self.assertRaises(ValidationError):
            record_stock_movement(
                product=self.product,
                warehouse=self.warehouse,
                movement_type=MovementType.RECEIPT,
                quantity_change=Decimal("0.5"),
                reason="Test Reason",
                user=self.user,
            )

        with self.assertRaises(ValidationError):
            record_stock_movement(
                product=self.product,
                warehouse=self.warehouse,
                movement_type=MovementType.CORRECTION,
                quantity_change=Decimal("0.5"),
                reason="Test Reason",
                user=self.user,
            )

        stock.refresh_from_db()
        self.assertFalse(StockMovement.objects.filter(stock=stock).exists())
        self.assertEqual(stock.quantity, Decimal("1"))

    def test_negative_correction_with_no_stock(self):
        with self.assertRaises(ValidationError):
            record_stock_movement(
                product=self.product,
                warehouse=self.warehouse,
                movement_type=MovementType.CORRECTION,
                quantity_change=Decimal("-0.5"),
                reason="Test Reason",
                user=self.user,
            )

        self.assertFalse(
            Stock.objects.filter(
                product=self.product, warehouse=self.warehouse
            ).exists()
        )
        self.assertFalse(StockMovement.objects.filter(created_by=self.user).exists())

    def test_rejecting_movement_on_inactive_warehouse(self):
        stock = self.create_stock(quantity=Decimal("0"))

        self.warehouse.is_active = False
        self.warehouse.save(update_fields=["is_active"])

        for movement_type in MovementType.values:
            with (
                self.subTest(movement_type=movement_type),
                self.assertRaises(ValidationError),
            ):
                record_stock_movement(
                    product=self.product,
                    warehouse=self.warehouse,
                    movement_type=movement_type,
                    quantity_change=Decimal("0.5"),
                    reason="Test Reason",
                    user=self.user,
                )

        stock.refresh_from_db()
        self.assertEqual(stock.quantity, Decimal("0"))
        self.assertFalse(StockMovement.objects.filter(created_by=self.user).exists())
