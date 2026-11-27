# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Seed Distributor Translations                       ║
# ║  Type: Command                                             ║
# ║  Purpose: Comprehensive translations seeder for Sales      ║
# ║           Distributors (ID & EN)                           ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/sales/management/commands/seed_distributor_... ║
# ║  Created: 2026-10-19 by Antigravity                        ║
# ║  Updates: 2026-10-19 - Initial creation                    ║
# ╚════════════════════════════════════════════════════════════╝
from django.core.management.base import BaseCommand
from apps.base.models.translation_models import TranslationModule, TranslationKey, Translation
from apps.base.utils.translation_utils import clear_translation_cache

TRANSLATION_MODULE_CODE = "distributor"
TRANSLATION_MODULE_NAME = "Distributor Module"
TRANSLATION_MODULE_DESC = "Translations for Sales Distributor Directory and Master"

TRANSLATION_KEYS = {
    # ── Page Titles & Headings ────────────────────────────────
    "page_title": ("Distributor Directory", "Direktori Distributor"),
    "page_subtitle": ("Master partner distributors, entities, and distribution network", "Master mitra distributor, entitas, dan jaringan distribusi"),
    "breadcrumb_sales": ("Sales", "Penjualan"),
    "breadcrumb_distributors": ("Distributors", "Distributor"),
    "registered_records": ("records", "data"),

    # ── Action Buttons & Links ─────────────────────────────────
    "btn_json_api": ("JSON API", "API JSON"),
    "btn_filter": ("Filter", "Filter"),
    "btn_reset": ("Reset", "Reset"),
    "btn_search": ("Search", "Cari"),

    # ── KPI Cards ──────────────────────────────────────────────
    "stat_total": ("Total Distributors", "Total Distributor"),
    "stat_active": ("Active Distributors", "Distributor Aktif"),
    "stat_inactive": ("Inactive Distributors", "Distributor Non-Aktif"),
    "unit_distributors": ("Distributors", "Distributor"),

    # ── Table & Filter Labels ──────────────────────────────────
    "panel_title": ("Registered Distributors", "Distributor Terdaftar"),
    "records_found": ("records", "data"),
    "filter_all": ("All Status", "Semua Status"),
    "filter_active": ("Active", "Aktif"),
    "filter_inactive": ("Inactive", "Non-Aktif"),
    "col_id": ("#", "#"),
    "col_code": ("Code", "Kode"),
    "col_name": ("Distributor Name", "Nama Distributor"),
    "col_initial": ("Initial", "Inisial"),
    "col_shortname": ("Short Name", "Nama Singkat"),
    "col_company": ("Company / Entity", "Perusahaan / Entitas"),
    "col_status": ("Status", "Status"),
    "col_created": ("Registered Date", "Tanggal Terdaftar"),
    "status_active": ("Active", "Aktif"),
    "status_inactive": ("Inactive", "Non-Aktif"),
    "empty_title": ("No distributors registered yet.", "Belum ada distributor terdaftar."),
    "search_placeholder": ("Search distributor code, name, or entity...", "Cari kode, nama distributor, atau entitas..."),
    "show_entries": ("Show _MENU_ entries", "Tampilkan _MENU_ entri"),
    "showing_info": ("Showing _START_ to _END_ of _TOTAL_ entries", "Menampilkan _START_ sampai _END_ dari _TOTAL_ entri"),
}


class Command(BaseCommand):
    help = "Seed ID and EN translation keys for the Sales Distributor module"

    def handle(self, *args, **options):
        self.stdout.write("=== SEEDING SALES DISTRIBUTOR TRANSLATIONS ===")

        module, _ = TranslationModule.objects.update_or_create(
            code=TRANSLATION_MODULE_CODE,
            defaults={
                "name": TRANSLATION_MODULE_NAME,
                "description": TRANSLATION_MODULE_DESC,
            },
        )
        self.stdout.write(f"[=] Module ready: {module.name} ({module.code})")

        created_count = 0
        updated_count = 0

        for key, (en_val, id_val) in TRANSLATION_KEYS.items():
            trans_key, k_created = TranslationKey.objects.update_or_create(
                module=module,
                key=key,
                defaults={"default_value": en_val},
            )
            if k_created:
                created_count += 1

            # English
            Translation.objects.update_or_create(
                translation_key=trans_key,
                language="en",
                defaults={"value": en_val},
            )
            # Indonesian
            Translation.objects.update_or_create(
                translation_key=trans_key,
                language="id",
                defaults={"value": id_val},
            )
            updated_count += 1

        clear_translation_cache(TRANSLATION_MODULE_CODE)
        self.stdout.write(
            self.style.SUCCESS(
                f"[✓] Successfully seeded {updated_count} translation keys (ID & EN) for '{TRANSLATION_MODULE_CODE}'!"
            )
        )
