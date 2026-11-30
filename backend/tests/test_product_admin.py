from catalogue.models import Product
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse


def create_products():
    Product.objects.create(
        sku="CHAIR-001",
        name="Chair",
        description="",
        base_unit="each",
        is_active=True,
    )
    Product.objects.create(
        sku="FURN-002",
        name="Table",
        description="",
        base_unit="each",
        is_active=True,
    )


class ProductAdminTests(TestCase):
    def setUp(self) -> None:
        admin_user = get_user_model().objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="test-password",
        )
        self.client.force_login(admin_user)

    def test_superuser_can_search_product(self):
        create_products()

        response_sku = self.client.get(
            reverse("admin:catalogue_product_changelist"), {"q": "CHAIR-001"}
        )

        response_name = self.client.get(
            reverse("admin:catalogue_product_changelist"), {"q": "Table"}
        )

        self.assertEqual(response_sku.status_code, 200)
        self.assertEqual(
            list(response_sku.context["cl"].queryset.values_list("sku", flat=True)),
            ["CHAIR-001"],
        )

        self.assertContains(response_name, "FURN-002")
        self.assertNotContains(response_name, "CHAIR-001")

    def test_existing_product_sku_cannot_be_changed_in_admin(self):
        product = Product.objects.create(
            sku="CHAIR-001",
            name="Chair",
            base_unit="each",
        )

        response = self.client.post(
            reverse("admin:catalogue_product_change", args=[product.pk]),
            {
                "sku": "ANOTHER-001",
                "name": "Updated Chair",
                "description": "",
                "base_unit": "each",
                "is_active": "on",
                "_save": "Save",
            },
        )

        self.assertEqual(response.status_code, 302)
        product.refresh_from_db()
        self.assertEqual(product.sku, "CHAIR-001")
        self.assertEqual(product.name, "Updated Chair")

    def test_product_cannot_be_deleted_in_admin(self):
        product = Product.objects.create(
            sku="CHAIR-001",
            name="Chair",
            base_unit="each",
        )

        response = self.client.post(
            reverse("admin:catalogue_product_delete", args=[product.pk]),
            {"post": "yes"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Product.objects.filter(sku="CHAIR-001").exists())


class ProductAdminPermissionsTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="staff",
            password="test-password",
            is_staff=True,
        )
        self.client.force_login(self.user)

    def grant_permission(self, codename):
        permission = Permission.objects.get(
            content_type__app_label="catalogue",
            codename=codename,
        )
        self.user.user_permissions.add(permission)

    def test_staff_without_permission_cannot_add_product(self):
        response = self.client.get(reverse("admin:catalogue_product_add"))

        self.assertEqual(response.status_code, 403)

    def test_staff_with_permission_can_add_product(self):
        self.grant_permission("add_product")

        response = self.client.post(
            reverse("admin:catalogue_product_add"),
            {
                "sku": "CHAIR-001",
                "name": "Chair",
                "description": "",
                "base_unit": "each",
                "is_active": "on",
                "_save": "Save",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(Product.objects.filter(sku="CHAIR-001").exists())

    def test_staff_with_permission_can_deactivate_product(self):
        self.grant_permission("change_product")

        product = Product.objects.create(
            sku="CHAIR-001",
            name="Chair",
            base_unit="each",
            is_active=True,
        )

        response = self.client.post(
            reverse("admin:catalogue_product_change", args=[product.pk]),
            {
                "name": "Updated Chair",
                "description": "Updated Description",
                "base_unit": "kg",
                "_save": "Save",
            },
        )

        self.assertEqual(response.status_code, 302)
        product.refresh_from_db()
        self.assertFalse(product.is_active)
        self.assertEqual(product.name, "Updated Chair")
        self.assertEqual(product.description, "Updated Description")
        self.assertEqual(product.base_unit, "kg")

    def test_staff_with_permission_can_deactivate_product_from_list(self):
        self.grant_permission("change_product")

        product = Product.objects.create(
            sku="CHAIR-001",
            name="Chair",
            base_unit="each",
            is_active=True,
        )

        response = self.client.post(
            reverse("admin:catalogue_product_changelist"),
            {
                "form-TOTAL_FORMS": "1",
                "form-INITIAL_FORMS": "1",
                "form-0-id": str(product.pk),
                "_save": "Save",
            },
        )

        self.assertEqual(response.status_code, 302)
        product.refresh_from_db()
        self.assertFalse(product.is_active)

    def test_staff_with_permission_can_search_product(self):
        create_products()

        self.grant_permission("view_product")

        response_name = self.client.get(
            reverse("admin:catalogue_product_changelist"), {"q": "Table"}
        )

        self.assertContains(response_name, "FURN-002")
        self.assertNotContains(response_name, "CHAIR-001")
