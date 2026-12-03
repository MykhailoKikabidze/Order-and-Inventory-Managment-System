from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from queue import Queue
from time import monotonic, sleep

from catalogue.models import Product
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.test import TransactionTestCase
from inventory.models import MovementType, Stock, StockMovement, Warehouse
from inventory.services import record_stock_movement


class StockServiceConcurrencyTest(TransactionTestCase):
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

        self.user = get_user_model().objects.create_user(
            username="staff",
            password="test-password",
            is_staff=True,
        )

        self.stock = Stock.objects.create(
            product=self.product,
            warehouse=self.warehouse,
            quantity=Decimal(1),
        )

        self.ids = Queue()

    def worker(
        self,
        movement_type=MovementType.CORRECTION,
        quantity_change=Decimal(-1),
        reason="Test Reason",
    ):
        try:
            self.ids.put(self.get_thread_connection_id())

            record_stock_movement(
                product=self.product,
                warehouse=self.warehouse,
                movement_type=movement_type,
                quantity_change=quantity_change,
                reason=reason,
                user=self.user,
            )
            return "Success"
        except ValidationError:
            return "Rejected"
        finally:
            connection.close()

    def get_thread_connection_id(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_backend_pid()")
            database_id = cursor.fetchone()[0]
            return database_id

    def test_record_stock_movement_service_concurrent(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            with transaction.atomic():
                record_stock_movement(
                    product=self.product,
                    warehouse=self.warehouse,
                    movement_type=MovementType.CORRECTION,
                    quantity_change=Decimal(-1),
                    reason="Test Reason",
                    user=self.user,
                )

                future = pool.submit(self.worker)
                worker_id = self.ids.get(timeout=10)
                main_connection_id = self.get_thread_connection_id()

                deadline = monotonic() + 5
                blockers = []

                with connection.cursor() as cursor:
                    while monotonic() < deadline:
                        cursor.execute("SELECT pg_blocking_pids(%s)", [worker_id])
                        blockers = cursor.fetchone()[0]
                        if main_connection_id in blockers:
                            break
                        sleep(0.01)

                self.assertIn(main_connection_id, blockers)

            result = future.result(timeout=10)

        self.assertEqual(result, "Rejected")

        self.stock.refresh_from_db()

        self.assertEqual(self.stock.quantity, Decimal(0))
        self.assertEqual(StockMovement.objects.count(), 1)

    def test_warehouse_deactivation_race(self):
        self.stock.quantity = Decimal(0)
        self.stock.save(update_fields=["quantity"])

        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction.atomic():
                self.warehouse.is_active = False
                self.warehouse.full_clean()

                future = pool.submit(
                    self.worker, MovementType.RECEIPT, Decimal(1), "Race receipt"
                )

                worker_id = self.ids.get(timeout=10)
                main_connection_id = self.get_thread_connection_id()

                deadline = monotonic() + 5
                blockers = []

                with connection.cursor() as cursor:
                    while monotonic() < deadline:
                        cursor.execute("SELECT pg_blocking_pids(%s)", [worker_id])
                        blockers = cursor.fetchone()[0]
                        if main_connection_id in blockers:
                            break
                        sleep(0.01)

                self.assertIn(main_connection_id, blockers)
                self.warehouse.save(update_fields=["is_active"])

            result = future.result(timeout=10)

        self.assertEqual(result, "Rejected")

        self.warehouse.refresh_from_db()
        self.stock.refresh_from_db()

        self.assertFalse(self.warehouse.is_active)
        self.assertEqual(self.stock.quantity, Decimal(0))
        self.assertEqual(StockMovement.objects.count(), 0)
