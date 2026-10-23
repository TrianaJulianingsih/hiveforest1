# ╔════════════════════════════════════════════════════════════╗
# ║  Name: seed_outlet_translations                            ║
# ║  Type: Command                                             ║
# ║  Purpose: Seed multi-language translations for Outlet      ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/sales/management/commands/seed_outlet_translations.py ║
# ║  Created: 2026-10-19 by Antigravity                        ║
# ║  Updates: 2026-10-19 - Initial creation of outlet dict     ║
# ╚════════════════════════════════════════════════════════════╝

"""Seed English and Indonesian translations for the Sales Outlet Module.

Usage:
    python manage.py seed_outlet_translations
    python manage.py seed_outlet_translations --force
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.base.models.translation_models import Translation, TranslationKey, TranslationModule
from apps.base.utils.translation_utils import clear_translation_cache

MODULE_CODE = "outlet"
MODULE_NAME = "Sales Outlet Module"

TRANSLATION_KEYS = {
    "page_title": ("Outlet List", "Daftar Outlet"),
    "sync_latest_data": ("Sync latest data:", "Sinkronisasi data terakhir:"),
    "never_synced": ("Never synced", "Belum pernah disinkronkan"),
    "btn_filter": ("Filter", "Filter"),
    "btn_reset": ("Reset", "Reset"),
    "col_id": ("ID", "ID"),
    "col_code": ("Code", "Kode"),
    "col_name": ("Name", "Nama"),
    "col_distributor": ("Distributor", "Distributor"),
    "col_branch": ("Branch", "Cabang"),
    "col_type": ("Type", "Tipe"),
    "col_customer": ("Customer", "Customer"),
    "col_group": ("Group", "Grup"),
    "col_code1": ("Code 1", "Kode 1"),
    "col_code2": ("Code 2", "Kode 2"),
    "col_address": ("Address", "Alamat"),
    "col_actions": ("Actions", "Aksi"),
    "btn_edit": ("Edit", "Ubah"),
    "btn_delete": ("Delete", "Hapus"),
    "btn_save": ("Save Changes", "Simpan Perubahan"),
    "btn_back": ("Back to Outlets", "Kembali ke Daftar Outlet"),
    "edit_title": ("Edit Outlet", "Ubah Outlet"),
    "edit_subtitle": ("Update distributor outlet details and mappings.", "Perbarui informasi dan pemetaan outlet distributor."),
    "lbl_code": ("Outlet Code", "Kode Outlet"),
    "lbl_name": ("Outlet Name", "Nama Outlet"),
    "lbl_code1": ("Alternative Code 1", "Kode Alternatif 1"),
    "lbl_code2": ("Alternative Code 2", "Kode Alternatif 2"),
    "lbl_type": ("Customer Type", "Tipe Customer"),
    "lbl_distributor": ("Distributor", "Distributor"),
    "lbl_branch": ("Branch", "Cabang"),
    "lbl_customer": ("Customer", "Customer"),
    "lbl_group": ("Outlet Group", "Grup Outlet"),
    "lbl_address": ("Address", "Alamat"),
    "lbl_status": ("Status", "Status"),
    "lbl_remark": ("Remark", "Catatan"),
    "lbl_description": ("Description", "Deskripsi"),
    "confirm_delete_title": ("Delete Outlet?", "Hapus Outlet?"),
    "confirm_delete_text": ("Are you sure you want to delete outlet", "Apakah Anda yakin ingin menghapus outlet"),
    "confirm_btn_delete": ("Yes, Delete", "Ya, Hapus"),
    "btn_cancel": ("Cancel", "Batal"),
    "delete_success": ("Outlet successfully deleted.", "Outlet berhasil dihapus."),
    "save_success": ("Outlet updated successfully.", "Outlet berhasil diperbarui."),
    "save_error": ("Please correct the errors below.", "Silakan periksa kembali kesalahan input di bawah."),
    "ph_name_filter": ("e.g. apotek | apotik | apt", "contoh: apotek | apotik | apt"),
    "ph_distributor_filter": ("e.g. MUP | APL | APP", "contoh: MUP | APL | APP"),
    "ph_branch_filter": ("e.g. Medan | Jambi", "contoh: Medan | Jambi"),
    "ph_type_filter": ("e.g. RS | DK", "contoh: RS | DK"),
    "ph_split_filter": ("Use | for split-filter", "Gunakan | untuk filter ganda"),
    "no_data": ("No outlets found.", "Tidak ada data outlet."),
}


class Command(BaseCommand):
    help = "Seed translations for the Outlet module"

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Overwrite existing translations",
        )

    def handle(self, *args, **options):
        force = options["force"]
        self.stdout.write(self.style.MIGRATE_HEADING("=== Seeding Outlet Translations ==="))

        with transaction.atomic():
            module, _ = TranslationModule.objects.get_or_create(
                code=MODULE_CODE,
                defaults={
                    "name": MODULE_NAME,
                    "description": "Translations for Sales Outlets and Maintenance",
                },
            )

            created_count = 0
            updated_count = 0

            for key_code, (en_val, id_val) in TRANSLATION_KEYS.items():
                t_key, _ = TranslationKey.objects.get_or_create(
                    module=module,
                    key=key_code,
                    defaults={"default_value": en_val, "name": key_code},
                )

                en_trans, en_created = Translation.objects.get_or_create(
                    translation_key=t_key,
                    language="en",
                    defaults={"value": en_val, "name": f"{key_code} (EN)"},
                )
                if not en_created and force and en_trans.value != en_val:
                    en_trans.value = en_val
                    en_trans.save()
                    updated_count += 1
                elif en_created:
                    created_count += 1

                id_trans, id_created = Translation.objects.get_or_create(
                    translation_key=t_key,
                    language="id",
                    defaults={"value": id_val, "name": f"{key_code} (ID)"},
                )
                if not id_created and force and id_trans.value != id_val:
                    id_trans.value = id_val
                    id_trans.save()
                    updated_count += 1
                elif id_created:
                    created_count += 1

            clear_translation_cache(MODULE_CODE)

        self.stdout.write(
            self.style.SUCCESS(
                f"[OK] Done. {created_count} translations created, {updated_count} updated."
            )
        )
