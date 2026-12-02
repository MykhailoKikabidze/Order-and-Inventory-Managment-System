from decimal import Decimal

from catalogue.models import Product
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse
from inventory.forms import StockMovementForm
from inventory.models import MovementType, Stock, StockMovement, Warehouse
from inventory.services import record_stock_movement


class StockMovementAdminTests(TestCase):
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

        self.movement = record_stock_movement(
            product=self.product,
            warehouse=self.warehouse,
            movement_type=MovementType.RECEIPT,
            quantity_change=Decimal("2.5"),
            reason="Test Reason",
            user=self.user,
        )

        self.client.force_login(self.user)

    def grant_permission(self, codename):
        permission = Permission.objects.get(
            content_type__app_label="inventory",
            codename=codename,
        )
        self.user.user_permissions.add(permission)

    def test_staff_with_permission_can_see_history(self):
        self.grant_permission("view_stockmovement")

        response = self.client.get(reverse("admin:inventory_stockmovement_changelist"))

        self.assertContains(response, "Test Reason")

    def test_staff_with_permission_cannot_change_history(self):
        self.grant_permission("change_stockmovement")

        response = self.client.post(
            reverse("admin:inventory_stockmovement_change", args=[self.movement.pk]),
            {
                "stock": self.stock.pk,
                "movement_type": MovementType.CORRECTION,
                "quantity_change": Decimal("3.7"),
                "reason": "Another Reason",
                "created_by": self.user.pk,
            },
        )

        self.movement.refresh_from_db()

        self.assertEqual(response.status_code, 403)
        self.assertNotEqual(self.movement.quantity_change, Decimal("3.7"))
        self.assertNotEqual(self.movement.reason, "Another Reason")

    def test_staff_with_permission_cannot_delete_history(self):
        self.grant_permission("delete_stockmovement")

        response = self.client.post(
            reverse("admin:inventory_stockmovement_delete", args=[self.movement.pk]),
            {"post": "yes"},
        )

        self.movement.refresh_from_db()

        self.assertEqual(response.status_code, 403)
        self.assertTrue(StockMovement.objects.filter(stock=self.stock).exists())

    def test_staff_with_permission_cannot_add_history(self):
        self.grant_permission("add_stockmovement")

        response_page = self.client.get(reverse("admin:inventory_stockmovement_add"))

        response = self.client.post(
            reverse("admin:inventory_stockmovement_add"),
            {
                "stock": self.stock.pk,
                "quantity_change": Decimal("0.7"),
                "movement_type": MovementType.CORRECTION,
                "reason": "Some Reason",
                "created_by": self.user.pk,
            },
        )

        self.assertEqual(response_page.status_code, 403)
        self.assertEqual(response.status_code, 403)
        self.assertFalse(StockMovement.objects.filter(reason="Some Reason").exists())

    def test_staff_without_permission_cannot_visit_record_page(self):
        response = self.client.get(reverse("admin:inventory_stockmovement_record"))

        self.assertEqual(response.status_code, 403)

    def test_staff_with_permission_can_visit_record_page(self):
        self.grant_permission("add_stockmovement")

        response = self.client.get(
            reverse("admin:inventory_stockmovement_record")
        )

        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.context["form"], StockMovementForm)
        self.assertContains(response, "Record movement")

    def test_staff_with_permission_can_add_record(self):
        self.grant_permission("add_stockmovement")

        response = self.client.post(
            reverse("admin:inventory_stockmovement_record"),
            {
                "product": self.product.pk,
                "warehouse": self.warehouse.pk,
                "movement_type": MovementType.RECEIPT,
                "quantity_change": Decimal("1.5"),
                "reason": "Some Reason"
            }
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(StockMovement.objects.filter(created_by=self.user, reason="Some Reason").exists())

        self.stock.refresh_from_db()

        self.assertEqual(self.stock.quantity, Decimal("5.25"))

        page = self.client.get(response.url)
        self.assertContains(page, "Record saved.")

    def test_staff_with_permission_cannot_add_invalid_record(self):
        self.grant_permission("add_stockmovement")

        response = self.client.post(
            reverse("admin:inventory_stockmovement_record"),
            {
                "product": self.product.pk,
                "warehouse": self.warehouse.pk,
                "movement_type": MovementType.CORRECTION,
                "quantity_change": Decimal("-4.5"),
                "reason": "Some Reason"
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            response.context["form"].non_field_errors()
        )
        self.assertFalse(StockMovement.objects.filter(reason="Some Reason").exists())

        self.stock.refresh_from_db()

        self.assertEqual(self.stock.quantity, Decimal("3.75"))

    
    def test_staff_without_permission_canoot_add_record(self):
        response = self.client.post(
            reverse("admin:inventory_stockmovement_record"),
            {
                "product": self.product.pk,
                "warehouse": self.warehouse.pk,
                "movement_type": MovementType.RECEIPT,
                "quantity_change": Decimal("1.5"),
                "reason": "Some Reason"
            }
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(StockMovement.objects.filter(reason="Some Reason").exists())

        self.stock.refresh_from_db()

        self.assertEqual(self.stock.quantity, Decimal("3.75"))

    def test_staff_with_permissions_see_edit_link(self):
        self.grant_permission("view_stockmovement")
        self.grant_permission("add_stockmovement")

        response = self.client.get(
            reverse("admin:inventory_stockmovement_changelist")
        )

        self.assertContains(response, reverse("admin:inventory_stockmovement_record"))

    def test_staff_without_permission_cannot_see_edit_link(self):
        self.grant_permission("view_stockmovement")

        response = self.client.get(
            reverse("admin:inventory_stockmovement_changelist")
        )

        self.assertNotContains(response, reverse("admin:inventory_stockmovement_record"))

    def test_staff_with_permission_cannot_add_record_with_invalid_type_field(self):
        self.grant_permission("add_stockmovement")
        
        response = self.client.post(
            reverse("admin:inventory_stockmovement_record"),
            {
                "product": self.product.pk,
                "warehouse": self.warehouse.pk,
                "movement_type": MovementType.RECEIPT,
                "quantity_change": Decimal("1.5"),
                "reason": ""
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context["form"],
            "reason",
            "This field is required."
        )
        self.assertFalse(StockMovement.objects.filter(reason="Some Reason").exists())

        self.stock.refresh_from_db()

        self.assertEqual(self.stock.quantity, Decimal("3.75"))