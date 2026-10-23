# ╔════════════════════════════════════════════════════════════╗
# ║  Name: seed_sellingout_customer_translations              ║
# ║  Type: Management Command                                  ║
# ║  Purpose: Seed translations for Missing Customer Mapping   ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/sales/management/commands/                     ║
# ║        seed_sellingout_customer_translations.py            ║
# ║  Created: Sep-2026 by UtandraJ                             ║
# ║  Updates: Oct/19-2026 - Standard header & comprehensive ID ║
# ╚════════════════════════════════════════════════════════════╝

"""Seed English and Indonesian labels for Outlet Customer Mapping (missing customers).

Usage:
    python manage.py seed_sellingout_customer_translations
    python manage.py seed_sellingout_customer_translations --force
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.base.models.translation_models import Translation, TranslationKey, TranslationModule
from apps.base.utils.translation_utils import clear_translation_cache


MODULE_CODE = "sellingout_customers"
MODULE_NAME = "Outlet Customer Mapping"

TRANSLATION_KEYS = {
    # ── Page Header & Navigation ──────────────────────────────
    "page_title": ("Missing Customers", "Pemetaan Outlet Tanpa Customer"),
    "breadcrumb_root": ("Territory Management", "Manajemen Wilayah"),
    "page_subtitle": ("Outlets with sales but no customer linked yet.", "Daftar outlet dengan transaksi penjualan yang belum terhubung ke master customer."),

    # ── Summary Stat Cards ────────────────────────────────────
    "stat_outlets": ("No Customer", "Tanpa Customer"),
    "stat_branches": ("Branches", "Cabang"),
    "stat_distributors": ("Distributors", "Distributor"),

    # ── Filter Bar ───────────────────────────────────────────
    "ph_search_outlet": ("Search outlet name...", "Cari nama outlet..."),
    "ph_search_code": ("Search code...", "Cari kode..."),
    "opt_all_branches": ("All Branches", "Semua Cabang"),
    "opt_all_distributors": ("All Distributors", "Semua Distributor"),
    "btn_search": ("Search", "Cari"),
    "btn_clear": ("Clear", "Reset"),

    # ── Data Table ───────────────────────────────────────────
    "col_outlet": ("Outlet", "Outlet"),
    "col_code": ("Code", "Kode"),
    "col_branch": ("Branch / Area", "Cabang / Area"),
    "col_distributor": ("Distributor", "Distributor"),
    "col_address": ("Address", "Alamat"),
    "col_actions": ("Actions", "Aksi"),
    "btn_choose_customer": ("Link Customer", "Hubungkan Customer"),
    "msg_no_outlets": ("No outlets found.", "Tidak ada outlet yang ditemukan."),

    # ── Pagination ───────────────────────────────────────────
    "lbl_page": ("Page", "Halaman"),
    "lbl_of": ("of", "dari"),
    "btn_previous": ("Previous", "Sebelumnya"),
    "btn_next": ("Next", "Berikutnya"),

    # ── Modal & Dynamic Content ──────────────────────────────
    "modal_title": ("Link Customer", "Hubungkan Customer"),
    "btn_close": ("Close", "Tutup"),
    "msg_loading": ("Loading...", "Memuat..."),
    "msg_load_error": ("Failed to load data.", "Gagal memuat data."),
    "msg_saving": ("Saving...", "Menyimpan..."),

    # ── Outlet Info Box ──────────────────────────────────────
    "lbl_outlet_to_map": ("Outlet to Map", "Outlet yang Dipetakan"),
    "lbl_name": ("Name", "Nama"),
    "lbl_code": ("Code", "Kode"),
    "lbl_type": ("Type", "Tipe"),
    "lbl_branch": ("Branch", "Cabang"),
    "lbl_distributor": ("Distributor", "Distributor"),
    "lbl_address": ("Address", "Alamat"),
    "lbl_location": ("Location", "Lokasi"),
    "lbl_regency": ("Regency", "Kabupaten/Kota"),
    "lbl_location_unknown": ("Unknown Location", "Lokasi Tidak Diketahui"),

    # ── Suggestions Section ──────────────────────────────────
    "section_suggestions": ("Smart Suggestions", "Saran Customer Otomatis"),
    "hint_suggestions": ("Similarity match 75% or higher.", "Tingkat kemiripan 75% ke atas."),
    "msg_no_suggestions": ("No similar customer found.", "Tidak ditemukan customer serupa."),
    "lbl_match": ("match", "cocok"),

    # ── Search Customer Section ──────────────────────────────
    "section_search": ("Search Customer", "Cari Customer"),
    "ph_search_customer": ("Search customer name or code...", "Cari nama atau kode customer..."),
    "opt_all_provinces": ("All Provinces", "Semua Provinsi"),
    "btn_find": ("Find", "Temukan"),
    "msg_no_customers": ("No customers found.", "Customer tidak ditemukan."),
    "btn_details": ("Details", "Detail"),
    "btn_save_mapping": ("Save Mapping", "Simpan Pemetaan"),

    # ── Create Customer Section ──────────────────────────────
    "section_create": ("Create New Customer", "Buat Customer Baru"),
    "hint_create": ("If customer does not exist above.", "Jika customer tidak ada pada pilihan di atas."),
    "hint_code_optional": ("Customer code is optional.", "Kode customer bersifat opsional."),
    "btn_create_assign": ("Create & Link", "Buat & Hubungkan"),
    "btn_back": ("Back to List", "Kembali ke Daftar"),

    # ── Customer Comparison & Linked Outlets ─────────────────
    "lbl_compare_with": ("Compare with:", "Bandingkan dengan:"),
    "col_field": ("Field", "Kolom"),
    "col_selected_customer": ("Selected Customer", "Customer Terpilih"),
    "lbl_linked_outlets": ("Linked Outlets", "Outlet yang Sudah Terhubung"),
    "msg_no_linked_outlets": ("No linked outlets yet.", "Belum ada outlet terhubung."),
}


class Command(BaseCommand):
    help = "Seed translations for Outlet Customer Mapping"

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Update existing values")

    def handle(self, *args, **options):
        totals = {"keys": 0, "translations": 0, "updated": 0}
        with transaction.atomic():
            module, _ = TranslationModule.objects.get_or_create(
                code=MODULE_CODE,
                defaults={"name": MODULE_NAME, "status": 1},
            )
            for key, (en, id_value) in TRANSLATION_KEYS.items():
                translation_key, created = TranslationKey.objects.get_or_create(
                    module=module,
                    key=key,
                    defaults={"name": key, "default_value": en, "status": 1},
                )
                totals["keys"] += int(created)
                if options["force"] and translation_key.default_value != en:
                    translation_key.default_value = en
                    translation_key.save(update_fields=["default_value"])
                    totals["updated"] += 1
                for language, value in (("en", en), ("id", id_value)):
                    translation, created = Translation.objects.get_or_create(
                        translation_key=translation_key,
                        language=language,
                        defaults={"name": f"{key} ({language})", "value": value, "status": 1},
                    )
                    totals["translations"] += int(created)
                    if options["force"] and translation.value != value:
                        translation.value = value
                        translation.save(update_fields=["value"])
                        totals["updated"] += 1
        clear_translation_cache(MODULE_CODE)
        self.stdout.write(self.style.SUCCESS(
            f"{MODULE_CODE}: created {totals['keys']} keys and "
            f"{totals['translations']} translations; updated {totals['updated']} values."
        ))
