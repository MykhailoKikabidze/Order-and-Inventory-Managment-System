from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from orders.models import Currency, OrderItem, OrderStatus

from tests.factories import create_order, create_product, create_warehouse


class OrderTest(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="staff",
            password="test-password",
            is_staff=True,
        )

    def test_order_draft_creation(self):
        order = create_order(user=self.user)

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
                create_order(user=self.user, customer_name=name)

    def test_invalid_order_status(self):
        for status in ("", "status"):
            with (
                self.subTest(status=status),
                self.assertRaises(IntegrityError),
                transaction.atomic(),
            ):
                create_order(user=self.user, status=status)

    def test_invalid_order_currency(self):
        for currency in ("", "JPY"):
            with (
                self.subTest(currency=currency),
                self.assertRaises(IntegrityError),
                transaction.atomic(),
            ):
                create_order(user=self.user, currency=currency)

    def test_order_draft_creation_with_warehouse(self):
        warehouse = create_warehouse()

        order = create_order(user=self.user, currency=Currency.EUR, warehouse=warehouse)

        order.refresh_from_db()

        self.assertEqual(order.currency, Currency.EUR)
        self.assertEqual(order.warehouse, warehouse)

    def test_order_reject_warehouse_deletion(self):
        warehouse = create_warehouse()

        create_order(user=self.user, warehouse=warehouse)

        with self.assertRaises(ProtectedError), transaction.atomic():
            warehouse.delete()

    def test_order_reject_user_deletion(self):
        create_order(user=self.user)

        with self.assertRaises(ProtectedError), transaction.atomic():
            self.user.delete()


class OrderItemTest(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="staff",
            password="test-password",
            is_staff=True,
        )

    def create_order_item(self, product, order, **overrides):
        fields = {
            "product": product,
            "order": order,
            "quantity": Decimal(5),
            "unit_price": Decimal(20),
        }

        fields.update(overrides)
        return OrderItem.objects.create(**fields)

    def test_valid_order_item_creation(self):
        product = create_product(base_unit="each")
        order = create_order(user=self.user)

        self.create_order_item(product=product, order=order)

        self.assertTrue(OrderItem.objects.filter(product=product, order=order).exists())

    def test_order_item_reject_invalid_quantity(self):
        product = create_product(base_unit="each")
        order = create_order(user=self.user)

        order_item = OrderItem(
            product=product,
            order=order,
            quantity=Decimal("2.5"),
            unit_price=Decimal(20),
        )

        with self.assertRaises(ValidationError) as error:
            order_item.full_clean()

        self.assertIn("quantity", error.exception.message_dict)

    def test_order_item_accept_whole_quantity_for_each_product(self):
        product = create_product(base_unit="each")
        order = create_order(user=self.user)

        order_item = OrderItem(
            product=product,
            order=order,
            quantity=Decimal(2),
            unit_price=Decimal(20),
        )

        order_item.full_clean()

    def test_order_item_accept_fractional_quantity_for_measured_product(self):
        product = create_product()
        order = create_order(user=self.user)

        order_item = OrderItem(
            product=product,
            order=order,
            quantity=Decimal("2.5"),
            unit_price=Decimal(20),
        )

        order_item.full_clean()

    def test_order_item_reject_non_positive_quantity(self):
        product = create_product()
        order = create_order(user=self.user)

        for quantity in (Decimal(0), Decimal("-1.5")):
            with (
                self.subTest(quantity=quantity),
                self.assertRaises(IntegrityError),
                transaction.atomic(),
            ):
                self.create_order_item(product=product, order=order, quantity=quantity)

    def test_order_item_accept_zero_unit_price(self):
        product = create_product()
        order = create_order(user=self.user)
        self.create_order_item(product=product, order=order, unit_price=Decimal(0))

    def test_order_item_reject_negative_unit_price(self):
        product = create_product()
        order = create_order(user=self.user)

        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_order_item(
                product=product, order=order, unit_price=Decimal("-1.5")
            )

    def test_same_product_cannot_appear_twice_in_order(self):
        product = create_product()
        order = create_order(user=self.user)

        self.create_order_item(product=product, order=order)

        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_order_item(product=product, order=order)

    def test_product_is_allowed_in_different_orders(self):
        product = create_product()
        first_order = create_order(user=self.user)
        second_order = create_order(user=self.user)

        self.create_order_item(product=product, order=first_order)
        self.create_order_item(product=product, order=second_order)

    def test_order_item_reject_product_deletion(self):
        product = create_product()
        order = create_order(user=self.user)

        self.create_order_item(product=product, order=order)

        with self.assertRaises(ProtectedError), transaction.atomic():
            product.delete()

    def test_order_item_accept_order_deletion(self):
        product = create_product()
        order = create_order(user=self.user)

        order_item = self.create_order_item(product=product, order=order)
        item_pk = order_item.pk
        order.delete()

        self.assertFalse(OrderItem.objects.filter(pk=item_pk).exists())

    def test_order_item_blocks_change_product_base_unit(self):
        first_product = create_product()
        second_product = create_product(sku="ABC-2", base_unit="each")
        order = create_order(user=self.user)

        self.create_order_item(
            product=first_product, order=order, quantity=Decimal("1.5")
        )
        first_product.base_unit = "each"

        self.create_order_item(product=second_product, order=order, quantity=Decimal(2))
        second_product.base_unit = "kg"

        with self.assertRaises(ValidationError) as first_error:
            first_product.full_clean()

        with self.assertRaises(ValidationError) as second_error:
            second_product.full_clean()

        self.assertIn("base_unit", first_error.exception.message_dict)
        self.assertIn("base_unit", second_error.exception.message_dict)

    def test_product_with_order_item_can_update_other_fields(self):
        product = create_product()
        order = create_order(user=self.user)
        self.create_order_item(product=product, order=order)

        product.name = "Another Product"
        product.description = "Another Description"
        product.is_active = False

        product.full_clean()
