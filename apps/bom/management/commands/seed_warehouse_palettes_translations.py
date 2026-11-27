# ╔════════════════════════════════════════════════════════════╗
# ║  Name: seed_warehouse_palettes_translations                 ║
# ║  Type: Management Command                                  ║
# ║  Purpose: Seed Multi-language Translations (ID & EN) for   ║
# ║           Warehouse Palettes in BOM Module                 ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/bom/management/commands/seed_warehouse_palettes_translations.py
# ║  Created: Oct/15-2026 by Antigravity                       ║
# ║  Updates: Oct/15-2026 - Initial creation                   ║
# ╚════════════════════════════════════════════════════════════╝

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.base.models.translation_models import (
    TranslationModule,
    TranslationKey,
    Translation,
)
from apps.base.utils.translation_utils import clear_translation_cache


WAREHOUSE_PALETTES_TRANSLATIONS = {
    # ── Page Titles & Headings ────────────────────────────────
    "page_title": ("Warehouse Palettes", "Kapasitas Palet Gudang"),
    "page_subtitle": (
        "Manage warehouse pallet capacities, ambient & AC room allocations, and branch assignments.",
        "Kelola kapasitas palet gudang, alokasi ruangan ambient & AC, serta penugasan cabang."
    ),
    "page_add": ("Add Warehouse Palette", "Tambah Palet Gudang"),
    "page_edit": ("Edit Warehouse Palette", "Ubah Palet Gudang"),
    "breadcrumb_bom": ("Business Operation", "Operasi Bisnis"),
    "breadcrumb_warehouse": ("Warehouse Palettes", "Palet Gudang"),

    # ── Buttons & Actions ─────────────────────────────────────
    "btn_add": ("Add Warehouse Palette", "Tambah Palet Gudang"),
    "btn_save": ("Save Record", "Simpan Data"),
    "btn_back": ("Back to List", "Kembali ke Daftar"),
    "btn_cancel": ("Cancel", "Batal"),
    "btn_reset": ("Reset Filters", "Reset Filter"),
    "btn_confirm_delete": ("Yes, delete it!", "Ya, hapus!"),

    # ── Filters & Search ──────────────────────────────────────
    "search_placeholder": (
        "Search code, name, branch, company...",
        "Cari kode, nama, cabang, perusahaan..."
    ),
    "status_all": ("All Status", "Semua Status"),
    "status_active": ("Active", "Aktif"),
    "status_inactive": ("Inactive", "Tidak Aktif"),
    "filter_all_branches": ("All Branches", "Semua Cabang"),

    # ── Table Columns ─────────────────────────────────────────
    "col_code": ("Code", "Kode"),
    "col_name": ("Name", "Nama"),
    "col_branch": ("Branch", "Cabang"),
    "col_company": ("Company", "Perusahaan"),
    "col_ambient": ("Ambient", "Ambient"),
    "col_acroom": ("AC Room", "Ruang AC"),
    "col_capacity": ("Capacity", "Kapasitas"),
    "col_status": ("Status", "Status"),
    "col_action": ("Action", "Aksi"),

    # ── DataTables & Feedback ─────────────────────────────────
    "no_data": ("No warehouse palettes found", "Tidak ada palet gudang yang ditemukan"),
    "showing_info": (
        "Showing _START_ to _END_ of _TOTAL_ entries",
        "Menampilkan _START_ sampai _END_ dari _TOTAL_ data"
    ),
    "showing_empty": ("Showing 0 to 0 of 0 entries", "Menampilkan 0 sampai 0 dari 0 data"),
    "show_entries": ("Show _MENU_ entries", "Tampilkan _MENU_ entri"),
    "confirm_delete_title": ("Are you sure?", "Apakah Anda yakin?"),
    "confirm_delete_text": (
        "Record will be moved to trash (Soft Delete):",
        "Data akan dipindahkan ke tempat sampah (Hapus Sementara):"
    ),
    "deleted_title": ("Deleted!", "Terhapus!"),
    "deleted_success": ("Warehouse Palette successfully deleted.", "Palet gudang berhasil dihapus."),
    "error_title": ("Failed!", "Gagal!"),
    "error_occurred": ("An error occurred while deleting.", "Terjadi kesalahan saat menghapus."),
}


class Command(BaseCommand):
    help = "Seed Multi-language Translations for Warehouse Palettes in BOM"

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Force overwrite existing translation values.",
        )

    def handle(self, *args, **options):
        force = options.get("force", False)
        self.stdout.write(self.style.NOTICE("=== Seeding Warehouse Palettes Translations ==="))

        with transaction.atomic():
            trans_mod, _ = TranslationModule.objects.get_or_create(
                code="warehouse_palettes",
                defaults={
                    "name": "Warehouse Palettes",
                    "description": "Translations for Warehouse Palettes feature in BOM",
                },
            )

            created_keys = 0
            updated_trans = 0

            for key, (en_val, id_val) in WAREHOUSE_PALETTES_TRANSLATIONS.items():
                tkey, tkey_created = TranslationKey.objects.get_or_create(
                    module=trans_mod,
                    key=key,
                    defaults={"name": key, "default_value": en_val},
                )
                if tkey_created:
                    created_keys += 1

                for lang_code, text_val in [("en", en_val), ("id", id_val)]:
                    t_obj, t_created = Translation.objects.get_or_create(
                        translation_key=tkey,
                        language=lang_code,
                        defaults={"name": f"{key} ({lang_code})", "value": text_val},
                    )
                    if not t_created and force:
                        t_obj.value = text_val
                        t_obj.save()
                        updated_trans += 1

            self.stdout.write(
                self.style.SUCCESS(
                    f"  [+] Translations seeded: {len(WAREHOUSE_PALETTES_TRANSLATIONS)} keys processed "
                    f"({created_keys} new keys, {updated_trans} updated)."
                )
            )

        # Invalidate cache for immediate propagation
        clear_translation_cache("warehouse_palettes")
        self.stdout.write(self.style.SUCCESS("[✓] Warehouse Palettes translations seeded successfully."))
