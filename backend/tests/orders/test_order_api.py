from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from orders.models import Order, OrderItem
from rest_framework.test import APIClient

from tests.factories import create_order, create_product


class OrderAPITest(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="staff",
            password="test-password",
            is_staff=True,
        )

        self.client = APIClient()

        self.client.force_login(self.user)

    def test_staff_can_create_draft_order_with_items(self):
        product = create_product()

        response = self.client.post(
            reverse("order-create"),
            {
                "customer_name": "Customer 1",
                "items": [
                    {
                        "product": product.pk,
                        "quantity": Decimal("1.5"),
                        "unit_price": Decimal(20),
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "draft")
        self.assertEqual(response.data["currency"], "USD")
        self.assertEqual(response.data["customer_name"], "Customer 1")
        self.assertEqual(response.data["items"][0]["product"], product.pk)
        self.assertTrue(
            Order.objects.filter(id=response.data["id"], created_by=self.user).exists()
        )

    def test_staff_can_retrieve_order_detail(self):
        product = create_product()
        order = create_order(user=self.user)
        OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )

        response = self.client.get(reverse("order-detail", args=[order.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "draft")
        self.assertEqual(response.data["currency"], "USD")
        self.assertEqual(response.data["customer_name"], "Customer 1")
        self.assertEqual(response.data["items"][0]["product"], product.pk)
        self.assertEqual(response.data["items"][0]["quantity"], "1.500")

    def test_creation_rejects_fractional_quantity_for_each_product(self):
        product = create_product(base_unit="each")

        response = self.client.post(
            reverse("order-create"),
            {
                "customer_name": "Customer 1",
                "items": [
                    {
                        "product": product.pk,
                        "quantity": Decimal("1.5"),
                        "unit_price": Decimal(20),
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("quantity", response.data["items"][0])
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(OrderItem.objects.count(), 0)

    def test_creation_rejects_duplicate_products(self):
        product = create_product()

        response = self.client.post(
            reverse("order-create"),
            {
                "customer_name": "Customer 1",
                "items": [
                    {
                        "product": product.pk,
                        "quantity": Decimal("1.5"),
                        "unit_price": Decimal(20),
                    },
                    {
                        "product": product.pk,
                        "quantity": Decimal("2.5"),
                        "unit_price": Decimal(15),
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn(
            "Each product may appear only once per order.", response.data["items"]
        )
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(OrderItem.objects.count(), 0)

    def test_non_staff_cannot_create_order(self):
        user = get_user_model().objects.create_user(
            username="some user",
            password="some password",
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse("order-create"),
            {
                "customer_name": "Customer 1",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_creation_rejects_inactive_product(self):
        product = create_product(is_active=False)

        response = self.client.post(
            reverse("order-create"),
            {
                "customer_name": "Customer 1",
                "items": [
                    {
                        "product": product.pk,
                        "quantity": Decimal("1.5"),
                        "unit_price": Decimal(20),
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("product", response.data["items"][0])
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(OrderItem.objects.count(), 0)

    def test_staff_can_create_draft_order_without_items(self):
        response = self.client.post(
            reverse("order-create"),
            {
                "customer_name": "Customer 1",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "draft")
        self.assertEqual(response.data["currency"], "USD")
        self.assertEqual(response.data["items"], [])

    def test_creation_rejects_missing_customer_name(self):
        response = self.client.post(
            reverse("order-create"),
            {
                "customer_email": "test@example.test",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("customer_name", response.data)
        self.assertEqual(Order.objects.count(), 0)
