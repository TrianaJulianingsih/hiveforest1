"""Seed English and Indonesian labels for Product Assignment.

Usage: python manage.py seed_product_assignment_translations [--force]
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.base.models.translation_models import Translation, TranslationKey, TranslationModule
from apps.base.utils.translation_utils import clear_translation_cache


MODULE_CODE = "product_assignment"
MODULE_NAME = "Product Assignment"
TRANSLATION_KEYS = {
    "page_title": ("Product Assignment", "Penugasan Produk"),
    "msg_hidden_medreps": ("MedRep positions are hidden because their Business mapping is missing or ambiguous.", "posisi MedRep disembunyikan karena pemetaan Bisnis tidak ada atau ambigu."),
    "filter_title": ("Filter Product Assignment", "Filter Penugasan Produk"),
    "lbl_business": ("Business", "Bisnis"),
    "lbl_product_group": ("Product Group", "Grup Produk"),
    "lbl_visible_medreps": ("Visible MedReps", "MedRep yang Ditampilkan"),
    "ph_business": ("Select Business", "Pilih Bisnis"),
    "ph_group": ("Select Product Group", "Pilih Grup Produk"),
    "ph_medreps": ("Select MedReps", "Pilih MedRep"),
    "ph_search_medrep": ("Search MedRep", "Cari MedRep"),
    "lbl_select_all_medreps": ("Select all MedReps", "Pilih semua MedRep"),
    "lbl_all_medreps": ("All MedReps", "Semua MedRep"),
    "lbl_no_medreps": ("No MedReps", "Tidak ada MedRep"),
    "lbl_medreps_selected": ("MedReps selected", "MedRep dipilih"),
    "btn_show_matrix": ("Show Matrix", "Tampilkan Matriks"),
    "btn_reset": ("Reset", "Atur Ulang"),
    "empty_title": ("Select Business and Product Group", "Pilih Bisnis dan Grup Produk"),
    "empty_hint": ("Choose the filters above before loading the assignment matrix.", "Pilih filter di atas sebelum memuat matriks penugasan."),
    "msg_no_active_medrep": ("No active MedRep position is available for the selected Business.", "Tidak ada posisi MedRep aktif untuk Bisnis yang dipilih."),
    "matrix_title": ("Product Assignment Matrix", "Matriks Penugasan Produk"),
    "tab_all": ("All", "Semua"),
    "lbl_no_group": ("No Group", "Tanpa Grup"),
    "lbl_no_product_group": ("No Product Group", "Tanpa Grup Produk"),
    "col_product": ("Product", "Produk"),
    "tip_assign_visible": ("Assign visible products to", "Tugaskan produk yang ditampilkan kepada"),
    "msg_no_products": ("No products match the selected filters.", "Tidak ada produk yang sesuai dengan filter."),
    "lbl_medrep": ("MedRep", "MedRep"),
    "lbl_effective_termination": ("Effective / termination date", "Tanggal efektif / berakhir"),
    "lbl_effective_date": ("Effective date", "Tanggal efektif"),
    "modal_bulk_title": ("Assign Visible Products", "Tugaskan Produk yang Ditampilkan"),
    "msg_bulk_hint": ("currently visible products.", "produk yang sedang ditampilkan."),
    "msg_bulk_prefix": ("This will assign", "Ini akan menugaskan"),
    "ph_select_all": ("Select all", "Pilih semua"),
    "btn_cancel": ("Cancel", "Batal"),
    "btn_unassign": ("Unassign", "Batalkan Penugasan"),
    "btn_assign": ("Assign", "Tugaskan"),
    "btn_assign_all": ("Assign All", "Tugaskan Semua"),
    "btn_loading": ("Loading...", "Memuat..."),
    "btn_saving": ("Saving...", "Menyimpan..."),
    "btn_assigning": ("Assigning...", "Menugaskan..."),
    "msg_currently_assigned": ("This product is currently assigned.", "Produk ini sedang ditugaskan."),
    "msg_will_assign": ("This product will be assigned to the selected MedRep position.", "Produk ini akan ditugaskan ke posisi MedRep yang dipilih."),
    "msg_assigned": ("Product assigned.", "Produk telah ditugaskan."),
    "msg_unassigned": ("Product unassigned.", "Penugasan produk telah dibatalkan."),
    "msg_no_change": ("No change.", "Tidak ada perubahan."),
    "msg_save_failed": ("The assignment could not be saved.", "Penugasan gagal disimpan."),
    "msg_bulk_assigned": ("assigned,", "ditugaskan,"),
    "msg_bulk_skipped": ("skipped.", "dilewati."),
}


class Command(BaseCommand):
    help = "Seed translations for Product Assignment"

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
