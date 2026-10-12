"""Seed English and Indonesian labels for Coverage Overview.

Usage: python manage.py seed_coverage_overview_translations [--force]
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.base.models.translation_models import Translation, TranslationKey, TranslationModule
from apps.base.utils.translation_utils import clear_translation_cache


MODULE_CODE = "coverage_overview"
MODULE_NAME = "Coverage Overview"
TRANSLATION_KEYS = {
    "page_title": ("Coverage Overview", "Ringkasan Cakupan"),
    "page_title_personal": ("My Coverage", "Cakupan Saya"),
    "lbl_vacant": ("Vacant position", "Posisi kosong"),
    "lbl_vacant_short": ("Vacant", "Kosong"),
    "msg_multiple_holders": ("Multiple active holders were found for this position.", "Ditemukan lebih dari satu pemegang aktif untuk posisi ini."),
    "lbl_multiple_holders": ("Multiple active holders", "Lebih dari satu pemegang aktif"),
    "btn_all_medreps": ("All MedReps", "Semua MedRep"),
    "tab_customers": ("Customers", "Customer"),
    "tab_product_groups": ("Product Groups", "Grup Produk"),
    "col_customer": ("Customer", "Customer"),
    "col_type": ("Type", "Tipe"),
    "col_location": ("Location", "Lokasi"),
    "col_period": ("Assignment Period", "Periode Penugasan"),
    "col_status": ("Status", "Status"),
    "col_product_group": ("Product Group", "Grup Produk"),
    "col_business": ("Business", "Business"),
    "col_medrep_position": ("MedRep Position", "Posisi MedRep"),
    "col_current_medrep": ("Current MedRep", "MedRep Saat Ini"),
    "col_action": ("Action", "Aksi"),
    "lbl_no_code": ("No code", "Tanpa kode"),
    "lbl_ongoing": ("Ongoing", "Berjalan"),
    "status_active": ("Active", "Aktif"),
    "status_upcoming": ("Upcoming", "Akan Datang"),
    "status_ended": ("Ended", "Berakhir"),
    "msg_no_customers": ("No customer coverage matches the selected filters.", "Tidak ada cakupan customer yang sesuai dengan filter."),
    "msg_no_product_groups": ("No product group coverage matches the selected filters.", "Tidak ada cakupan grup produk yang sesuai dengan filter."),
    "msg_no_assignment": ("Your account does not have an active position assignment.", "Akun Anda tidak memiliki penugasan posisi aktif."),
    "intro_title": ("Find a MedRep coverage", "Cari Cakupan MedRep"),
    "intro_hint": ("Choose a MedRep position. The name shown is the employee currently active in that position.", "Pilih posisi MedRep. Nama yang ditampilkan adalah karyawan yang saat ini aktif di posisi tersebut."),
    "ph_search_medrep": ("Search MedRep Position", "Cari Posisi MedRep"),
    "btn_open_selected": ("Open Selected", "Buka yang Dipilih"),
    "btn_view_coverage": ("View Coverage", "Lihat Cakupan"),
    "msg_no_positions": ("No MedRep positions match your search and access scope.", "Tidak ada posisi MedRep yang sesuai dengan pencarian dan cakupan akses Anda."),
    "lbl_showing": ("Showing", "Menampilkan"),
    "lbl_of": ("of", "dari"),
    "lbl_page": ("Page", "Halaman"),
    "btn_previous": ("Previous", "Sebelumnya"),
    "btn_next": ("Next", "Berikutnya"),
    "meta_customers": ("customers", "customer"),
    "meta_product_groups": ("product groups", "grup produk"),
    "meta_positions": ("MedRep positions", "posisi MedRep"),
    "tab_holder_history": ("Position History", "Riwayat Posisi"),
    "tab_sellingout_history": ("Sellingout History", "Riwayat Sellingout"),
    "col_holder": ("MedRep", "MedRep"),
    "col_month": ("Month", "Bulan"),
    "col_medrep_then": ("MedRep at the time", "MedRep saat itu"),
    "col_transactions": ("Transactions", "Transaksi"),
    "col_value": ("Value (HJP)", "Nilai (HJP)"),
    "msg_no_holder_history": ("No assignment history for this position.", "Belum ada riwayat penugasan untuk posisi ini."),
    "msg_no_sellingout": ("No Sellingout for the customers of this position.", "Tidak ada Sellingout untuk customer posisi ini."),
    "msg_sellingout_basis": ("Counts a transaction only when its customer was assigned to this position on the invoice date.", "Transaksi dihitung hanya jika customer-nya dipegang posisi ini pada tanggal invoice."),
}


class Command(BaseCommand):
    help = "Seed translations for Coverage Overview"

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
