# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Seed Freight Cost Data                              ║
# ║  Type: Command                                             ║
# ║  Purpose: Export and import Freight Cost data              ║
# ║           (FreightCost & FreightCostDetail) between       ║
# ║           environments (e.g., DEV to PROD) with streaming, ║
# ║           chunking, and memory safety.                     ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/bom/management/commands/                       ║
# ║        seed_freight_cost_data.py                           ║
# ║  Created: Oct/16-2026 by Antigravity Senior AI Agent       ║
# ║  Updates: Oct/16-2026 - Initial implementation with        ║
# ║           export/import, year filtering, and gzip support  ║
# ╚════════════════════════════════════════════════════════════╝

import gzip
import json
import os
from decimal import Decimal
from datetime import date, datetime

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.bom.models import FreightCost, FreightCostDetail
from apps.sales.models import ProductPackage, Product
from apps.supplychain.models import DistributorItem
from apps.base.models import Company


class CustomEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        if isinstance(obj, Decimal):
            return str(obj)
        return super().default(obj)


class Command(BaseCommand):
    help = (
        "Export or import Freight Cost records (FreightCost and FreightCostDetail). "
        "Useful for transferring data between DEV and PROD environments."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--mode",
            choices=["export", "import"],
            required=True,
            help="Choose 'export' to dump from current DB, or 'import' to load into current DB.",
        )
        parser.add_argument(
            "--file",
            type=str,
            default="freight_cost_data.json.gz",
            help="File path to save exported data or read for import (supports .json and .json.gz).",
        )
        parser.add_argument(
            "--year",
            type=int,
            default=None,
            help="Filter by shipping_date year during export (e.g., 2025). Default is all years.",
        )
        parser.add_argument(
            "--chunk-size",
            type=int,
            default=5000,
            help="Batch size for bulk database operations (default: 5000).",
        )

    def handle(self, *args, **options):
        mode = options["mode"]
        file_path = options["file"]
        year = options["year"]
        chunk_size = options["chunk_size"]

        if mode == "export":
            self.export_data(file_path, year, chunk_size)
        elif mode == "import":
            self.import_data(file_path, chunk_size)

    def _open_file(self, file_path, mode):
        if file_path.endswith(".gz"):
            return gzip.open(file_path, mode + "t", encoding="utf-8")
        return open(file_path, mode, encoding="utf-8")

    def export_data(self, file_path, year, chunk_size):
        self.stdout.write(self.style.MIGRATE_HEADING("=== Exporting Freight Cost Data ==="))

        headers_qs = FreightCost.objects.filter(deleted=False)
        details_qs = FreightCostDetail.objects.filter(deleted=False, freight__deleted=False)

        if year:
            self.stdout.write(f"Filtering export for year: {year}")
            headers_qs = headers_qs.filter(shipping_date__year=year)
            details_qs = details_qs.filter(freight__shipping_date__year=year)

        total_headers = headers_qs.count()
        total_details = details_qs.count()

        self.stdout.write(f"Found {total_headers:,} FreightCost headers and {total_details:,} details.")

        if total_headers == 0 and total_details == 0:
            self.stdout.write(self.style.WARNING("No data found matching criteria. Aborting export."))
            return

        header_fields = [
            "id", "name", "description", "remark", "status", "slug",
            "shipping_date", "freight_type", "burden_type", "deleted"
        ]

        detail_fields = [
            "id", "name", "description", "remark", "status", "slug",
            "deleted", "freight_id", "item_code", "item_description",
            "from_location", "to_location", "expedition_name", "expedition_type",
            "kode_cab", "nama_cab", "product_id", "product_distributor_id",
            "packaging_type_id", "principal_id", "qty_freight", "total_weight",
            "group_produk", "item_group", "total_freight", "total_cost"
        ]

        os.makedirs(os.path.dirname(os.path.abspath(file_path)) or ".", exist_ok=True)

        self.stdout.write(f"Writing export to: {file_path}")
        with self._open_file(file_path, "w") as f:
            # Metadata block
            meta = {
                "type": "freight_cost_dump",
                "exported_at": timezone.now().isoformat(),
                "year_filter": year,
                "total_headers": total_headers,
                "total_details": total_details,
            }
            f.write(json.dumps({"_meta": meta}) + "\n")

            # Stream Headers
            self.stdout.write("Streaming FreightCost headers...")
            header_count = 0
            for header in headers_qs.values(*header_fields).iterator(chunk_size=chunk_size):
                f.write(json.dumps({"_type": "header", "data": header}, cls=CustomEncoder) + "\n")
                header_count += 1
                if header_count % 20000 == 0:
                    self.stdout.write(f"  Headers exported: {header_count:,} / {total_headers:,}")

            # Stream Details
            self.stdout.write("Streaming FreightCostDetail records...")
            detail_count = 0
            for detail in details_qs.values(*detail_fields).iterator(chunk_size=chunk_size):
                f.write(json.dumps({"_type": "detail", "data": detail}, cls=CustomEncoder) + "\n")
                detail_count += 1
                if detail_count % 50000 == 0:
                    self.stdout.write(f"  Details exported: {detail_count:,} / {total_details:,}")

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully exported {header_count:,} headers and {detail_count:,} details to {file_path}!"
            )
        )

    def import_data(self, file_path, chunk_size):
        if not os.path.exists(file_path):
            raise CommandError(f"Data file does not exist: {file_path}")

        self.stdout.write(self.style.MIGRATE_HEADING(f"=== Importing Freight Cost Data from {file_path} ==="))

        headers_batch = []
        details_batch = []
        total_headers_imported = 0
        total_details_imported = 0

        # Existing primary keys in destination DB to avoid unique constraint violations
        existing_header_ids = set(FreightCost.objects.values_list("id", flat=True))
        existing_detail_ids = set(FreightCostDetail.objects.values_list("id", flat=True))

        # Valid foreign keys in destination DB to prevent ForeignKeyViolation
        valid_packaging_ids = set(ProductPackage.objects.values_list("id", flat=True))
        valid_product_ids = set(Product.objects.values_list("id", flat=True))
        valid_distributor_ids = set(DistributorItem.objects.values_list("id", flat=True))
        valid_principal_ids = set(Company.objects.values_list("id", flat=True))

        with self._open_file(file_path, "r") as f:
            for line_no, line in enumerate(f, start=1):
                line = line.strip()
                if not line:
                    continue

                row = json.loads(line)
                row_type = row.get("_type")

                if row_type == "header":
                    data = row["data"]
                    if data["id"] not in existing_header_ids:
                        headers_batch.append(FreightCost(**data))
                        existing_header_ids.add(data["id"])

                    if len(headers_batch) >= chunk_size:
                        with transaction.atomic():
                            FreightCost.objects.bulk_create(headers_batch, ignore_conflicts=True)
                        total_headers_imported += len(headers_batch)
                        self.stdout.write(f"  Headers imported: {total_headers_imported:,}")
                        headers_batch = []

                elif row_type == "detail":
                    data = row["data"]
                    if data["id"] not in existing_detail_ids:
                        # Sanitize optional FKs if referencing IDs not present in current database
                        if data.get("packaging_type_id") and data["packaging_type_id"] not in valid_packaging_ids:
                            data["packaging_type_id"] = None
                        if data.get("product_id") and data["product_id"] not in valid_product_ids:
                            data["product_id"] = None
                        if data.get("product_distributor_id") and data["product_distributor_id"] not in valid_distributor_ids:
                            data["product_distributor_id"] = None
                        if data.get("principal_id") and data["principal_id"] not in valid_principal_ids:
                            data["principal_id"] = None
                        if data.get("freight_id") and data["freight_id"] not in existing_header_ids:
                            data["freight_id"] = None

                        details_batch.append(FreightCostDetail(**data))
                        existing_detail_ids.add(data["id"])

                    if len(details_batch) >= chunk_size:
                        with transaction.atomic():
                            FreightCostDetail.objects.bulk_create(details_batch, ignore_conflicts=True)
                        total_details_imported += len(details_batch)
                        if total_details_imported % 50000 == 0 or len(details_batch) >= chunk_size:
                            self.stdout.write(f"  Details imported: {total_details_imported:,}")
                        details_batch = []

            # Flush remaining batches
            if headers_batch:
                with transaction.atomic():
                    FreightCost.objects.bulk_create(headers_batch, ignore_conflicts=True)
                total_headers_imported += len(headers_batch)

            if details_batch:
                with transaction.atomic():
                    FreightCostDetail.objects.bulk_create(details_batch, ignore_conflicts=True)
                total_details_imported += len(details_batch)

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully imported {total_headers_imported:,} FreightCost headers "
                f"and {total_details_imported:,} FreightCostDetail records into current database!"
            )
        )
