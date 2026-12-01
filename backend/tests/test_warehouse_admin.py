from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse
from catalogue.models import Product
from inventory.models import Stock, Warehouse


def create_warehouses():
    Warehouse.objects.create(
        code="WH-1",
        name="Central",
        street="Maple Road",
        city="Oxford",
        postal_code="00000",
        is_active=True,
    )
    Warehouse.objects.create(
        code="CX-2",
        name="Harbor",
        street="Birch Lane",
        city="Bristol",
        postal_code="99999",
        is_active=True,
    )


class WarehouseAdminTests(TestCase):
    def setUp(self) -> None:
        admin_user = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="test-password",
        )
        self.client.force_login(admin_user)

    def test_superuser_can_search_warehouse(self):
        create_warehouses()

        response_code = self.client.get(
            reverse("admin:inventory_warehouse_changelist"), {"q": "WH-1"}
        )

        response_name = self.client.get(
            reverse("admin:inventory_warehouse_changelist"), {"q": "Central"}
        )

        response_street = self.client.get(
            reverse("admin:inventory_warehouse_changelist"), {"q": "Maple Road"}
        )

        response_city = self.client.get(
            reverse("admin:inventory_warehouse_changelist"), {"q": "Oxford"}
        )

        response_postal_code = self.client.get(
            reverse("admin:inventory_warehouse_changelist"), {"q": "00000"}
        )

        self.assertEqual(response_code.status_code, 200)
        self.assertEqual(
            list(response_code.context["cl"].queryset.values_list("code", flat=True)),
            ["WH-1"],
        )

        self.assertContains(response_name, "WH-1")
        self.assertNotContains(response_name, "CX-2")

        self.assertContains(response_street, "WH-1")
        self.assertNotContains(response_street, "CX-2")

        self.assertContains(response_city, "WH-1")
        self.assertNotContains(response_city, "CX-2")

        self.assertContains(response_postal_code, "WH-1")
        self.assertNotContains(response_postal_code, "CX-2")

    def test_existing_warehouse_code_cannot_be_changed_in_admin(self):
        warehouse = Warehouse.objects.create(
            code="WH-1",
            name="Central",
            street="Maple Road",
            city="Oxford",
            postal_code="00000",
            is_active=True,
        )

        response = self.client.post(
            reverse("admin:inventory_warehouse_change", args=[warehouse.pk]),
            {
                "code": "CX-2",
                "name": "Harbor",
                "street": "Birch Lane",
                "city": "Bristol",
                "postal_code": "99999",
                "is_active": "on",
                "_save": "Save",
            },
        )

        self.assertEqual(response.status_code, 302)
        warehouse.refresh_from_db()
        self.assertEqual(warehouse.code, "WH-1")
        self.assertEqual(warehouse.name, "Harbor")
        self.assertEqual(warehouse.street, "Birch Lane")
        self.assertEqual(warehouse.city, "Bristol")
        self.assertEqual(warehouse.postal_code, "99999")

    def test_warehouse_cannot_be_deleted_in_admin(self):
        warehouse = Warehouse.objects.create(
            code="WH-1",
            name="Central",
            street="Maple Road",
            city="Oxford",
            postal_code="00000",
            is_active=True,
        )

        response = self.client.post(
            reverse("admin:inventory_warehouse_delete", args=[warehouse.pk]),
            {"post": "yes"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Warehouse.objects.filter(code="WH-1").exists())


class WarehouseAdminPermissionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(self.user)

    def grant_permission(self, codename):
        permission = Permission.objects.get(
            content_type__app_label="inventory",
            codename=codename,
        )
        self.user.user_permissions.add(permission)

    def test_staff_without_permission_cannot_add_warehouse(self):
        response = self.client.get(reverse("admin:inventory_warehouse_add"))

        self.assertEqual(response.status_code, 403)

    def test_staff_with_permission_can_add_warehouse(self):
        self.grant_permission("add_warehouse")

        response = self.client.post(
            reverse("admin:inventory_warehouse_add"),
            {
                "code": "WH-1",
                "name": "Central",
                "street": "Maple Road",
                "city": "Oxford",
                "postal_code": "00000",
                "is_active": "on",
                "_save": "Save",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(Warehouse.objects.filter(code="WH-1").exists())

    def test_staff_with_permission_can_deactivate_warehouse(self):
        self.grant_permission("change_warehouse")

        warehouse = Warehouse.objects.create(
            code="WH-1",
            name="Central",
            street="Maple Road",
            city="Oxford",
            postal_code="00000",
            is_active=True,
        )

        response = self.client.post(
            reverse("admin:inventory_warehouse_change", args=[warehouse.pk]),
            {
                "name": "Harbor",
                "street": "Birch Lane",
                "city": "Bristol",
                "postal_code": "99999",
                "_save": "Save",
            },
        )

        self.assertEqual(response.status_code, 302)
        warehouse.refresh_from_db()
        self.assertFalse(warehouse.is_active)
        self.assertEqual(warehouse.name, "Harbor")
        self.assertEqual(warehouse.street, "Birch Lane")
        self.assertEqual(warehouse.city, "Bristol")
        self.assertEqual(warehouse.postal_code, "99999")

    def test_staff_cannot_deactivate_warehouse_with_nonzero_stock(self):
        self.grant_permission("change_warehouse")

        product = Product.objects.create(
            sku="ABC-1",
            name="Test Product",
            base_unit="kg",
        )
        warehouse = Warehouse.objects.create(
            code="WH-1",
            name="Central",
            street="Maple Road",
            city="Oxford",
            postal_code="00000",
            is_active=True,
        )
        Stock.objects.create(
            product=product,
            warehouse=warehouse,
            quantity="1.250",
        )

        response = self.client.post(
            reverse("admin:inventory_warehouse_change", args=[warehouse.pk]),
            {
                "name": "Central",
                "street": "Maple Road",
                "city": "Oxford",
                "postal_code": "00000",
                "_save": "Save",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context["adminform"].form,
            "is_active",
            "Cannot deactivate a warehouse with nonzero stock.",
        )
        warehouse.refresh_from_db()
        self.assertTrue(warehouse.is_active)

    def test_staff_with_permission_can_deactivate_warehouse_from_list(self):
        self.grant_permission("change_warehouse")

        warehouse = Warehouse.objects.create(
            code="WH-1",
            name="Central",
            street="Maple Road",
            city="Oxford",
            postal_code="00000",
            is_active=True,
        )

        response = self.client.post(
            reverse("admin:inventory_warehouse_changelist"),
            {
                "form-TOTAL_FORMS": "1",
                "form-INITIAL_FORMS": "1",
                "form-0-id": str(warehouse.pk),
                "_save": "Save",
            },
        )

        self.assertEqual(response.status_code, 302)
        warehouse.refresh_from_db()
        self.assertFalse(warehouse.is_active)

    def test_staff_with_permission_can_search_warehouse(self):
        create_warehouses()

        self.grant_permission("view_warehouse")

        response_name = self.client.get(
            reverse("admin:inventory_warehouse_changelist"), {"q": "Harbor"}
        )

        self.assertContains(response_name, "CX-2")
        self.assertNotContains(response_name, "WH-1")
