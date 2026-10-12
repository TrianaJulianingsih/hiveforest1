"""
seed_purchase_orders.py
Management command to seed sample / initial POExportHeader and POExportDetail records for Supply Chain.

Usage:
    python manage.py seed_purchase_orders
    python manage.py seed_purchase_orders --count=15
    python manage.py seed_purchase_orders --flush
"""

import random
from decimal import Decimal
from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.supplychain.models import (
    POExportHeader,
    POExportDetail,
    DistributorItem,
    Incoterms,
)
from apps.base.models.location_models import Country
from apps.base.models.currency_models import Currency


class Command(BaseCommand):
    help = "Seed initial / sample POExportHeader and POExportDetail records for Supply Chain."

    def add_arguments(self, parser):
        parser.add_argument(
            "--count",
            type=int,
            default=15,
            help="Number of purchase order headers to generate (default: 15)",
        )
        parser.add_argument(
            "--flush",
            action="store_true",
            help="Delete all existing purchase order records before seeding",
        )

    def handle(self, *args, **options):
        count = options["count"]
        flush = options["flush"]

        self.stdout.write(self.style.MIGRATE_HEADING("=== Seeding PO Export Headers & Details ==="))

        if flush:
            POExportDetail.objects.all().delete()
            deleted_count, _ = POExportHeader.objects.all().delete()
            self.stdout.write(self.style.WARNING(f"Flushed {deleted_count} existing PO headers & details."))

        # 1. Ensure / Get Currencies
        idr = Currency.objects.filter(code="IDR").first()
        usd = Currency.objects.filter(code="USD").first()
        eur = Currency.objects.filter(code="EUR").first()
        jpy = Currency.objects.filter(code="JPY").first()
        cny = Currency.objects.filter(code="CNY").first()
        sgd = Currency.objects.filter(code="SGD").first()

        currencies = [c for c in [idr, usd, eur, jpy, cny, sgd] if c]
        if not currencies:
            idr, _ = Currency.objects.get_or_create(code="IDR", defaults={"name": "Indonesian Rupiah", "symbol": "Rp", "is_default": True})
            usd, _ = Currency.objects.get_or_create(code="USD", defaults={"name": "US Dollar", "symbol": "$"})
            currencies = [idr, usd]

        # 2. Ensure / Get Countries
        countries = list(Country.objects.filter(status=1)[:20])
        if not countries:
            id_country, _ = Country.objects.get_or_create(name="Indonesia", defaults={"code": "IDN", "initial": "ID", "status": 1})
            cn_country, _ = Country.objects.get_or_create(name="China", defaults={"code": "CHN", "initial": "CN", "status": 1})
            us_country, _ = Country.objects.get_or_create(name="United States", defaults={"code": "USA", "initial": "US", "status": 1})
            jp_country, _ = Country.objects.get_or_create(name="Japan", defaults={"code": "JPN", "initial": "JP", "status": 1})
            de_country, _ = Country.objects.get_or_create(name="Germany", defaults={"code": "DEU", "initial": "DE", "status": 1})
            countries = [id_country, cn_country, us_country, jp_country, de_country]

        # 3. Ensure / Get Distributor Items
        items = list(DistributorItem.objects.filter(status=1)[:30])
        if not items:
            sample_item1, _ = DistributorItem.objects.get_or_create(
                name="Pharmaceutical Raw Material A-100",
                defaults={"code": "RAW-A100", "initial": "A100", "status": 1}
            )
            sample_item2, _ = DistributorItem.objects.get_or_create(
                name="Medical Grade Packaging Box 500ml",
                defaults={"code": "PKG-500ML", "initial": "PKG500", "status": 1}
            )
            sample_item3, _ = DistributorItem.objects.get_or_create(
                name="Active Compound Extract Formula Beta",
                defaults={"code": "ACT-BETA", "initial": "BETA", "status": 1}
            )
            items = [sample_item1, sample_item2, sample_item3]

        incoterms_list = [
            Incoterms.EXW,
            Incoterms.FCA,
            Incoterms.FOB,
            Incoterms.CFR,
            Incoterms.CIF,
            Incoterms.CPT,
            Incoterms.CIP,
            Incoterms.DAP,
            Incoterms.DPU,
            Incoterms.DDP,
        ]

        created_headers_count = 0
        created_details_count = 0
        base_today = date.today()

        for i in range(1, count + 1):
            po_num_str = f"PO-{base_today.year}-{1000 + i}"
            po_id_str = f"POID-{base_today.strftime('%Y%m')}-{i:03d}"

            if POExportHeader.objects.filter(po_no=po_num_str).exists():
                continue

            purchase_date = base_today - timedelta(days=random.randint(1, 90))
            coo_date = purchase_date + timedelta(days=random.randint(2, 10))
            eta_requested = purchase_date + timedelta(days=random.randint(15, 60))

            curr = random.choice(currencies)
            country = random.choice(countries)
            incoterm = random.choice(incoterms_list)

            header = POExportHeader.objects.create(
                po_no=po_num_str,
                po_id=po_id_str,
                country=country,
                purchase_date=purchase_date,
                coo_no=f"COO/{country.code if hasattr(country, 'code') and country.code else 'COO'}/{base_today.year}/{i:04d}",
                coo_date=coo_date,
                currency=curr,
                incoterms=incoterm,
                eta_requested=eta_requested,
                remarks=f"Seed export order #{i} for {country.name}.",
                status=1,
            )
            created_headers_count += 1

            # Create 1 to 4 detail lines per header
            num_details = random.randint(1, 4)
            chosen_items = random.sample(items, min(num_details, len(items)))

            for d_idx, item in enumerate(chosen_items, 1):
                qty = Decimal(random.randint(50, 5000))
                if curr.code == "IDR":
                    unit_price = Decimal(random.randint(25000, 1500000))
                else:
                    unit_price = Decimal(random.choice([5.50, 12.00, 45.75, 120.00, 250.50]))

                total = qty * unit_price

                detail = POExportDetail.objects.create(
                    header=header,
                    distributoritem=item,
                    item_description=item.name,
                    qty=qty,
                    unit_price=unit_price,
                    total=total,
                    currency=curr,
                    remarks=f"Line {d_idx} specifications",
                    status=1,
                )
                created_details_count += 1

            self.stdout.write(f"  [+] Created Header {header.po_no} with {num_details} items ({header.currency.code} {header.total_amount:,.2f})")

        self.stdout.write(self.style.SUCCESS(f"\nSuccessfully seeded {created_headers_count} PO Headers and {created_details_count} PO Details!"))
