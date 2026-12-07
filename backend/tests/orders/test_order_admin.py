from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse
from orders.models import Currency, Order, OrderItem, OrderStatus

from tests.factories import create_order, create_product, create_warehouse


class OrderAdminTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create(
            username="staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(self.user)

        self.warehouse = create_warehouse()

    def grant_permission(self, codename):
        permission = Permission.objects.get(
            content_type__app_label="orders",
            codename=codename,
        )
        self.user.user_permissions.add(permission)

    def test_created_order_uses_logged_in_user(self):
        self.grant_permission("add_order")

        another_user = get_user_model().objects.create_user(username="other")

        response = self.client.post(
            reverse("admin:orders_order_add"),
            {
                "customer_name": "Customer 1",
                "created_by": another_user.pk,
                "status": OrderStatus.DRAFT,
                "currency": Currency.USD,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Order.objects.filter(created_by=another_user).exists())
        self.assertTrue(Order.objects.filter(created_by=self.user).exists())

    def test_edit_order_preserves_original_creator(self):
        self.grant_permission("change_order")

        another_user = get_user_model().objects.create_user(username="other")

        order = create_order(user=another_user)

        response = self.client.post(
            reverse("admin:orders_order_change", args=[order.pk]),
            {
                "customer_name": "Another Customer",
                "created_by": self.user.pk,
                "status": OrderStatus.DRAFT,
                "currency": Currency.USD,
            },
        )

        self.assertEqual(response.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.customer_name, "Another Customer")
        self.assertNotEqual(order.created_by, self.user)
        self.assertEqual(order.created_by, another_user)

    def test_staff_with_permission_can_create_order_item(self):
        self.grant_permission("add_order")
        self.grant_permission("add_orderitem")

        product = create_product()

        response = self.client.post(
            reverse("admin:orders_order_add"),
            {
                "customer_name": "Customer 1",
                "status": OrderStatus.DRAFT,
                "currency": Currency.USD,
                "orderitem_set-TOTAL_FORMS": 1,
                "orderitem_set-INITIAL_FORMS": 0,
                "orderitem_set-0-product": product.pk,
                "orderitem_set-0-quantity": Decimal("1.5"),
                "orderitem_set-0-unit_price": Decimal(20),
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Order.objects.filter(
                created_by=self.user, customer_name="Customer 1"
            ).exists()
        )
        order = Order.objects.filter(
            created_by=self.user, customer_name="Customer 1"
        ).get()
        self.assertTrue(OrderItem.objects.filter(product=product, order=order).exists())

    def test_order_rejects_fractional_quantity_for_each_product(self):
        self.grant_permission("add_order")
        self.grant_permission("add_orderitem")

        product = create_product(base_unit="each")

        response = self.client.post(
            reverse("admin:orders_order_add"),
            {
                "customer_name": "Customer 1",
                "status": OrderStatus.DRAFT,
                "currency": Currency.USD,
                "orderitem_set-TOTAL_FORMS": 1,
                "orderitem_set-INITIAL_FORMS": 0,
                "orderitem_set-0-product": product.pk,
                "orderitem_set-0-quantity": Decimal("1.5"),
                "orderitem_set-0-unit_price": Decimal(20),
            },
        )

        self.assertEqual(response.status_code, 200)

        inline = response.context["inline_admin_formsets"][0]
        item_form = inline.formset.forms[0]
        self.assertFormError(
            item_form,
            "quantity",
            "Items must have a whole quantity.",
        )
        self.assertFalse(
            Order.objects.filter(
                created_by=self.user, customer_name="Customer 1"
            ).exists()
        )
        self.assertFalse(OrderItem.objects.exists())

    def test_staff_with_permission_cannot_create_item_with_inactive_product(self):
        self.grant_permission("add_order")
        self.grant_permission("add_orderitem")

        product = create_product(is_active=False)

        response = self.client.post(
            reverse("admin:orders_order_add"),
            {
                "customer_name": "Customer 1",
                "status": OrderStatus.DRAFT,
                "currency": Currency.USD,
                "orderitem_set-TOTAL_FORMS": 1,
                "orderitem_set-INITIAL_FORMS": 0,
                "orderitem_set-0-product": product.pk,
                "orderitem_set-0-quantity": Decimal("1.5"),
                "orderitem_set-0-unit_price": Decimal(20),
            },
        )

        self.assertEqual(response.status_code, 200)
        inline = response.context["inline_admin_formsets"][0]
        item_form = inline.formset.forms[0]
        self.assertFormError(
            item_form,
            "product",
            "Choose an active product.",
        )
        self.assertFalse(
            Order.objects.filter(
                created_by=self.user, customer_name="Customer 1"
            ).exists()
        )
        self.assertFalse(OrderItem.objects.exists())

    def test_edit_order_keeps_existing_inactive_product(self):
        self.grant_permission("change_order")
        self.grant_permission("change_orderitem")

        product = create_product()
        order = create_order(user=self.user)

        item = OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )

        product.is_active = False
        product.save(update_fields=["is_active"])

        response = self.client.post(
            reverse("admin:orders_order_change", args=[order.pk]),
            {
                "customer_name": "Another Customer",
                "status": OrderStatus.DRAFT,
                "currency": Currency.EUR,
                "orderitem_set-TOTAL_FORMS": 1,
                "orderitem_set-INITIAL_FORMS": 1,
                "orderitem_set-0-id": item.pk,
                "orderitem_set-0-product": product.pk,
                "orderitem_set-0-quantity": Decimal("2.5"),
                "orderitem_set-0-unit_price": Decimal(10),
            },
        )

        order.refresh_from_db()
        item.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertEqual(order.customer_name, "Another Customer")
        self.assertEqual(item.product, product)
        self.assertEqual(item.quantity, Decimal("2.5"))

    def test_cannot_change_item_to_inactive_product(self):
        self.grant_permission("change_order")
        self.grant_permission("change_orderitem")

        product = create_product()
        order = create_order(user=self.user)

        item = OrderItem.objects.create(
            product=product,
            order=order,
            quantity=Decimal("1.5"),
            unit_price=Decimal(20),
        )

        inactive_product = create_product(sku="ABC-2", is_active=False)

        response = self.client.post(
            reverse("admin:orders_order_change", args=[order.pk]),
            {
                "customer_name": "Another Customer",
                "status": OrderStatus.DRAFT,
                "currency": Currency.EUR,
                "orderitem_set-TOTAL_FORMS": 1,
                "orderitem_set-INITIAL_FORMS": 1,
                "orderitem_set-0-id": item.pk,
                "orderitem_set-0-product": inactive_product.pk,
                "orderitem_set-0-quantity": Decimal("2.5"),
                "orderitem_set-0-unit_price": Decimal(10),
            },
        )

        order.refresh_from_db()
        item.refresh_from_db()

        self.assertEqual(response.status_code, 200)
        inline = response.context["inline_admin_formsets"][0]
        item_form = inline.formset.forms[0]
        self.assertFormError(
            item_form,
            "product",
            "Choose an active product.",
        )
        self.assertEqual(order.customer_name, "Customer 1")
        self.assertEqual(item.product, product)
        self.assertEqual(item.quantity, Decimal("1.5"))

    def test_staff_with_permission_can_search_orders_by_customer_name(self):
        self.grant_permission("view_order")
        create_order(user=self.user, customer_name="John")
        create_order(user=self.user, customer_name="Mike")

        response = self.client.get(
            reverse("admin:orders_order_changelist"), {"q": "John"}
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(response, "John")
        self.assertNotContains(response, "Mike")

        self.assertEqual(
            list(
                response.context["cl"].queryset.values_list("customer_name", flat=True)
            ),
            ["John"],
        )

    def test_staff_without_permission_cannot_search_orders(self):
        create_order(user=self.user, customer_name="John")
        response = self.client.get(
            reverse("admin:orders_order_changelist"), {"q": "John"}
        )

        self.assertEqual(response.status_code, 403)

    def test_staff_with_permission_can_create_empty_draft_order(self):
        self.grant_permission("add_order")

        response = self.client.post(
            reverse("admin:orders_order_add"),
            {
                "customer_name": "Customer 1",
                "status": OrderStatus.DRAFT,
                "currency": Currency.USD,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(OrderItem.objects.count(), 0)

    def test_staff_without_permission_cannot_create_order(self):
        response = self.client.post(
            reverse("admin:orders_order_add"),
            {
                "customer_name": "Customer 1",
                "status": OrderStatus.DRAFT,
                "currency": Currency.USD,
            },
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(Order.objects.count(), 0)
