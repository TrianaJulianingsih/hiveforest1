# ╔════════════════════════════════════════════════════════════╗
# ║  Name: seed_branch_stock_menu                              ║
# ║  Type: Management Command                                  ║
# ║  Purpose: Seed CMS Menu, Permissions, and Translations     ║
# ║           for Branch Stock feature under BOM -> Stock       ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/bom/management/commands/seed_branch_stock_menu.py
# ║  Created: Oct/15-2026 by Antigravity                       ║
# ║  Updates: Oct/15-2026 - Initial creation                   ║
# ╚════════════════════════════════════════════════════════════╝

from django.core.management.base import BaseCommand
from apps.base.models.translation_models import TranslationModule, TranslationKey, Translation
from apps.base.models.permission_models import CMSPermission
from apps.cms.models.app_managers_models import ApplicationList
from apps.cms.models.module_managers_models import ModuleList
from apps.cms.models.menu_system_models import MenuItem


TRANSLATION_MODULE_CODE = "branch_stock"
TRANSLATION_MODULE_NAME = "Branch Stock Module"
TRANSLATION_MODULE_DESC = "Translations for Branch Stock Directory, Form, and Management"

TRANSLATION_KEYS = {
    # ── Page Titles & Headings ────────────────────────────────
    "page_title": ("Branch Stock", "Stok Cabang"),
    "page_subtitle": (
        "Manage branch stock levels, product distribution, and daily snapshots.",
        "Kelola level stok cabang, distribusi produk, dan snapshot inventaris harian."
    ),
    "form_subtitle": (
        "Fill in branch stock details below.",
        "Lengkapi rincian data stok cabang di bawah ini."
    ),
    "breadcrumb_bom": ("Business Operation Management", "Manajemen Operasi Bisnis"),
    "breadcrumb_stock": ("Stocks", "Stok"),
    "breadcrumb_branch_stock": ("Branch Stock", "Stok Cabang"),

    # ── Buttons & Actions ─────────────────────────────────────
    "btn_add": ("Add Branch Stock", "Tambah Stok Cabang"),
    "btn_edit": ("Edit", "Ubah"),
    "btn_back": ("Back", "Kembali"),
    "btn_cancel": ("Cancel", "Batal"),
    "btn_save": ("Save Record", "Simpan Data"),
    "btn_export": ("Export Excel", "Ekspor Excel"),
    "btn_reset": ("Reset Filters", "Reset Filter"),

    # ── Filters & Search ──────────────────────────────────────
    "search_placeholder": (
        "Search branch, product, group, team...",
        "Cari cabang, produk, group, team..."
    ),
    "status_all": ("All Status", "Semua Status"),
    "status_active": ("Active", "Aktif"),
    "status_inactive": ("Inactive", "Tidak Aktif"),
    "filter_all_branches": ("All Branches", "Semua Cabang"),

    # ── Table Columns ─────────────────────────────────────────
    "col_branch": ("Branch", "Cabang"),
    "col_trx_date": ("Trx Date", "Tgl Transaksi"),
    "col_product": ("Product", "Produk"),
    "col_team": ("Team", "Team / Subgroup"),
    "col_group": ("Group", "Group Produk"),
    "col_total_reg": ("Total Reg (Stock)", "Total Reg (Stok)"),
    "col_status": ("Status", "Status"),
    "col_actions": ("Actions", "Aksi"),

    # ── Form Fields ───────────────────────────────────────────
    "field_branch": ("Branch", "Cabang"),
    "field_trx_date": ("Transaction Date", "Tanggal Transaksi"),
    "field_product": ("Master Product", "Master Produk"),
    "field_product_name": ("Product Name / Label", "Nama / Label Produk"),
    "field_team": ("Product Subgroup (Team)", "Subgroup Produk (Team)"),
    "field_group": ("Product Group", "Group Produk"),
    "field_total_reg": ("Total Reg (Stock Qty)", "Total Reg (Jumlah Stok)"),
    "field_status": ("Status", "Status"),
    "field_remark": ("Remark", "Keterangan"),
    "field_description": ("Description", "Deskripsi"),
    "field_system_info": ("System Info", "Informasi Sistem"),

    # ── Alerts & Confirmation ─────────────────────────────────
    "confirm_delete_title": ("Are you sure?", "Apakah Anda yakin?"),
    "confirm_delete_text": (
        "Record will be moved to trash (Soft Delete):",
        "Data akan dipindahkan ke tempat sampah (Soft Delete):"
    ),
    "btn_confirm_delete": ("Yes, delete it!", "Ya, hapus!"),
    "deleted_title": ("Deleted!", "Dihapus!"),
    "deleted_success": ("Branch Stock successfully deleted.", "Data stok cabang berhasil dihapus."),
    "error_title": ("Failed!", "Gagal!"),
    "error_occurred": ("An error occurred while deleting.", "Terjadi kesalahan saat menghapus."),
    "no_data": ("No branch stock records found", "Tidak ada data stok cabang ditemukan"),
    "showing_info": ("Showing _START_ to _END_ of _TOTAL_ entries", "Menampilkan _START_ sampai _END_ dari _TOTAL_ data"),
    "showing_empty": ("Showing 0 to 0 of 0 entries", "Menampilkan 0 sampai 0 dari 0 data"),
    "show_entries": ("Show _MENU_ entries", "Tampilkan _MENU_ data"),
}


class Command(BaseCommand):
    help = "Seed CMS Menu, Permissions, and Translations for Branch Stock in Business Operation -> Stock"

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Force overwrite existing translations and menu configuration",
        )

    def handle(self, *args, **options):
        force = options["force"]
        self.stdout.write(self.style.MIGRATE_HEADING("=== Seeding Branch Stock Menu & Translations ==="))

        # ── 1. Seed Translations ───────────────────────────────────────
        self.stdout.write(self.style.HTTP_INFO("\n[1/3] Seeding Multi-Language Translations (ID & EN)..."))
        module, mod_created = TranslationModule.objects.get_or_create(
            code=TRANSLATION_MODULE_CODE,
            defaults={
                "name": TRANSLATION_MODULE_NAME,
                "description": TRANSLATION_MODULE_DESC,
            },
        )
        if mod_created:
            self.stdout.write(self.style.SUCCESS(f"  [+] TranslationModule created: {module.name}"))
        else:
            self.stdout.write(f"  [=] TranslationModule exists: {module.name}")

        created_keys = 0
        updated_keys = 0
        created_trans = 0
        updated_trans = 0

        for key_name, (en_val, id_val) in TRANSLATION_KEYS.items():
            tkey, k_created = TranslationKey.objects.get_or_create(
                module=module,
                key=key_name,
                defaults={
                    "name": key_name.replace("_", " ").title(),
                    "default_value": en_val,
                    "status": 1,
                },
            )
            if k_created:
                created_keys += 1
            elif force:
                tkey.default_value = en_val
                tkey.name = key_name.replace("_", " ").title()
                tkey.save(update_fields=["default_value", "name"])
                updated_keys += 1

            # English
            t_en, en_created = Translation.objects.get_or_create(
                translation_key=tkey,
                language="en",
                defaults={"value": en_val, "status": 1},
            )
            if en_created:
                created_trans += 1
            elif force:
                t_en.value = en_val
                t_en.save(update_fields=["value"])
                updated_trans += 1

            # Indonesian
            t_id, id_created = Translation.objects.get_or_create(
                translation_key=tkey,
                language="id",
                defaults={"value": id_val, "status": 1},
            )
            if id_created:
                created_trans += 1
            elif force:
                t_id.value = id_val
                t_id.save(update_fields=["value"])
                updated_trans += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"  Translations seeded: Keys (created={created_keys}, updated={updated_keys}) | "
                f"Values (created={created_trans}, updated={updated_trans})"
            )
        )

        # ── 2. Seed CMS Menu Item ──────────────────────────────────────
        self.stdout.write(self.style.HTTP_INFO("\n[2/3] Seeding CMS Menu Item in Business Operation -> Stock..."))

        # Find or create Application: Business Operation Management (id=5 / code=BO)
        app = (
            ApplicationList.objects.filter(id=5).first()
            or ApplicationList.objects.filter(code__iexact="BO").first()
            or ApplicationList.objects.filter(name__icontains="Business Operation").first()
        )
        if not app:
            app, _ = ApplicationList.objects.get_or_create(
                code="BO",
                defaults={"name": "Business Operation Management", "initial": "BOM", "status": 1},
            )

        # Find or create Module: Stocks Module (id=18 / code=BO-Stock)
        mod = (
            ModuleList.objects.filter(id=18).first()
            or ModuleList.objects.filter(name__icontains="Stock", application=app).first()
            or ModuleList.objects.filter(code__icontains="Stock", application=app).first()
        )
        if not mod:
            mod, _ = ModuleList.objects.get_or_create(
                code="BO-Stock",
                application=app,
                defaults={"name": "Stocks Module", "initial": "STOCK", "status": 1},
            )

        menu_code = "BO-STOCK-01"
        menu_url = "/bom/stock/branch-stock/"
        menu_item, item_created = MenuItem.objects.get_or_create(
            code=menu_code,
            defaults={
                "name": "Branch Stock",
                "shortname": "Branch Stock",
                "initial": "BSTK",
                "application": app,
                "module": mod,
                "icon": "nav-icon fas fa-cubes",
                "url": menu_url,
                "order": 2,
                "status": 1,
                "deleted": False,
            },
        )
        if item_created:
            self.stdout.write(
                self.style.SUCCESS(f"  [+] Menu Item created : {menu_item.name} ({menu_url})")
            )
        else:
            menu_item.name = "Branch Stock"
            menu_item.shortname = "Branch Stock"
            menu_item.initial = "BSTK"
            menu_item.url = menu_url
            menu_item.application = app
            menu_item.module = mod
            menu_item.icon = "nav-icon fas fa-cubes"
            menu_item.status = 1
            menu_item.deleted = False
            menu_item.save()
            self.stdout.write(
                self.style.SUCCESS(f"  [^] Menu Item updated : {menu_item.name} ({menu_item.code})")
            )

        # ── 3. Map Permissions to Roles ────────────────────────────────
        self.stdout.write(self.style.HTTP_INFO("\n[3/3] Synchronizing CMS Menu Permissions..."))
        sibling_menus = MenuItem.objects.filter(module=mod).exclude(id=menu_item.id)
        assigned_count = 0
        if sibling_menus.exists():
            perms = CMSPermission.objects.filter(menu__in=sibling_menus).distinct()
            for perm in perms:
                if not perm.menu.filter(id=menu_item.id).exists():
                    perm.menu.add(menu_item)
                    assigned_count += 1

        self.stdout.write(
            self.style.SUCCESS(f"  Menu mapped to {assigned_count} CMSPermission role profile(s).")
        )

        self.stdout.write(
            self.style.SUCCESS("\nAll Branch Stock menu items, permissions, and translations seeded successfully!")
        )
