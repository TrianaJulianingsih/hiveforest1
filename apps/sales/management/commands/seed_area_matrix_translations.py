"""Seed English and Indonesian labels for Area Matrix.

Usage: python manage.py seed_area_matrix_translations [--force]
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.base.models.translation_models import Translation, TranslationKey, TranslationModule
from apps.base.utils.translation_utils import clear_translation_cache


MODULE_CODE = "area_matrix"
MODULE_NAME = "Area Matrix"
TRANSLATION_KEYS = {
    "page_title": ("Area Matrix", "Matriks Area"),
    "lbl_islands": ("Islands", "Pulau"),
    "lbl_provinces": ("Provinces", "Provinsi"),
    "lbl_businesses": ("Businesses", "Bisnis"),
    "lbl_organizations": ("Organizations", "Organisasi"),
    "lbl_region": ("Region", "Region"),
    "btn_apply": ("Apply", "Terapkan"),
    "msg_select_island": ("Please select at least one island to begin.", "Pilih setidaknya satu pulau untuk memulai."),
    "card_title": ("Selected Regencies & Areas", "Kabupaten/Kota dan Area Terpilih"),
    "col_island_code": ("ICode", "Kode Pulau"),
    "col_island": ("Island", "Pulau"),
    "col_province_code": ("PCode", "Kode Provinsi"),
    "col_province": ("Province", "Provinsi"),
    "col_regency_code": ("RCode", "Kode Kabupaten/Kota"),
    "col_regency": ("Regency", "Kabupaten/Kota"),
    "tip_select_all_area": ("Select all regencies for this area", "Pilih semua kabupaten/kota untuk area ini"),
    "modal_edit_title": ("Edit Area Mapping", "Ubah Pemetaan Area"),
    "modal_bulk_title": ("Bulk Map Area", "Pemetaan Area Sekaligus"),
    "lbl_area": ("Area", "Area"),
    "lbl_area_id": ("Area ID", "ID Area"),
    "lbl_status": ("Status", "Status"),
    "lbl_effective_date": ("Effective Date", "Tanggal Efektif"),
    "lbl_terminated_date": ("Terminated Date", "Tanggal Berakhir"),
    "btn_cancel": ("Cancel", "Batal"),
    "btn_delete": ("Delete", "Hapus"),
    "btn_save": ("Save", "Simpan"),
    "btn_activate": ("Activate", "Aktifkan"),
    "btn_deactivate": ("Deactivate", "Nonaktifkan"),
    "status_no_mapping": ("No Mapping", "Belum Dipetakan"),
    "status_active": ("Active", "Aktif"),
    "status_inactive": ("Inactive", "Tidak Aktif"),
    "msg_activate_hint": ("Will activate only inactive/unmapped regencies", "Hanya mengaktifkan kabupaten/kota yang belum aktif atau belum dipetakan"),
    "msg_deactivate_hint": ("Will deactivate only active regencies", "Hanya menonaktifkan kabupaten/kota yang aktif"),
    "btn_activating": ("Activating...", "Mengaktifkan..."),
    "btn_deactivating": ("Deactivating...", "Menonaktifkan..."),
    "msg_activation_done": ("Bulk activation completed:", "Aktivasi sekaligus selesai:"),
    "msg_deactivation_done": ("Bulk deactivation completed:", "Penonaktifan sekaligus selesai:"),
    "msg_mappings_activated": ("mappings activated,", "pemetaan diaktifkan,"),
    "msg_mappings_deactivated": ("mappings deactivated,", "pemetaan dinonaktifkan,"),
    "msg_already_active": ("already active (skipped).", "sudah aktif (dilewati)."),
    "msg_already_inactive": ("already inactive (skipped).", "sudah tidak aktif (dilewati)."),
    "msg_no_activation": ("No changes made. All mappings were already active.", "Tidak ada perubahan. Semua pemetaan sudah aktif."),
    "msg_no_deactivation": ("No changes made. No active mappings found to deactivate.", "Tidak ada perubahan. Tidak ditemukan pemetaan aktif untuk dinonaktifkan."),
    "msg_need_terminated": ("Please set a termination date for deactivation.", "Isi tanggal berakhir sebelum menonaktifkan."),
    "msg_row_already_active": ("All areas for this regency are already active.", "Semua area untuk kabupaten/kota ini sudah aktif."),
    "msg_areas_activated": ("areas activated for this regency.", "area diaktifkan untuk kabupaten/kota ini."),
    "msg_row_activated_prefix": ("Activated", "Berhasil mengaktifkan"),
    "msg_save_error": ("Error saving area mapping:", "Gagal menyimpan pemetaan area:"),
    "ph_select": ("Select", "Pilih"),
    "ph_select_all": ("Select all", "Pilih semua"),
    "lbl_all_islands": ("All Islands", "Semua Pulau"),
    "lbl_all_businesses": ("All Businesses", "Semua Bisnis"),
    "lbl_all_organizations": ("All Organizations", "Semua Organisasi"),
    "lbl_all_regions": ("All Regions", "Semua Region"),
    "lbl_all_provinces": ("All Provinces", "Semua Provinsi"),
}


class Command(BaseCommand):
    help = "Seed translations for Area Matrix"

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
