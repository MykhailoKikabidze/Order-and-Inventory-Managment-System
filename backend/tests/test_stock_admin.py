from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse
from inventory.models import Stock
from tests.factories import create_product, create_warehouse


class StockAdminTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(self.user)
        self.create_test_data()

    def grant_permission(self, codename):
        permission = Permission.objects.get(
            content_type__app_label="inventory",
            codename=codename,
        )
        self.user.user_permissions.add(permission)

    def create_test_data(self):
        self.first_product = create_product()
        self.first_warehouse = create_warehouse(city="Oxford")
        self.second_warehouse = create_warehouse(
            code="WH-2",
            name="Warehouse 2",
            street="Street 2",
            city="Bristol",
            postal_code="11111",
        )

        self.first_stock = Stock.objects.create(
            product=self.first_product,
            warehouse=self.first_warehouse,
            quantity=Decimal("2.5"),
        )

        Stock.objects.create(
            product=self.first_product,
            warehouse=self.second_warehouse,
            quantity=Decimal("1.5"),
        )

        self.second_product = create_product(
            sku="ABC-2",
            name="Test Product 2",
            description="Test Description 2",
            base_unit="kg",
        )

        Stock.objects.create(
            product=self.second_product,
            warehouse=self.first_warehouse,
            quantity=Decimal("1.7"),
        )

    def test_staff_with_permission_can_search_stock(self):
        self.grant_permission("view_stock")

        response = self.client.get(
            reverse("admin:inventory_stock_changelist"),
            {"q": "ABC-1 Oxford"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context["cl"].queryset.values_list("pk", flat=True)),
            [self.first_stock.pk],
        )
        self.assertContains(response, "2.500")

    def test_staff_with_permission_can_filter_stock(self):
        self.grant_permission("view_stock")

        response = self.client.get(
            reverse("admin:inventory_stock_changelist"),
            {
                "product__id__exact": self.first_product.pk,
                "warehouse__id__exact": self.first_warehouse.pk,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context["cl"].queryset.values_list("pk", flat=True)),
            [self.first_stock.pk],
        )

    def test_staff_without_permission_cannot_see_stock(self):
        response = self.client.get(reverse("admin:inventory_stock_changelist"))

        self.assertEqual(response.status_code, 403)

    def test_staff_with_permission_cannot_add_stock(self):
        self.grant_permission("add_stock")

        response = self.client.post(reverse("admin:inventory_stock_add"))

        self.assertEqual(response.status_code, 403)

    def test_staff_with_permission_cannot_change_stock(self):
        self.grant_permission("change_stock")

        response = self.client.post(
            reverse("admin:inventory_stock_change", args=[self.first_stock.pk])
        )

        self.assertEqual(response.status_code, 403)

    def test_staff_with_permission_cannot_delete_stock(self):
        self.grant_permission("delete_stock")

        response = self.client.post(
            reverse("admin:inventory_stock_delete", args=[self.first_stock.pk]),
            {"post": "yes"},
        )

        self.assertEqual(response.status_code, 403)
