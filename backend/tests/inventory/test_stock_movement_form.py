from decimal import Decimal

from django.test import TestCase
from inventory.forms import StockMovementForm
from inventory.models import MovementType

from tests.factories import create_product, create_warehouse


class StockMovementFormTest(TestCase):
    def setUp(self):
        self.product = create_product()

        self.warehouse = create_warehouse()

    def test_valid_form(self):
        for movement_type in MovementType.values:
            with self.subTest(movement_type=movement_type):
                form = StockMovementForm(
                    data={
                        "product": self.product.pk,
                        "warehouse": self.warehouse.pk,
                        "movement_type": movement_type,
                        "quantity_change": Decimal("1.2"),
                        "reason": "Test Reason",
                    }
                )

                self.assertTrue(form.is_valid(), form.errors)
                self.assertEqual(form.cleaned_data["product"], self.product)

    def test_inactive_product_form(self):
        self.product.is_active = False
        self.product.save(update_fields=["is_active"])

        for movement_type in MovementType.values:
            with self.subTest(movement_type=movement_type):
                form = StockMovementForm(
                    data={
                        "product": self.product.pk,
                        "warehouse": self.warehouse.pk,
                        "movement_type": movement_type,
                        "quantity_change": Decimal("1.2"),
                        "reason": "Test Reason",
                    }
                )

                self.assertTrue(form.is_valid(), form.errors)
                self.assertEqual(form.cleaned_data["product"], self.product)

    def test_inactive_warehouse_form(self):
        self.warehouse.is_active = False
        self.warehouse.save(update_fields=["is_active"])

        for movement_type in MovementType.values:
            with self.subTest(movement_type=movement_type):
                form = StockMovementForm(
                    data={
                        "product": self.product.pk,
                        "warehouse": self.warehouse.pk,
                        "movement_type": movement_type,
                        "quantity_change": Decimal("1.2"),
                        "reason": "Test Reason",
                    }
                )

                self.assertFalse(form.is_valid(), form.errors)
                self.assertIn("warehouse", form.errors)
