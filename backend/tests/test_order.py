from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from orders.models import Currency, Order, OrderStatus
from tests.factories import create_warehouse


class OrderTest(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="staff",
            password="test-password",
            is_staff=True,
        )

    def create_order(self, **overrides):
        fields = {
            "customer_name": "Customer 1",
            "created_by": self.user,
        }

        fields.update(overrides)
        return Order.objects.create(**fields)

    def test_order_draft_creation(self):
        order = self.create_order()

        order.refresh_from_db()

        self.assertEqual(order.status, OrderStatus.DRAFT)
        self.assertEqual(order.currency, Currency.USD)
        self.assertIsNone(order.warehouse)

    def test_invalid_order_customer_name(self):
        for name in ("", "\t\n"):
            with (
                self.subTest(name=name),
                self.assertRaises(IntegrityError),
                transaction.atomic(),
            ):
                self.create_order(customer_name=name)

    def test_invalid_order_status(self):
        for status in ("", "status"):
            with (
                self.subTest(status=status),
                self.assertRaises(IntegrityError),
                transaction.atomic(),
            ):
                self.create_order(status=status)

    def test_invalid_order_currency(self):
        for currency in ("", "JPY"):
            with (
                self.subTest(currency=currency),
                self.assertRaises(IntegrityError),
                transaction.atomic(),
            ):
                self.create_order(currency=currency)

    def test_order_draft_creation_with_warehouse(self):
        warehouse = create_warehouse()

        order = self.create_order(currency=Currency.EUR, warehouse=warehouse)

        order.refresh_from_db()

        self.assertEqual(order.currency, Currency.EUR)
        self.assertEqual(order.warehouse, warehouse)

    def test_order_reject_warehouse_deletion(self):
        warehouse = create_warehouse()

        self.create_order(warehouse=warehouse)

        with self.assertRaises(ProtectedError), transaction.atomic():
            warehouse.delete()

    def test_order_reject_user_deletion(self):
        self.create_order()

        with self.assertRaises(ProtectedError), transaction.atomic():
            self.user.delete()
