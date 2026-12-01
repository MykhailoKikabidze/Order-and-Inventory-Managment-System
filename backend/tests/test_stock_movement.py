from datetime import datetime
from decimal import Decimal

from catalogue.models import Product
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from inventory.models import MovementType, Stock, StockMovement, Warehouse


class StockMovementTest(TestCase):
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

        self.stock = Stock.objects.create(
            product=self.product, warehouse=self.warehouse, quantity="1.25"
        )

        self.user = get_user_model().objects.create_user(
            username="staff",
            password="test-password",
            is_staff=True,
        )

    def create_stock_movement(self, **overrides):
        fields = {
            "stock": self.stock,
            "quantity_change": "2.5",
            "movement_type": MovementType.RECEIPT,
            "reason": "Test Reason",
            "created_by": self.user,
        }

        fields.update(**overrides)

        return StockMovement.objects.create(**fields)

    def test_valid_receipt_creation(self):
        receipt = self.create_stock_movement()

        receipt.refresh_from_db()

        self.assertEqual(receipt.stock, self.stock)
        self.assertEqual(receipt.quantity_change, Decimal("2.5"))
        self.assertEqual(receipt.movement_type, MovementType.RECEIPT)
        self.assertEqual(receipt.reason, "Test Reason")
        self.assertEqual(receipt.created_by, self.user)
        self.assertTrue(isinstance(receipt.created_at, datetime))

    def test_negative_receipt_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_stock_movement(quantity_change="-2.5")

    def test_negative_correction_accepted(self):
        stock_movement = self.create_stock_movement(
            quantity_change="-0.5", movement_type=MovementType.CORRECTION
        )

        stock_movement.refresh_from_db()

        self.assertEqual(stock_movement.quantity_change, Decimal("-0.5"))

    def test_zero_change_is_rejected(self):
        for movement_type in MovementType.values:
            with (
                self.subTest(movement_type=movement_type),
                self.assertRaises(IntegrityError),
                transaction.atomic(),
            ):
                self.create_stock_movement(
                    quantity_change="0", movement_type=movement_type
                )

    def test_unknown_movement_type_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_stock_movement(movement_type="transfer")

    def test_empty_reason_is_rejected(self):
        for reason in ("", "\t\n"):
            with (
                self.subTest(reason=reason),
                self.assertRaises(IntegrityError),
                transaction.atomic(),
            ):
                self.create_stock_movement(reason=reason)

    def test_fractional_quantity_change_when_unit_is_each(self):
        second_product = Product.objects.create(
            sku="ABC-2",
            name="Test Product 2",
            description="Test Description 2",
            base_unit="each",
            is_active=True,
        )

        second_stock = Stock.objects.create(
            product=second_product,
            warehouse=self.warehouse,
            quantity="2",
        )

        stock_movement = StockMovement(
            stock=second_stock,
            quantity_change=Decimal("2.5"),
            movement_type=MovementType.RECEIPT,
            reason="Test Reason",
            created_by=self.user,
        )

        with self.assertRaises(ValidationError) as error:
            stock_movement.full_clean()
        self.assertIn("quantity_change", error.exception.message_dict)

    def test_whole_quantity_change_when_unit_is_each(self):
        second_product = Product.objects.create(
            sku="ABC-2",
            name="Test Product 2",
            description="Test Description 2",
            base_unit="each",
            is_active=True,
        )

        second_stock = Stock.objects.create(
            product=second_product,
            warehouse=self.warehouse,
            quantity="2",
        )

        stock_movement = StockMovement(
            stock=second_stock,
            quantity_change="2",
            movement_type=MovementType.RECEIPT,
            reason="Test Reason",
            created_by=self.user,
        )

        stock_movement.full_clean()

    def test_fractial_quantity_change_when_unit_is_measured(self):
        stock_movement = StockMovement(
            stock=self.stock,
            quantity_change="2.5",
            movement_type=MovementType.RECEIPT,
            reason="Test Reason",
            created_by=self.user,
        )

        stock_movement.full_clean()
