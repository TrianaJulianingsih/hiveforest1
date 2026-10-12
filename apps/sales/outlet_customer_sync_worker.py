import logging
import threading

from django.core.management import call_command
from django.db import connection, transaction

logger = logging.getLogger(__name__)


def sync_outlet_customer(outlet_id):
    """Update existing Selling Out rows using the outlet's current customer."""
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(%s)", [882143771])
                cursor.execute("SELECT id FROM sales_outlet WHERE id = %s FOR UPDATE", [outlet_id])
                if cursor.fetchone() is None:
                    return
                cursor.execute("""
                    UPDATE sales_sellingout so SET customer_id = o.customer_id
                    FROM sales_outlet o
                    WHERE o.id = %s AND so.outlet_id = o.id
                      AND so.customer_id IS DISTINCT FROM o.customer_id
                """, [outlet_id])
                logger.info("Synced customer for outlet %s on %s SellingOut rows", outlet_id, cursor.rowcount)
    except Exception:
        logger.exception("Outlet %s customer sync failed; run the admin sync to retry", outlet_id)
    finally:
        connection.close()


def start_outlet_customer_sync(outlet_id):
    # ponytail: in-process work can be lost on restart; admin sync repairs mismatches.
    threading.Thread(target=sync_outlet_customer, args=(outlet_id,), daemon=True).start()


def _sync_all_customers():
    try:
        call_command("sync_sellingout_customers")
    except Exception:
        logger.exception("Selling Out customer sync failed")
    finally:
        connection.close()


def start_all_customer_sync():
    threading.Thread(target=_sync_all_customers, name="sellingout-customer-sync", daemon=True).start()
