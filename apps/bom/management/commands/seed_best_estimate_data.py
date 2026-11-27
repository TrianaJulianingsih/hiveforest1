# ╔════════════════════════════════════════════════════════════╗
# ║  Name: seed_best_estimate_data                             ║
# ║  Type: Command                                             ║
# ║  Purpose: Management command to seed Best Estimate data    ║
# ║           (headers, details, monthly targets) into         ║
# ║           production from dev export fixture               ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/bom/management/commands/seed_best_estimate_data.py ║
# ║  Created: 2026-10-16 by Senior Django Developer            ║
# ║  Updates: 2026-10-16 - Initial creation with dry-run,      ║
# ║           natural key lookups, and SystemLogService        ║
# ╚════════════════════════════════════════════════════════════╝

import os
import json
from datetime import datetime
from decimal import Decimal
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.bom.models.best_estimate_models import (
    BestEstimate,
    BestEstimateDetail,
    BestEstimateMonthlyTarget,
)
from apps.humancapital.models import Employee
from apps.sales.models import Product, SalesRegion, SalesArea
from apps.base.models.system_log_models import LogAction, LogStatus
from apps.base.services.system_log_service import SystemLogService


DEFAULT_FIXTURE_PATH = os.path.join(
    settings.BASE_DIR, "apps", "bom", "fixtures", "best_estimate_data.json"
)


class Command(BaseCommand):
    help = (
        "Seed Best Estimate data (headers, details, and monthly targets) into the database "
        "using natural keys from the development environment export."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--file",
            type=str,
            default=DEFAULT_FIXTURE_PATH,
            help=f"Path to JSON source file (default: {DEFAULT_FIXTURE_PATH})",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Overwrite/update existing records if they already exist in database",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simulate the import and validate foreign references without saving changes",
        )
        parser.add_argument(
            "--period",
            type=str,
            default=None,
            help="Import only a specific period in YYYY-MM format (e.g. 2026-07)",
        )

    def handle(self, *args, **options):
        file_path = options["file"]
        force = options["force"]
        dry_run = options["dry_run"]
        period_filter = options["period"]

        self.stdout.write(
            self.style.MIGRATE_HEADING("=== Best Estimate Production Data Seeder ===")
        )

        if dry_run:
            self.stdout.write(
                self.style.WARNING("  [DRY-RUN MODE] No changes will be saved to the database.\n")
            )

        if not os.path.isabs(file_path):
            file_path = os.path.join(settings.BASE_DIR, file_path)

        if not os.path.exists(file_path):
            self.stdout.write(
                self.style.ERROR(f"  [ERROR] Data file not found at: {file_path}")
            )
            return

        self.stdout.write(f"  Source File : {file_path}")
        if period_filter:
            self.stdout.write(f"  Filter Period : {period_filter}")

        with open(file_path, "r", encoding="utf-8") as f:
            payload = json.load(f)

        data = payload.get("data", [])
        self.stdout.write(f"  Total records in file: {len(data)}\n")

        self._execute_import(data, force=force, dry_run=dry_run, period_filter=period_filter)

    @transaction.atomic
    def _execute_import(self, data, force=False, dry_run=False, period_filter=None):
        # 1. Build lookup caches with case-insensitive and whitespace-stripped keys
        products_by_code = {}
        products_by_name = {}
        for p in Product.objects.filter(deleted=False):
            if p.code:
                products_by_code[p.code.strip()] = p
            if p.name:
                products_by_name[p.name.strip().lower()] = p

        employees_by_code = {}
        employees_by_name = {}
        for e in Employee.objects.filter(deleted=False):
            if e.code:
                employees_by_code[e.code.strip()] = e
            if e.name:
                employees_by_name[e.name.strip().lower()] = e

        regions_by_code = {}
        regions_by_name = {}
        for r in SalesRegion.objects.filter(deleted=False):
            if r.code:
                regions_by_code[r.code.strip()] = r
            if r.name:
                regions_by_name[r.name.strip().lower()] = r

        areas_by_code = {}
        areas_by_name = {}
        for a in SalesArea.objects.filter(deleted=False):
            if a.code:
                areas_by_code[a.code.strip()] = a
            if a.name:
                areas_by_name[a.name.strip().lower()] = a

        def find_employee(info):
            if not info:
                return None
            code = (info.get("code") or "").strip()
            name = (info.get("name") or "").strip().lower()
            return employees_by_code.get(code) or employees_by_name.get(name)

        def find_region(info):
            if not info:
                return None
            code = (info.get("code") or "").strip()
            name = (info.get("name") or "").strip().lower()
            return regions_by_code.get(code) or regions_by_name.get(name)

        def find_area(info):
            if not info:
                return None
            code = (info.get("code") or "").strip()
            name = (info.get("name") or "").strip().lower()
            return areas_by_code.get(code) or areas_by_name.get(name)

        def find_product(code, name):
            c = (code or "").strip()
            n = (name or "").strip().lower()
            return products_by_code.get(c) or products_by_name.get(n)

        # 2. Tracking counters
        created_headers = 0
        updated_headers = 0
        skipped_headers = 0

        created_details = 0
        updated_details = 0

        created_targets = 0
        updated_targets = 0

        # Filter target period if specified
        target_period_date = None
        if period_filter:
            try:
                target_period_date = datetime.strptime(period_filter, "%Y-%m").date().replace(day=1)
            except ValueError:
                self.stdout.write(
                    self.style.ERROR(f"  [ERROR] Invalid --period format: '{period_filter}'. Expected YYYY-MM.")
                )
                return

        for item in data:
            item_period = datetime.strptime(item["period"], "%Y-%m-%d").date()
            if target_period_date and item_period != target_period_date:
                continue

            status = item.get("status", "draft")
            am_info = item.get("am") or {}
            rm_info = item.get("rm") or {}
            reg_info = item.get("region") or {}
            area_info = item.get("area") or {}

            am = find_employee(am_info)
            if am is None:
                self.stdout.write(
                    self.style.WARNING(
                        f"  [!] Skipping header {item['period']}: Area Manager '{am_info.get('name')}' ({am_info.get('code')}) not found."
                    )
                )
                skipped_headers += 1
                continue

            rm = find_employee(rm_info)
            region = find_region(reg_info)
            area = find_area(area_info)

            if region is None or area is None:
                self.stdout.write(
                    self.style.WARNING(
                        f"  [!] Skipping header {item['period']} for AM '{am.name}': Region '{reg_info.get('name')}' or Area '{area_info.get('name')}' not found."
                    )
                )
                skipped_headers += 1
                continue

            # Check existing header
            header = BestEstimate.objects.filter(
                period=item_period,
                am=am,
                deleted=False,
            ).first()

            if header is None:
                if not dry_run:
                    header = BestEstimate.objects.create(
                        period=item_period,
                        region=region,
                        area=area,
                        am=am,
                        rm=rm,
                        status=status,
                    )
                else:
                    header = BestEstimate(
                        period=item_period,
                        region=region,
                        area=area,
                        am=am,
                        rm=rm,
                        status=status,
                    )
                created_headers += 1
                self.stdout.write(
                    self.style.SUCCESS(f"  [+] Created header: {item_period} | AM: {am.name} | Status: {status}")
                )
            else:
                if not force:
                    skipped_headers += 1
                    self.stdout.write(
                        f"  [=] Header exists (skip without --force): {item_period} | AM: {am.name}"
                    )
                else:
                    if not dry_run:
                        header.region = region
                        header.area = area
                        header.rm = rm
                        header.status = status
                        header.save()
                    updated_headers += 1
                    self.stdout.write(
                        self.style.SUCCESS(f"  [^] Updated header: {item_period} | AM: {am.name} | Status: {status}")
                    )

            if not force and header.pk is not None and not created_headers:
                # If existing and not forcing, skip child records
                continue

            # 3. Process Details
            for d in item.get("details", []):
                p_code = d.get("product_code")
                p_name = d.get("product_name")
                product = find_product(p_code, p_name)
                if not product:
                    continue

                detail_defaults = {
                    "avg_hjp": Decimal(str(d.get("avg_hjp", 0))),
                    "avg_unit": Decimal(str(d.get("avg_unit", 0))),
                    "avg_value": Decimal(str(d.get("avg_value", 0))),
                    "target_hjp": Decimal(str(d.get("target_hjp", 0))),
                    "target_unit": Decimal(str(d.get("target_unit", 0))),
                    "be_month1_unit": Decimal(str(d.get("be_month1_unit", 0))),
                    "be_month2_unit": Decimal(str(d.get("be_month2_unit", 0))),
                    "be_month3_unit": Decimal(str(d.get("be_month3_unit", 0))),
                }

                if not dry_run:
                    _, d_created = BestEstimateDetail.objects.update_or_create(
                        header=header,
                        product=product,
                        deleted=False,
                        defaults=detail_defaults,
                    )
                    if d_created:
                        created_details += 1
                    else:
                        updated_details += 1
                else:
                    created_details += 1

            # 4. Process Monthly Targets
            for mt in item.get("monthly_targets", []):
                p_code = mt.get("product_code")
                p_name = mt.get("product_name")
                product = find_product(p_code, p_name)
                if not product:
                    continue

                p_date = datetime.strptime(mt["period"], "%Y-%m-%d").date()
                target_defaults = {
                    "unit": Decimal(str(mt.get("unit", 0))),
                }

                if not dry_run:
                    _, mt_created = BestEstimateMonthlyTarget.objects.update_or_create(
                        header=header,
                        product=product,
                        period=p_date,
                        deleted=False,
                        defaults=target_defaults,
                    )
                    if mt_created:
                        created_targets += 1
                    else:
                        updated_targets += 1
                else:
                    created_targets += 1

        # Summary Reporting
        self.stdout.write(self.style.MIGRATE_HEADING("\n=== Seeder Summary ==="))
        self.stdout.write(
            f"  Headers         : {created_headers} created, {updated_headers} updated, {skipped_headers} skipped"
        )
        self.stdout.write(
            f"  Details         : {created_details} created, {updated_details} updated"
        )
        self.stdout.write(
            f"  Monthly Targets : {created_targets} created, {updated_targets} updated"
        )

        if dry_run:
            transaction.set_rollback(True)
            self.stdout.write(
                self.style.WARNING("\n[DRY-RUN COMPLETE] Transaction successfully rolled back without committing.\n")
            )
            return

        # System logging
        try:
            SystemLogService.log(
                action=LogAction.CREATE if created_headers > 0 else LogAction.UPDATE,
                module="bom",
                feature="Best Estimate Seeder",
                description=(
                    f"Seeded Best Estimate data: {created_headers} headers created, "
                    f"{updated_headers} headers updated, {created_details + updated_details} details, "
                    f"{created_targets + updated_targets} monthly targets."
                ),
                status=LogStatus.SUCCESS,
                log_type="SYSTEM",
            )
        except Exception:
            pass

        self.stdout.write(self.style.SUCCESS("\n[OK] Best Estimate data seeded successfully!\n"))
