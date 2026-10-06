from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction


class Command(BaseCommand):
    help = "Sync SellingOut.customer with Outlet.customer without reimporting sales."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--batch-size", type=int, default=1000)

    def handle(self, *args, **options):
        if connection.vendor != "postgresql":
            raise CommandError("This command requires PostgreSQL.")
        if options["batch_size"] < 1:
            raise CommandError("--batch-size must be at least 1.")

        if options["dry_run"]:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT COUNT(*)
                    FROM sales_sellingout so
                    JOIN sales_outlet o ON o.id = so.outlet_id
                    WHERE so.customer_id IS DISTINCT FROM o.customer_id
                """)
                count = cursor.fetchone()[0]
            self.stdout.write(f"Dry-run: {count} SellingOut rows need syncing; no changes made.")
            return

        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_try_advisory_lock(%s)", [882143771])
            if not cursor.fetchone()[0]:
                raise CommandError("Selling Out customer sync is already running.")

        last_id = 0
        total = 0
        try:
            while True:
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute("""
                            WITH batch AS MATERIALIZED (
                                SELECT so.id, o.customer_id
                                FROM sales_sellingout so
                                JOIN sales_outlet o ON o.id = so.outlet_id
                                WHERE so.id > %s
                                  AND so.customer_id IS DISTINCT FROM o.customer_id
                                ORDER BY so.id
                                LIMIT %s
                            ), updated AS (
                                UPDATE sales_sellingout so
                                SET customer_id = batch.customer_id
                                FROM batch WHERE so.id = batch.id
                                  AND so.customer_id IS DISTINCT FROM batch.customer_id
                                RETURNING so.id
                            )
                            SELECT COUNT(*), MAX(id) FROM updated
                        """, [last_id, options["batch_size"]])
                        count, max_id = cursor.fetchone()
                if not count:
                    break
                total += count
                last_id = max_id
        finally:
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_unlock(%s)", [882143771])

        self.stdout.write(self.style.SUCCESS(f"Synced {total} SellingOut rows."))
