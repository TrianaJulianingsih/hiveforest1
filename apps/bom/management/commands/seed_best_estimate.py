# ╔════════════════════════════════════════════════════════════╗
# ║  Name: seed_best_estimate                                  ║
# ║  Type: Command                                             ║
# ║  Purpose: Management command to seed translations, CMS     ║
# ║           menu items, and import/export Best Estimate data ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/bom/management/commands/seed_best_estimate.py  ║
# ║  Created: 2026-10-15 by Senior Django Developer            ║
# ║  Updates: 2026-10-16 - Add dry-run support, robust lookups, ║
# ║           default fixture fallback, and system logging     ║
# ╚════════════════════════════════════════════════════════════╝

import os
import json
from datetime import datetime
from decimal import Decimal
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.base.models.translation_models import TranslationModule, TranslationKey, Translation
from apps.base.models.permission_models import CMSPermission
from apps.base.models.system_log_models import LogAction, LogStatus
from apps.base.services.system_log_service import SystemLogService
from apps.cms.models.app_managers_models import ApplicationList
from apps.cms.models.module_managers_models import ModuleList
from apps.cms.models.menu_system_models import MenuItem

from apps.bom.models.best_estimate_models import (
    BestEstimate,
    BestEstimateDetail,
    BestEstimateMonthlyTarget,
    BestEstimateStatus,
)
from apps.bom.repositories.best_estimate_repository import BestEstimateRepository
from apps.bom.services.best_estimate_service import BestEstimateService
from apps.humancapital.models import Assignment, Employee
from apps.sales.models import Product, SalesRegion, SalesArea


TRANSLATION_MODULE_CODE = "best_estimate"
TRANSLATION_MODULE_NAME = "Best Estimate"
TRANSLATION_MODULE_DESC = "Translations for Best Estimate Sales planning and RM review"

TRANSLATION_KEYS = {
    # ── Page Titles & Headings ────────────────────────────────
    "page_title": ("Best Estimate Sales", "Best Estimate Penjualan"),
    "page_list": ("Best Estimates List", "Daftar Best Estimate"),
    "page_add": ("Add Best Estimate", "Tambah Best Estimate"),
    "page_edit": ("Edit Best Estimate", "Ubah Best Estimate"),
    "rm_dashboard_title": ("Best Estimate - Regional Manager View", "Best Estimate - Tampilan Regional Manager"),
    "rm_dashboard_subtitle": (
        "Overview and approval dashboard for Regional Managers",
        "Dashboard ikhtisar dan persetujuan untuk Regional Manager",
    ),
    "title_create": ("Create Best Estimate", "Buat Best Estimate"),

    # ── Action Buttons ────────────────────────────────────────
    "btn_add": ("Add", "Tambah"),
    "btn_back": ("Back", "Kembali"),
    "btn_back_worksheet": ("Back to Worksheet", "Kembali ke Worksheet"),
    "btn_save": ("Save Draft", "Simpan Draft"),
    "btn_submit": ("Submit", "Kirim"),
    "btn_approve": ("Approve", "Setujui"),
    "btn_reject": ("Reject", "Tolak"),
    "btn_filter": ("Filter", "Saring"),
    "btn_reset": ("Reset", "Atur Ulang"),
    "btn_export": ("Export", "Ekspor"),
    "btn_export_excel": ("Export Excel", "Ekspor Excel"),
    "btn_yes": ("Yes", "Ya"),
    "btn_cancel": ("Cancel", "Batal"),
    "btn_view": ("View", "Lihat"),
    "btn_review": ("Review", "Tinjau"),

    # ── Column Headers ────────────────────────────────────────
    "col_period": ("Period", "Periode"),
    "col_region": ("Region", "Wilayah"),
    "col_area": ("Area", "Area"),
    "col_am": ("Area Manager", "Area Manager"),
    "col_rm": ("Regional Manager", "Regional Manager"),
    "col_status": ("Status", "Status"),
    "col_actions": ("Actions", "Aksi"),
    "col_product": ("Product", "Produk"),
    "col_avg_hjp": ("Avg HJP", "Rata-rata HJP"),
    "col_avg_unit": ("Avg Unit (6M)", "Rata-rata Unit (6 Bulan)"),
    "col_avg_value": ("Avg Value (6M)", "Rata-rata Nilai (6 Bulan)"),
    "col_target_hjp": ("Target HJP", "Target HJP"),
    "col_target_unit": ("Target Unit", "Target Unit"),
    "col_target_value": ("Target Value", "Target Nilai"),
    "col_be_month1": ("Est Month 1 Unit", "Est Unit Bulan 1"),
    "col_be_month2": ("Est Month 2 Unit", "Est Unit Bulan 2"),
    "col_be_month3": ("Est Month 3 Unit", "Est Unit Bulan 3"),
    "col_be_value": ("Est Month 1 Value", "Est Nilai Bulan 1"),
    "col_achievement": ("Achievement (%)", "Pencapaian (%)"),
    "col_growth": ("Growth (%)", "Pertumbuhan (%)"),

    # ── Status & Dialogs ──────────────────────────────────────
    "confirm_title": ("Confirmation", "Konfirmasi"),
    "confirm_submit": (
        "Are you sure you want to submit this Best Estimate? You won't be able to edit it anymore.",
        "Apakah Anda yakin ingin mengirim Best Estimate ini? Anda tidak akan dapat mengubahnya lagi.",
    ),
    "confirm_approve": (
        "Are you sure you want to approve this Best Estimate?",
        "Apakah Anda yakin ingin menyetujui Best Estimate ini?",
    ),
    "confirm_reject": (
        "Are you sure you want to reject this Best Estimate?",
        "Apakah Anda yakin ingin menolak Best Estimate ini?",
    ),
    "success_save": ("Draft saved successfully.", "Draft berhasil disimpan."),
    "success_submit": ("Best Estimate submitted successfully.", "Best Estimate berhasil dikirim."),
    "success_approve": ("Best Estimate approved successfully.", "Best Estimate berhasil disetujui."),
    "success_reject": ("Best Estimate rejected successfully.", "Best Estimate berhasil ditolak."),
    "err_no_data": ("No data available.", "Tidak ada data."),
    "sum_total": ("Total", "Total"),
    "sum_overall": ("Overall Summary", "Ringkasan Keseluruhan"),
    "select_period": ("Select Period", "Pilih Periode"),
    "status_draft": ("Draft", "Draft"),
    "status_review": ("Under Review", "Dalam Tinjauan"),
    "status_selesai": ("Completed", "Selesai"),
}


class Command(BaseCommand):
    help = "Seed translations, CMS Menu items, and initial data for Best Estimate module"

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Overwrite existing translation, menu, and imported records",
        )
        parser.add_argument(
            "--seed-data",
            action="store_true",
            help="Seed Best Estimate header and detail records for active AMs in the target period",
        )
        parser.add_argument(
            "--period",
            type=str,
            default=None,
            help="Target period in YYYY-MM format (e.g. 2026-09)",
        )
        parser.add_argument(
            "--status",
            type=str,
            default="draft",
            choices=["draft", "review", "selesai"],
            help="Status for seeded headers (default: draft)",
        )
        parser.add_argument(
            "--with-samples",
            action="store_true",
            help="Populate non-zero sample/average values for estimate columns (month 1, 2, 3)",
        )
        parser.add_argument(
            "--skip-menu",
            action="store_true",
            help="Skip menu and translation seeding",
        )
        parser.add_argument(
            "--export-file",
            type=str,
            default=None,
            help="Export Best Estimate DB data to a portable JSON file (e.g. --export-file data.json)",
        )
        parser.add_argument(
            "--import-file",
            type=str,
            default=None,
            help="Import Best Estimate DB data from a portable JSON file (e.g. --import-file data.json)",
        )
        parser.add_argument(
            "--import-dev-data",
            action="store_true",
            help="Import Best Estimate DB data from bundled apps/bom/fixtures/best_estimate_data.json",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simulate import and validate references without saving changes",
        )

    def handle(self, *args, **options):
        force = options["force"]
        seed_data = options["seed_data"]
        period_str = options["period"]
        status_choice = options["status"]
        with_samples = options["with_samples"]
        skip_menu = options["skip_menu"]
        export_file = options["export_file"]
        import_file = options["import_file"]
        import_dev_data = options["import_dev_data"]
        dry_run = options["dry_run"]

        self.stdout.write(
            self.style.MIGRATE_HEADING("=== Best Estimate Module Management ===")
        )

        if dry_run:
            self.stdout.write(
                self.style.WARNING("  [DRY-RUN MODE] No changes will be saved to the database.\n")
            )

        # 1. Export Data mode
        if export_file:
            self._export_to_json(export_file, period_str)
            return

        # 2. Import Data mode
        if import_file or import_dev_data:
            target_import_file = import_file
            if not target_import_file:
                target_import_file = os.path.join(
                    settings.BASE_DIR, "apps", "bom", "fixtures", "best_estimate_data.json"
                )

            if not skip_menu and not dry_run:
                self._seed_translations(force)
                self._seed_menu_items(force)
                self._sync_permissions()

            self._import_from_json(target_import_file, force=force, dry_run=dry_run)
            self.stdout.write(self.style.SUCCESS("\n[OK] Import completed successfully!\n"))
            return

        # 3. Standard Seeding mode
        if not skip_menu:
            self._seed_translations(force)
            self._seed_menu_items(force)
            self._sync_permissions()

        if seed_data:
            self._seed_best_estimate_data(period_str, status_choice, with_samples, force)
        else:
            self.stdout.write(
                self.style.NOTICE(
                    "\nTip: Use --seed-data to generate templates for AMs, or --export-file / --import-file to migrate DB data."
                )
            )

        self.stdout.write(
            self.style.SUCCESS("\n[OK] Best Estimate operations completed successfully!\n")
        )

    def _seed_translations(self, force):
        self.stdout.write(self.style.HTTP_INFO("\n[1/3] Seeding Translations..."))

        module, mod_created = TranslationModule.objects.get_or_create(
            code=TRANSLATION_MODULE_CODE,
            defaults={
                "name": TRANSLATION_MODULE_NAME,
                "description": TRANSLATION_MODULE_DESC,
                "status": 1,
            },
        )
        if mod_created:
            self.stdout.write(self.style.SUCCESS(f"  [+] Created TranslationModule: {module.code}"))
        else:
            self.stdout.write(f"  [=] Using existing TranslationModule: {module.code}")

        keys_created = 0
        translations_updated = 0

        for key_code, (en_val, id_val) in TRANSLATION_KEYS.items():
            trans_key, key_created = TranslationKey.objects.get_or_create(
                module=module,
                key=key_code,
                defaults={
                    "name": key_code.replace("_", " ").title(),
                    "default_value": en_val,
                    "status": 1,
                },
            )
            if key_created:
                keys_created += 1

            for lang_code, text_val in [("en", en_val), ("id", id_val)]:
                trans, created = Translation.objects.get_or_create(
                    translation_key=trans_key,
                    language=lang_code,
                    defaults={"value": text_val, "status": 1},
                )
                if not created and force:
                    trans.value = text_val
                    trans.save()
                    translations_updated += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"  Translations done: {keys_created} new keys created, {len(TRANSLATION_KEYS)} keys verified."
            )
        )

    def _seed_menu_items(self, force):
        self.stdout.write(self.style.HTTP_INFO("\n[2/3] Seeding CMS Menu Items..."))

        app = (
            ApplicationList.objects.filter(id=5).first()
            or ApplicationList.objects.filter(name__icontains="Operation").first()
            or ApplicationList.objects.filter(code__icontains="BO").first()
            or ApplicationList.objects.first()
        )

        if not app:
            app, _ = ApplicationList.objects.get_or_create(
                code="BOM",
                defaults={"name": "Business Operation Management", "order": 5, "status": 1},
            )

        mod = (
            ModuleList.objects.filter(id=21).first()
            or ModuleList.objects.filter(name__icontains="Best Estimate").first()
            or (ModuleList.objects.filter(application=app).first() if app else None)
        )

        if not mod:
            mod, _ = ModuleList.objects.get_or_create(
                code="BO-BestEstimate",
                defaults={"name": "Best Estimate", "application": app, "order": 1, "status": 1},
            )

        # Menu 1: Best Estimate AM Worksheet
        menu_main, main_created = MenuItem.objects.get_or_create(
            code="BO906",
            defaults={
                "name": "Best Estimate",
                "shortname": "Best Estimate",
                "initial": "BE",
                "application": app,
                "module": mod,
                "icon": "fas fa-calculator menu-icon",
                "url": "/bom/best-estimate/",
                "order": 6,
                "status": 1,
                "deleted": False,
            },
        )
        if main_created:
            self.stdout.write(self.style.SUCCESS(f"  [+] Menu Item created : {menu_main.name} ({menu_main.url})"))
        else:
            if not menu_main.module and mod:
                menu_main.module = mod
            if not menu_main.application and app:
                menu_main.application = app
            if force:
                menu_main.name = "Best Estimate"
                menu_main.shortname = "Best Estimate"
                menu_main.url = "/bom/best-estimate/"
                menu_main.icon = "fas fa-calculator menu-icon"
                menu_main.order = 6
                menu_main.status = 1
                menu_main.deleted = False
                menu_main.module = mod
                menu_main.application = app
                menu_main.save()
                self.stdout.write(self.style.SUCCESS(f"  [^] Menu Item updated : {menu_main.name}"))
            else:
                menu_main.save()
                self.stdout.write(f"  [=] Menu Item exists  : {menu_main.name} ({menu_main.code})")

        # Menu 2: Best Estimate RM Review
        menu_rm, rm_created = MenuItem.objects.get_or_create(
            code="BO906-RM",
            defaults={
                "name": "Best Estimate RM Review",
                "shortname": "BE RM Review",
                "initial": "BE RM",
                "application": app,
                "module": mod,
                "icon": "fas fa-clipboard-check menu-icon",
                "url": "/bom/best-estimate/rm-view/",
                "order": 7,
                "status": 1,
                "deleted": False,
            },
        )
        if rm_created:
            self.stdout.write(self.style.SUCCESS(f"  [+] Menu Item created : {menu_rm.name} ({menu_rm.url})"))
        else:
            if not menu_rm.module and mod:
                menu_rm.module = mod
            if not menu_rm.application and app:
                menu_rm.application = app
            if force:
                menu_rm.name = "Best Estimate RM Review"
                menu_rm.shortname = "BE RM Review"
                menu_rm.url = "/bom/best-estimate/rm-view/"
                menu_rm.icon = "fas fa-clipboard-check menu-icon"
                menu_rm.order = 7
                menu_rm.status = 1
                menu_rm.deleted = False
                menu_rm.module = mod
                menu_rm.application = app
                menu_rm.save()
                self.stdout.write(self.style.SUCCESS(f"  [^] Menu Item updated : {menu_rm.name}"))
            else:
                menu_rm.save()
                self.stdout.write(f"  [=] Menu Item exists  : {menu_rm.name} ({menu_rm.code})")

    def _sync_permissions(self):
        self.stdout.write(self.style.HTTP_INFO("\n[3/3] Synchronizing Menu Permissions..."))
        menu_main = MenuItem.objects.filter(code="BO906").first()
        menu_rm = MenuItem.objects.filter(code="BO906-RM").first()

        assigned_perms = 0
        if menu_main:
            permissions = CMSPermission.objects.filter(menu__url__icontains="/bom/").distinct()
            for perm in permissions:
                if not perm.menu.filter(id=menu_main.id).exists():
                    perm.menu.add(menu_main)
                    assigned_perms += 1
                if menu_rm and not perm.menu.filter(id=menu_rm.id).exists():
                    perm.menu.add(menu_rm)
                    assigned_perms += 1

        self.stdout.write(self.style.SUCCESS(f"  Permission mapped to {assigned_perms} CMSPermission role profile(s)."))

    @transaction.atomic
    def _seed_best_estimate_data(self, period_str, status_choice, with_samples, force):
        self.stdout.write(self.style.HTTP_INFO("\n[+] Seeding Best Estimate Header & Detail Records..."))

        if period_str:
            try:
                target_period = datetime.strptime(period_str, "%Y-%m").date().replace(day=1)
            except ValueError:
                target_period = timezone.localdate().replace(day=1)
        else:
            target_period = timezone.localdate().replace(day=1)

        self.stdout.write(f"  Target Period : {target_period.strftime('%B %Y')}")
        self.stdout.write(f"  Target Status : {status_choice.upper()}")

        am_assignments = Assignment.objects.select_related(
            "employee",
            "position",
            "position__parent",
        ).filter(
            title_id=BestEstimateRepository.AM_TITLE_ID,
            terminated__isnull=True,
            deleted=False,
            employee__isnull=False,
        ).order_by("employee__name")

        if not am_assignments.exists():
            self.stdout.write(self.style.WARNING("  [!] No active Area Manager (AM) assignments found."))
            return

        self.stdout.write(f"  Found {am_assignments.count()} active AM assignment(s).")
        products = list(Product.objects.filter(deleted=False, status=1).order_by("code", "name"))
        self.stdout.write(f"  Found {len(products)} active product(s).")

        periods = BestEstimateService.get_estimate_periods(target_period)

        created_headers = 0
        skipped_headers = 0
        total_details = 0
        total_monthly_targets = 0

        for assignment in am_assignments:
            employee = assignment.employee
            region = BestEstimateRepository.get_region_by_assignment(assignment)
            if region is None:
                continue

            area = BestEstimateRepository.get_area(region)
            if area is None:
                continue

            rm_assignment = BestEstimateRepository.get_direct_manager_assignment(assignment)
            rm_employee = rm_assignment.employee if rm_assignment else None

            existing_header = BestEstimate.objects.filter(
                period=target_period,
                am=employee,
                deleted=False,
            ).first()

            if existing_header:
                if not force:
                    skipped_headers += 1
                    continue
                header = existing_header
                header.status = status_choice
                header.save()
            else:
                header = BestEstimate.objects.create(
                    period=target_period,
                    region_id=region.id,
                    area=area,
                    am=employee,
                    rm=rm_employee,
                    status=status_choice,
                )
                created_headers += 1

            existing_product_ids = set(
                BestEstimateDetail.objects.filter(header=header, deleted=False).values_list("product_id", flat=True)
            )

            new_details = []
            for product in products:
                if product.id in existing_product_ids:
                    continue

                detail = BestEstimateDetail(
                    header=header,
                    product=product,
                    avg_hjp=Decimal("0.00"),
                    avg_unit=Decimal("0.00"),
                    avg_value=Decimal("0.00"),
                    target_hjp=Decimal("0.00"),
                    target_unit=Decimal("0.00"),
                    be_month1_unit=Decimal("100.00") if with_samples else Decimal("0.00"),
                    be_month2_unit=Decimal("110.00") if with_samples else Decimal("0.00"),
                    be_month3_unit=Decimal("120.00") if with_samples else Decimal("0.00"),
                )
                new_details.append(detail)

            if new_details:
                BestEstimateDetail.objects.bulk_create(new_details, batch_size=500)
                total_details += len(new_details)

            new_monthly_targets = []
            existing_monthly_keys = set(
                BestEstimateMonthlyTarget.objects.filter(header=header, deleted=False).values_list("product_id", "period")
            )

            for product in products:
                sample_units = [Decimal("100.00"), Decimal("110.00"), Decimal("120.00")] if with_samples else [Decimal("0.00"), Decimal("0.00"), Decimal("0.00")]
                for idx, p in enumerate(periods):
                    if (product.id, p) in existing_monthly_keys:
                        continue
                    new_monthly_targets.append(
                        BestEstimateMonthlyTarget(
                            header=header,
                            product=product,
                            period=p,
                            unit=sample_units[idx],
                        )
                    )

            if new_monthly_targets:
                BestEstimateMonthlyTarget.objects.bulk_create(new_monthly_targets, batch_size=500)
                total_monthly_targets += len(new_monthly_targets)

        self.stdout.write(
            self.style.SUCCESS(
                f"  Summary: {created_headers} header(s) created, {skipped_headers} skipped, "
                f"{total_details} detail(s) created, {total_monthly_targets} monthly target(s) created."
            )
        )

    def _export_to_json(self, export_path, period_filter):
        self.stdout.write(self.style.HTTP_INFO(f"\n[Export] Exporting Best Estimate data to: {export_path}"))

        queryset = BestEstimate.objects.filter(deleted=False).select_related(
            "am", "rm", "region", "area"
        ).prefetch_related("details__product", "monthly_targets__product")

        if period_filter:
            try:
                target_p = datetime.strptime(period_filter, "%Y-%m").date().replace(day=1)
                queryset = queryset.filter(period=target_p)
            except ValueError:
                pass

        headers_data = []
        for header in queryset.order_by("period", "am__name"):
            h_dict = {
                "period": header.period.strftime("%Y-%m-%d"),
                "status": header.status,
                "am": {
                    "code": getattr(header.am, "code", "") or "",
                    "name": getattr(header.am, "name", "") or "",
                    "initial": getattr(header.am, "initial", "") or "",
                } if header.am else None,
                "rm": {
                    "code": getattr(header.rm, "code", "") or "",
                    "name": getattr(header.rm, "name", "") or "",
                    "initial": getattr(header.rm, "initial", "") or "",
                } if header.rm else None,
                "region": {
                    "code": getattr(header.region, "code", "") or "",
                    "name": getattr(header.region, "name", "") or "",
                } if header.region else None,
                "area": {
                    "code": getattr(header.area, "code", "") or "",
                    "name": getattr(header.area, "name", "") or "",
                } if header.area else None,
                "details": [],
                "monthly_targets": [],
            }

            for d in header.details.filter(deleted=False):
                h_dict["details"].append({
                    "product_code": getattr(d.product, "code", ""),
                    "product_name": getattr(d.product, "name", ""),
                    "avg_hjp": str(d.avg_hjp),
                    "avg_unit": str(d.avg_unit),
                    "avg_value": str(d.avg_value),
                    "target_hjp": str(d.target_hjp),
                    "target_unit": str(d.target_unit),
                    "be_month1_unit": str(d.be_month1_unit),
                    "be_month2_unit": str(d.be_month2_unit),
                    "be_month3_unit": str(d.be_month3_unit),
                })

            for mt in header.monthly_targets.filter(deleted=False):
                h_dict["monthly_targets"].append({
                    "product_code": getattr(mt.product, "code", ""),
                    "product_name": getattr(mt.product, "name", ""),
                    "period": mt.period.strftime("%Y-%m-%d"),
                    "unit": str(mt.unit),
                })

            headers_data.append(h_dict)

        export_payload = {
            "version": "1.0",
            "exported_at": timezone.now().isoformat(),
            "count": len(headers_data),
            "data": headers_data,
        }

        with open(export_path, "w", encoding="utf-8") as f:
            json.dump(export_payload, f, indent=2, ensure_ascii=False)

        self.stdout.write(
            self.style.SUCCESS(
                f"  [OK] Exported {len(headers_data)} Best Estimate header record(s) to '{export_path}'."
            )
        )

    @transaction.atomic
    def _import_from_json(self, import_path, force=False, dry_run=False):
        if not os.path.isabs(import_path):
            import_path = os.path.join(settings.BASE_DIR, import_path)

        self.stdout.write(self.style.HTTP_INFO(f"\n[Import] Importing Best Estimate data from: {import_path}"))

        if not os.path.exists(import_path):
            self.stdout.write(self.style.ERROR(f"  [ERROR] File not found: {import_path}"))
            return

        with open(import_path, "r", encoding="utf-8") as f:
            payload = json.load(f)

        data = payload.get("data", [])
        self.stdout.write(f"  Found {len(data)} record(s) in import payload.")

        imported_headers = 0
        skipped_headers = 0
        imported_details = 0
        imported_targets = 0

        # Caches for rapid lookups with case-insensitive and stripped fallback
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

        for item in data:
            period = datetime.strptime(item["period"], "%Y-%m-%d").date()
            status = item.get("status", "draft")

            am_info = item.get("am") or {}
            am = find_employee(am_info)

            if am is None:
                self.stdout.write(self.style.WARNING(f"  [!] Skipping header: AM '{am_info.get('name')}' not found."))
                skipped_headers += 1
                continue

            rm_info = item.get("rm") or {}
            rm = find_employee(rm_info)

            reg_info = item.get("region") or {}
            region = find_region(reg_info)

            area_info = item.get("area") or {}
            area = find_area(area_info)

            if region is None or area is None:
                self.stdout.write(
                    self.style.WARNING(f"  [!] Skipping header for AM '{am.name}': Region or Area not found.")
                )
                skipped_headers += 1
                continue

            header = BestEstimate.objects.filter(
                period=period,
                am=am,
                deleted=False,
            ).first()

            if header is None:
                if not dry_run:
                    header = BestEstimate.objects.create(
                        period=period,
                        region=region,
                        area=area,
                        am=am,
                        rm=rm,
                        status=status,
                    )
                else:
                    header = BestEstimate(
                        period=period,
                        region=region,
                        area=area,
                        am=am,
                        rm=rm,
                        status=status,
                    )
                imported_headers += 1
            else:
                if not force:
                    skipped_headers += 1
                    continue
                if not dry_run:
                    header.region = region
                    header.area = area
                    header.rm = rm
                    header.status = status
                    header.save()
                imported_headers += 1

            # Import Details
            for d in item.get("details", []):
                p_code = d.get("product_code")
                p_name = d.get("product_name")
                product = find_product(p_code, p_name)
                if not product:
                    continue

                if not dry_run:
                    BestEstimateDetail.objects.update_or_create(
                        header=header,
                        product=product,
                        deleted=False,
                        defaults={
                            "avg_hjp": Decimal(str(d.get("avg_hjp", 0))),
                            "avg_unit": Decimal(str(d.get("avg_unit", 0))),
                            "avg_value": Decimal(str(d.get("avg_value", 0))),
                            "target_hjp": Decimal(str(d.get("target_hjp", 0))),
                            "target_unit": Decimal(str(d.get("target_unit", 0))),
                            "be_month1_unit": Decimal(str(d.get("be_month1_unit", 0))),
                            "be_month2_unit": Decimal(str(d.get("be_month2_unit", 0))),
                            "be_month3_unit": Decimal(str(d.get("be_month3_unit", 0))),
                        },
                    )
                imported_details += 1

            # Import Monthly Targets
            for mt in item.get("monthly_targets", []):
                p_code = mt.get("product_code")
                p_name = mt.get("product_name")
                product = find_product(p_code, p_name)
                if not product:
                    continue

                p_date = datetime.strptime(mt["period"], "%Y-%m-%d").date()
                if not dry_run:
                    BestEstimateMonthlyTarget.objects.update_or_create(
                        header=header,
                        product=product,
                        period=p_date,
                        deleted=False,
                        defaults={
                            "unit": Decimal(str(mt.get("unit", 0))),
                        },
                    )
                imported_targets += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"  Summary: {imported_headers} header(s) imported/updated, {skipped_headers} skipped, "
                f"{imported_details} detail(s) synced, {imported_targets} monthly target(s) synced."
            )
        )

        if dry_run:
            transaction.set_rollback(True)
            self.stdout.write(
                self.style.WARNING("\n[DRY-RUN COMPLETE] Transaction successfully rolled back without committing.\n")
            )
            return

        try:
            SystemLogService.log(
                action=LogAction.CREATE if imported_headers > 0 else LogAction.UPDATE,
                module="bom",
                feature="Best Estimate Seeder",
                description=(
                    f"Imported Best Estimate data from {import_path}: {imported_headers} headers, "
                    f"{imported_details} details, {imported_targets} monthly targets."
                ),
                status=LogStatus.SUCCESS,
                log_type="SYSTEM",
            )
        except Exception:
            pass
