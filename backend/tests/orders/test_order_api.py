from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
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

    def grant_permission(self, codename):
        permission = Permission.objects.get(
            content_type__app_label="orders",
            codename=codename,
        )
        self.user.user_permissions.add(permission)

    def test_staff_can_create_draft_order_with_items(self):
        self.grant_permission("add_order")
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
        self.grant_permission("view_order")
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
        self.grant_permission("add_order")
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
        self.grant_permission("add_order")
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

    def test_creation_rejects_inactive_product(self):
        self.grant_permission("add_order")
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
        self.grant_permission("add_order")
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
        self.grant_permission("add_order")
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

    def test_patch_updates_customer_details_and_preserves_omitted_items(self):
        self.grant_permission("change_order")
        product = create_product()
        order = create_order(user=self.user)
        OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )

        response = self.client.patch(
            reverse("order-detail", args=[order.pk]),
            {"customer_name": "Another Customer"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["customer_name"], "Another Customer")
        self.assertEqual(response.data["items"][0]["product"], product.pk)
        self.assertEqual(response.data["items"][0]["quantity"], "1.500")
        self.assertEqual(response.data["items"][0]["unit_price"], "20.00")

    def test_patch_with_empty_items_removes_all_items(self):
        self.grant_permission("change_order")
        product = create_product()
        order = create_order(user=self.user)
        OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )

        response = self.client.patch(
            reverse("order-detail", args=[order.pk]),
            {
                "customer_name": "Another Customer",
                "items": [],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["customer_name"], "Another Customer")
        self.assertEqual(response.data["items"], [])
        self.assertEqual(OrderItem.objects.count(), 0)

    def test_patch_replaces_order_items_with_submitted_list(self):
        self.grant_permission("change_order")
        product = create_product()
        new_product = create_product(sku="ABC-2")
        order = create_order(user=self.user)
        OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )

        response = self.client.patch(
            reverse("order-detail", args=[order.pk]),
            {
                "customer_name": "Another Customer",
                "items": [
                    {
                        "product": new_product.pk,
                        "quantity": Decimal("2.5"),
                        "unit_price": Decimal(15),
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["items"]), 1)
        self.assertEqual(response.data["items"][0]["product"], new_product.pk)
        self.assertEqual(
            list(order.orderitem_set.values_list("product_id", flat=True)),
            [new_product.pk],
        )

    def test_patch_allows_existing_inactive_product_to_remain(self):
        self.grant_permission("change_order")
        product = create_product()
        order = create_order(user=self.user)
        OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )

        product.is_active = False
        product.save(update_fields=["is_active"])

        response = self.client.patch(
            reverse("order-detail", args=[order.pk]),
            {
                "customer_name": "Another Customer",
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

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["items"][0]["product"], product.pk)
        self.assertEqual(
            list(order.orderitem_set.values_list("product_id", flat=True)),
            [product.pk],
        )

    def test_patch_rejects_adding_inactive_product(self):
        self.grant_permission("change_order")
        product = create_product()
        inactive_product = create_product(sku="ABC-2", is_active=False)
        order = create_order(user=self.user)
        OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )

        response = self.client.patch(
            reverse("order-detail", args=[order.pk]),
            {
                "customer_name": "Another Customer",
                "items": [
                    {
                        "product": inactive_product.pk,
                        "quantity": Decimal("2.5"),
                        "unit_price": Decimal(10),
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("product", response.data["items"][0])
        self.assertTrue(
            Order.objects.filter(id=order.pk, customer_name="Customer 1").exists()
        )
        self.assertEqual(
            list(order.orderitem_set.values_list("product_id", flat=True)),
            [product.pk],
        )

    def test_patch_rejects_item_missing_quantity(self):
        self.grant_permission("change_order")
        product = create_product()
        new_product = create_product(sku="ABC-2")
        order = create_order(user=self.user)
        OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )

        response = self.client.patch(
            reverse("order-detail", args=[order.pk]),
            {
                "items": [
                    {
                        "product": new_product.pk,
                        "unit_price": Decimal(10),
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("quantity", response.data["items"][0])
        self.assertEqual(
            list(order.orderitem_set.values_list("product_id", flat=True)),
            [product.pk],
        )

    def test_patch_rejects_item_missing_product(self):
        self.grant_permission("change_order")
        product = create_product()
        order = create_order(user=self.user)
        OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )

        response = self.client.patch(
            reverse("order-detail", args=[order.pk]),
            {
                "items": [
                    {
                        "quantity": Decimal("2.5"),
                        "unit_price": Decimal(10),
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("product", response.data["items"][0])
        self.assertEqual(
            list(order.orderitem_set.values_list("quantity", flat=True)),
            [Decimal("1.5")],
        )

    def test_patch_rejects_item_missing_unit_price(self):
        self.grant_permission("change_order")
        product = create_product()
        new_product = create_product(sku="ABC-2")
        order = create_order(user=self.user)
        OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )

        response = self.client.patch(
            reverse("order-detail", args=[order.pk]),
            {
                "items": [
                    {
                        "product": new_product.pk,
                        "quantity": Decimal("2.5"),
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("unit_price", response.data["items"][0])
        self.assertEqual(
            list(order.orderitem_set.values_list("product_id", flat=True)),
            [product.pk],
        )

    def test_patch_updates_existing_item_quantity_and_price(self):
        self.grant_permission("change_order")
        product = create_product()
        order = create_order(user=self.user)
        item = OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )

        response = self.client.patch(
            reverse("order-detail", args=[order.pk]),
            {
                "items": [
                    {
                        "product": product.pk,
                        "quantity": Decimal("2.5"),
                        "unit_price": Decimal(10),
                    },
                ],
            },
            format="json",
        )
        item.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["items"][0]["quantity"], "2.500")
        self.assertEqual(response.data["items"][0]["unit_price"], "10.00")
        self.assertEqual(order.orderitem_set.count(), 1)
        self.assertEqual(item.quantity, Decimal("2.5"))
        self.assertEqual(item.unit_price, Decimal(10))

    def test_patch_rejects_duplicate_products(self):
        self.grant_permission("change_order")
        product = create_product()
        order = create_order(user=self.user)
        OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )

        response = self.client.patch(
            reverse("order-detail", args=[order.pk]),
            {
                "items": [
                    {
                        "product": product.pk,
                        "quantity": Decimal("1.5"),
                        "unit_price": Decimal(20),
                    },
                    {
                        "product": product.pk,
                        "quantity": Decimal("2.5"),
                        "unit_price": Decimal(10),
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("items", response.data)
        self.assertEqual(OrderItem.objects.count(), 1)
        item = OrderItem.objects.filter(order=order).get()
        self.assertEqual(item.product, product)
        self.assertEqual(item.quantity, Decimal("1.5"))
        self.assertEqual(item.unit_price, Decimal(20))

    def test_patch_reconciles_multiple_order_items(self):
        self.grant_permission("change_order")
        first_product = create_product()
        second_product = create_product(sku="ABC-2")
        third_product = create_product(sku="ABC-3")
        order = create_order(user=self.user)
        item = OrderItem.objects.create(
            product=first_product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )
        OrderItem.objects.create(
            product=second_product,
            order=order,
            quantity=Decimal("2.5"),
            unit_price=Decimal(30),
        )

        response = self.client.patch(
            reverse("order-detail", args=[order.pk]),
            {
                "items": [
                    {
                        "product": first_product.pk,
                        "quantity": Decimal("0.5"),
                        "unit_price": Decimal(10),
                    },
                    {
                        "product": third_product.pk,
                        "quantity": Decimal("3.5"),
                        "unit_price": Decimal(40),
                    },
                ],
            },
            format="json",
        )
        order.refresh_from_db()
        item.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(
            list(order.orderitem_set.values_list("product_id", flat=True)),
            [first_product.pk, third_product.pk],
        )
        self.assertEqual(item.quantity, Decimal("0.5"))
        self.assertEqual(item.unit_price, Decimal(10))
        new_item = order.orderitem_set.get(product=third_product)
        self.assertEqual(new_item.quantity, Decimal("3.5"))
        self.assertEqual(new_item.unit_price, Decimal(40))

    def test_non_staff_cannot_update_order(self):
        user = get_user_model().objects.create_user(
            username="some user",
            password="some password",
        )
        user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="orders",
                codename="change_order",
            )
        )

        self.client.force_login(user)
        order = create_order(user=self.user)

        response = self.client.patch(
            reverse("order-detail", args=[order.pk]),
            {
                "customer_name": "Another Customer",
            },
            format="json",
        )

        order.refresh_from_db()

        self.assertEqual(response.status_code, 403)
        self.assertEqual(order.customer_name, "Customer 1")

    def test_patch_rejects_fractional_each_quantity_without_changes(self):
        self.grant_permission("change_order")
        product = create_product(base_unit="each")
        order = create_order(user=self.user)
        item = OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal(2),
            unit_price=Decimal(30),
        )

        response = self.client.patch(
            reverse("order-detail", args=[order.pk]),
            {
                "customer_name": "Another Customer",
                "items": [
                    {
                        "product": product.pk,
                        "quantity": Decimal("2.5"),
                        "unit_price": Decimal(30),
                    },
                ],
            },
            format="json",
        )

        order.refresh_from_db()
        item.refresh_from_db()

        self.assertEqual(response.status_code, 400)
        self.assertIn("quantity", response.data["items"][0])
        self.assertEqual(order.customer_name, "Customer 1")
        self.assertEqual(item.quantity, Decimal(2))

    def test_patch_rolls_back_order_and_items_when_item_creation_fails(self):
        self.grant_permission("change_order")
        product = create_product()
        new_product = create_product(sku="ABC-2")
        order = create_order(user=self.user)
        item = OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )

        with (
            patch(
                "orders.serializers.OrderItem.objects.create",
                side_effect=RuntimeError("Write failed."),
            ),
            self.assertRaises(RuntimeError),
        ):
            self.client.patch(
                reverse("order-detail", args=[order.pk]),
                {
                    "customer_name": "Another Customer",
                    "items": [
                        {
                            "product": product.pk,
                            "quantity": Decimal("3.5"),
                            "unit_price": Decimal(5),
                        },
                        {
                            "product": new_product.pk,
                            "quantity": Decimal("2.5"),
                            "unit_price": Decimal(30),
                        },
                    ],
                },
                format="json",
            )

        order.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(order.customer_name, "Customer 1")
        self.assertEqual(item.quantity, Decimal("1.5"))
        self.assertEqual(item.unit_price, Decimal(20))
        self.assertEqual(
            list(order.orderitem_set.values_list("product_id", flat=True)),
            [product.pk],
        )

    def test_staff_without_add_order_permission_cannot_create_order(self):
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

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(OrderItem.objects.count(), 0)

    def test_staff_without_view_order_permission_cannot_retrieve_order(self):
        product = create_product()
        order = create_order(user=self.user)
        OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )

        response = self.client.get(reverse("order-detail", args=[order.pk]))

        self.assertEqual(response.status_code, 403)

    def test_staff_without_change_order_permission_cannot_update_order(self):
        order = create_order(user=self.user)

        response = self.client.patch(
            reverse("order-detail", args=[order.pk]),
            {
                "customer_name": "Another Customer",
            },
            format="json",
        )

        order.refresh_from_db()

        self.assertEqual(response.status_code, 403)
        self.assertEqual(order.customer_name, "Customer 1")

    def test_unauthenticated_user_cannot_access_order_endpoints(self):
        anonymous_client = APIClient()

        product = create_product()
        order = create_order(user=self.user)

        response_get = anonymous_client.get(reverse("order-detail", args=[order.pk]))
        response_post = anonymous_client.post(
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
        response_patch = anonymous_client.patch(
            reverse("order-detail", args=[order.pk]),
            {
                "customer_name": "Another Customer",
            },
            format="json",
        )

        self.assertEqual(response_get.status_code, 403)
        self.assertEqual(response_post.status_code, 403)
        self.assertEqual(response_patch.status_code, 403)

    def test_non_staff_with_add_order_permission_cannot_create_order(self):
        non_staff_user = get_user_model().objects.create_user(
            username="some user", password="some password"
        )
        self.client.force_login(non_staff_user)

        non_staff_user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="orders",
                codename="add_order",
            )
        )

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

        self.assertEqual(response.status_code, 403)
