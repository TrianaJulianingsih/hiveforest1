# ╔════════════════════════════════════════════════════════════╗
# ║  Name: seed_employeetitle_translations.py                  ║
# ║  Type: Management Command                                  ║
# ║  Purpose: Seed multi-language translations (ID & EN) for   ║
# ║           Employee Level / Title directory                 ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/management/commands/              ║
# ║        seed_employeetitle_translations.py                  ║
# ║  Created: 2026-10-20 by HiveForest                         ║
# ║  Updates: 2026-10-20 - Initial implementation              ║
# ╚════════════════════════════════════════════════════════════╝

from django.core.management.base import BaseCommand
from django.db import transaction
from apps.base.models.translation_models import TranslationModule, TranslationKey, Translation
from apps.base.utils.translation_utils import clear_translation_cache


class Command(BaseCommand):
    help = "Seed translations for Employee Level / Title Directory (ID & EN)"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding Employee Level translations..."))

        with transaction.atomic():
            # Delete any accidental duplicate module with empty code
            TranslationModule.objects.filter(name="employeetitle", code="").delete()

            module, _ = TranslationModule.objects.update_or_create(
                code="employeetitle",
                defaults={
                    "name": "employeetitle",
                    "description": "Employee Level / Title Module Translations",
                    "status": 1,
                    "deleted": False,
                }
            )

            translations_dict = {
                "page_title": {
                    "en": "Employee Level Master",
                    "id": "Master Level Karyawan"
                },
                "registered_records": {
                    "en": "records",
                    "id": "data"
                },
                "page_subtitle": {
                    "en": "Manage corporate employee titles, hierarchy grades, and organization levels",
                    "id": "Kelola level jabatan karyawan, tingkatan hierarki, dan struktur organisasi"
                },
                "btn_add": {
                    "en": "New Employee Level",
                    "id": "Level Karyawan Baru"
                },
                "kpi_total": {
                    "en": "Total Levels",
                    "id": "Total Level"
                },
                "unit_terms": {
                    "en": "Levels",
                    "id": "Level"
                },
                "kpi_active": {
                    "en": "Active Levels",
                    "id": "Level Aktif"
                },
                "unit_active": {
                    "en": "Active",
                    "id": "Aktif"
                },
                "col_id": {
                    "en": "#",
                    "id": "#"
                },
                "col_code": {
                    "en": "Code",
                    "id": "Kode"
                },
                "col_name": {
                    "en": "Level / Title Name",
                    "id": "Nama Level / Jabatan"
                },
                "col_initial": {
                    "en": "Initial",
                    "id": "Inisial"
                },
                "col_shortname": {
                    "en": "Shortname",
                    "id": "Nama Pendek"
                },
                "col_description": {
                    "en": "Description",
                    "id": "Deskripsi"
                },
                "col_status": {
                    "en": "Status",
                    "id": "Status"
                },
                "col_actions": {
                    "en": "Actions",
                    "id": "Aksi"
                },
                "status_active": {
                    "en": "Active",
                    "id": "Aktif"
                },
                "status_inactive": {
                    "en": "Inactive",
                    "id": "Tidak Aktif"
                },
                "action_edit": {
                    "en": "Edit",
                    "id": "Ubah"
                },
                "action_delete": {
                    "en": "Delete",
                    "id": "Hapus"
                },
                "dt_search": {
                    "en": "_INPUT_",
                    "id": "_INPUT_"
                },
                "dt_search_placeholder": {
                    "en": "Search code, name, description...",
                    "id": "Cari kode, nama, deskripsi..."
                },
                "dt_length_menu": {
                    "en": "Show _MENU_ entries",
                    "id": "Tampilkan _MENU_ data"
                },
                "dt_all": {
                    "en": "All",
                    "id": "Semua"
                },
                "dt_info": {
                    "en": "Showing _START_ to _END_ of _TOTAL_ entries",
                    "id": "Menampilkan _START_ sampai _END_ dari _TOTAL_ data"
                },
                "dt_info_empty": {
                    "en": "Showing 0 to 0 of 0 entries",
                    "id": "Menampilkan 0 sampai 0 dari 0 data"
                },
                "dt_info_filtered": {
                    "en": "(filtered from _MAX_ total entries)",
                    "id": "(disaring dari _MAX_ total data)"
                },
                "dt_zero_records": {
                    "en": "No matching records found",
                    "id": "Tidak ada data yang cocok"
                },
                "dt_empty_table": {
                    "en": "No employee levels available",
                    "id": "Tidak ada data level karyawan"
                },
                "dt_first": {
                    "en": "First",
                    "id": "Awal"
                },
                "dt_last": {
                    "en": "Last",
                    "id": "Akhir"
                },
                "dt_next": {
                    "en": "Next",
                    "id": "Berikutnya"
                },
                "dt_previous": {
                    "en": "Previous",
                    "id": "Sebelumnya"
                },
                "delete_confirm_title": {
                    "en": "Delete Employee Level?",
                    "id": "Hapus Level Karyawan?"
                },
                "delete_confirm_msg": {
                    "en": "Are you sure you want to delete Employee Level",
                    "id": "Apakah Anda yakin ingin menghapus Level Karyawan"
                },
                "btn_confirm_delete": {
                    "en": "Yes, Delete!",
                    "id": "Ya, Hapus!"
                },
                "btn_cancel": {
                    "en": "Cancel",
                    "id": "Batal"
                },
                "deleted_title": {
                    "en": "Deleted!",
                    "id": "Terhapus!"
                },
                "error_title": {
                    "en": "Failed",
                    "id": "Gagal"
                },
                "error_generic": {
                    "en": "Failed to delete Employee Level.",
                    "id": "Gagal menghapus Level Karyawan."
                },
                "error_network": {
                    "en": "A network error occurred while processing the request.",
                    "id": "Terjadi kesalahan jaringan saat memproses permintaan."
                },
                "form_edit_title": {
                    "en": "Edit Employee Level",
                    "id": "Ubah Level Karyawan"
                },
                "form_create_title": {
                    "en": "Create New Employee Level",
                    "id": "Buat Level Karyawan Baru"
                },
                "form_subtitle": {
                    "en": "Configure corporate title identifier, description, and status",
                    "id": "Konfigurasi identitas level jabatan, deskripsi, dan status"
                },
                "btn_back_list": {
                    "en": "Back to List",
                    "id": "Kembali ke Daftar"
                },
                "section_general": {
                    "en": "Employee Level Information",
                    "id": "Informasi Level Karyawan"
                },
                "code_hint": {
                    "en": "Unique short identifier (e.g. MGR, DIR, SPV).",
                    "id": "Kode unik identitas singkat (mis. MGR, DIR, SPV)."
                },
                "name_hint": {
                    "en": "Official title name in corporate grading structure.",
                    "id": "Nama resmi jabatan dalam struktur tingkatan perusahaan."
                },
                "initial_hint": {
                    "en": "Abbreviated letter initial (e.g. M, D).",
                    "id": "Inisial huruf singkatan (mis. M, D)."
                },
                "shortname_hint": {
                    "en": "Display abbreviation (e.g. Mgr, Dir).",
                    "id": "Singkatan tampilan (mis. Mgr, Dir)."
                },
                "btn_save": {
                    "en": "Save Changes",
                    "id": "Simpan Perubahan"
                },
            }

            count = 0
            for key_code, lang_map in translations_dict.items():
                tkey, _ = TranslationKey.objects.update_or_create(
                    module=module,
                    key=key_code,
                    defaults={
                        "default_value": lang_map.get("en", ""),
                        "status": 1,
                        "deleted": False,
                    }
                )

                Translation.objects.update_or_create(
                    translation_key=tkey,
                    language="en",
                    defaults={"value": lang_map["en"], "status": 1, "deleted": False}
                )
                Translation.objects.update_or_create(
                    translation_key=tkey,
                    language="id",
                    defaults={"value": lang_map["id"], "status": 1, "deleted": False}
                )
                count += 1

            clear_translation_cache("employeetitle")
            self.stdout.write(self.style.SUCCESS(f"Successfully seeded {count} translations for module 'employeetitle'."))
