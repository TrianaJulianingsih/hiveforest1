import calendar
from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Max, Q, Sum
from django.db.models.functions import ExtractMonth, ExtractYear
from django.utils import timezone

from apps.sales.models.sales_models import SellingOut
from apps.sales.models.sales_rollup_models import SalesMonthlyRollup

# Matches the CRM Sales Dashboard's own base filter
# (apps/crm/views/dashboard_views.py:_company_sellingout_queryset) - the
# rollup must only ever contain what that dashboard itself would count.
START_YEAR = 2019


class Command(BaseCommand):
    help = (
        "Rebuilds SalesMonthlyRollup, the (business, product, year, month) "
        "pre-aggregation the Hospital/Company Sales Dashboard reads instead of "
        "scanning SellingOut directly. Run this after loading/correcting sales "
        "data - schedule it (e.g. nightly) so the dashboard stays fresh without "
        "ever having to re-scan the full multi-million-row history live.\n\n"
        "By default only rebuilds the last --months months (fast, catches "
        "late-arriving/corrected data for recent periods without re-scanning "
        "everything). Pass --full for a one-time complete rebuild back to "
        f"{START_YEAR} (slow - run it once, then rely on incremental refreshes)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--months", type=int, default=3,
            help="How many trailing months (including the current one) to rebuild. Ignored with --full.",
        )
        parser.add_argument(
            "--full", action="store_true",
            help=f"Rebuild the entire history back to {START_YEAR} instead of just the trailing window.",
        )

    def handle(self, *args, **options):
        today = timezone.localdate()

        if options["full"]:
            window_start = date(START_YEAR, 1, 1)
        else:
            months_back = max(1, options["months"]) - 1
            y, m = today.year, today.month - months_back
            while m < 1:
                m += 12
                y -= 1
            window_start = date(y, m, 1)

        self.stdout.write(f"Rebuilding rollup for {window_start} through {today}...")

        raw_rows = (
            SellingOut.objects.filter(
                item__product__isnull=False,
                status=1,
                deleted=False,
                invoice_date__gte=window_start,
                invoice_date__lte=today,
            )
            .annotate(year=ExtractYear("invoice_date"), month=ExtractMonth("invoice_date"))
            .values("item__product__business_id", "item__product_id", "year", "month")
            .annotate(
                total_qty=Sum("qty"),
                total_gross=Sum("grossvalue"),
                total_disc=Sum("discvalue"),
                total_net=Sum("netvalue"),
                total_hjp=Sum("hjpvalue"),
                last_sale_date=Max("invoice_date"),
            )
        )

        buckets = [
            SalesMonthlyRollup(
                business_id=row["item__product__business_id"],
                product_id=row["item__product_id"],
                year=row["year"],
                month=row["month"],
                total_qty=row["total_qty"] or 0,
                total_gross=row["total_gross"] or 0,
                total_disc=row["total_disc"] or 0,
                total_net=row["total_net"] or 0,
                total_hjp=row["total_hjp"] or 0,
                last_sale_date=row["last_sale_date"],
            )
            for row in raw_rows
            if row["item__product__business_id"] is not None
        ]

        # Replace the whole rebuilt window in one transaction - a product with
        # zero sales in a given month (e.g. after a correction removed its
        # only row) must have its old bucket disappear too, not just get
        # skipped by an upsert.
        with transaction.atomic():
            deleted, _ = SalesMonthlyRollup.objects.filter(
                _year_month_range_q(window_start, today)
            ).delete()
            SalesMonthlyRollup.objects.bulk_create(buckets, batch_size=2000)

        self.stdout.write(self.style.SUCCESS(
            f"Rebuilt {len(buckets)} rollup buckets ({deleted} old buckets replaced)."
        ))


def _year_month_range_q(start, end):
    # start/end may span multiple years (only used by --full) - OR together
    # a per-year month range so the query stays a simple indexed filter
    # instead of comparing (year, month) as a tuple.
    q = Q()
    for year in range(start.year, end.year + 1):
        month_from = start.month if year == start.year else 1
        month_to = end.month if year == end.year else 12
        q |= Q(year=year, month__gte=month_from, month__lte=month_to)
    return q
