# ╔════════════════════════════════════════════════════════════╗
# ║  Name: seed_incoterm_translations.py                       ║
# ║  Type: Management Command                                  ║
# ║  Purpose: Seed multi-language translations (ID & EN) for   ║
# ║           Incoterm Directory according to PO Standard      ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/supplychain/management/commands/               ║
# ║        seed_incoterm_translations.py                       ║
# ║  Created: 2026-10-20 by HiveForest                         ║
# ║  Updates: 2026-10-20 - Match code='incoterm' precisely     ║
# ╚════════════════════════════════════════════════════════════╝

from django.core.management.base import BaseCommand
from django.db import transaction
from apps.base.models.translation_models import TranslationModule, TranslationKey, Translation
from apps.base.utils.translation_utils import clear_translation_cache


class Command(BaseCommand):
    help = "Seed translations for Incoterm Directory (ID & EN)"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding Incoterm translations..."))

        with transaction.atomic():
            # Delete any accidental duplicate module with empty code
            TranslationModule.objects.filter(name="incoterm", code="").delete()

            module, _ = TranslationModule.objects.update_or_create(
                code="incoterm",
                defaults={
                    "name": "Incoterm Module",
                    "description": "Incoterm Module Translations",
                    "status": 1,
                    "deleted": False,
                }
            )

            translations_dict = {
                "page_title": {"en": "Incoterms Master", "id": "Master Incoterm"},
                "registered_records": {"en": "records", "id": "data"},
                "page_subtitle": {
                    "en": "International Commercial Terms for export and shipping documentation",
                    "id": "International Commercial Terms untuk dokumentasi ekspor dan pengiriman"
                },
                "btn_add": {"en": "New Incoterm", "id": "Incoterm Baru"},
                "kpi_total": {"en": "Total Incoterms", "id": "Total Incoterm"},
                "unit_terms": {"en": "Terms", "id": "Ketentuan"},
                "kpi_active": {"en": "Active Terms", "id": "Ketentuan Aktif"},
                "unit_active": {"en": "Active", "id": "Aktif"},
                "col_id": {"en": "#", "id": "#"},
                "col_code": {"en": "Code", "id": "Kode"},
                "col_name": {"en": "Incoterm Name", "id": "Nama Incoterm"},
                "col_description": {"en": "Description / Rules", "id": "Deskripsi / Aturan"},
                "col_status": {"en": "Status", "id": "Status"},
                "col_actions": {"en": "Actions", "id": "Aksi"},
                "status_active": {"en": "Active", "id": "Aktif"},
                "status_inactive": {"en": "Inactive", "id": "Tidak Aktif"},
                "action_edit": {"en": "Edit", "id": "Ubah"},
                "action_delete": {"en": "Delete", "id": "Hapus"},
                "dt_search": {"en": "_INPUT_", "id": "_INPUT_"},
                "dt_search_placeholder": {
                    "en": "Search code, name, description...",
                    "id": "Cari kode, nama, deskripsi..."
                },
                "dt_length_menu": {"en": "Show _MENU_ entries", "id": "Tampilkan _MENU_ data"},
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
                "dt_zero_records": {"en": "No matching records found", "id": "Tidak ada data yang cocok"},
                "dt_empty_table": {"en": "No incoterms available", "id": "Tidak ada data incoterm"},
                "dt_first": {"en": "First", "id": "Awal"},
                "dt_last": {"en": "Last", "id": "Akhir"},
                "dt_next": {"en": "Next", "id": "Berikutnya"},
                "dt_previous": {"en": "Previous", "id": "Sebelumnya"},
                "delete_confirm_title": {"en": "Delete Incoterm?", "id": "Hapus Incoterm?"},
                "delete_confirm_msg": {
                    "en": "Are you sure you want to delete Incoterm",
                    "id": "Apakah Anda yakin ingin menghapus Incoterm"
                },
                "btn_confirm_delete": {"en": "Yes, Delete!", "id": "Ya, Hapus!"},
                "btn_cancel": {"en": "Cancel", "id": "Batal"},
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

            clear_translation_cache("incoterm")
            self.stdout.write(self.style.SUCCESS(f"Successfully seeded {count} translations for code 'incoterm'."))
