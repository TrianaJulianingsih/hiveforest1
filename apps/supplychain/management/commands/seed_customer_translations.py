# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Seed Customer Translations                          ║
# ║  Type: Command                                             ║
# ║  Purpose: Comprehensive translations seeder for Supply     ║
# ║           Chain Customer, Addresses, and Contacts (ID/EN)  ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/supplychain/management/commands/               ║
# ║        seed_customer_translations.py                       ║
# ║  Created: 2026-10-20 by Antigravity                        ║
# ║  Updates: 2026-10-20 - Full ID & EN translations coverage  ║
# ╚════════════════════════════════════════════════════════════╝
from django.core.management.base import BaseCommand
from apps.base.models.translation_models import TranslationModule, TranslationKey, Translation
from apps.base.utils.translation_utils import clear_translation_cache

TRANSLATION_MODULE_CODE = "customer"
TRANSLATION_MODULE_NAME = "Customer Module"
TRANSLATION_MODULE_DESC = "Translations for Supply Chain Customer Directory, Addresses, and Contacts"

TRANSLATION_KEYS = {
    # ── Page Titles & Subtitles ────────────────────────────────
    "page_title": ("Customer", "Pelanggan"),
    "page_subtitle": ("Master data and global address directory for export customers", "Master data dan direktori alamat global untuk pelanggan ekspor"),
    "page_address_title": ("Customer Addresses", "Alamat Pelanggan"),
    "page_address_subtitle": ("Master destination, shipment, consignee and notify party addresses", "Master alamat tujuan, pengiriman, penerima, dan notify party pelanggan"),
    "address_page_title": ("Customer Addresses", "Alamat Pelanggan"),
    "address_page_subtitle": ("Master destination, shipment, consignee and notify party addresses", "Master alamat tujuan, pengiriman, penerima, dan notify party pelanggan"),
    "page_contact_title": ("Customer Contacts", "Kontak Pelanggan"),
    "page_contact_subtitle": ("Master personnel directory, representatives and management for customers", "Direktori personel, perwakilan, dan manajemen pelanggan"),
    "contact_page_title": ("Customer Contacts", "Kontak Pelanggan"),
    "contact_page_subtitle": ("Master personnel directory, representatives and management for customers", "Direktori personel, perwakilan, dan manajemen pelanggan"),
    "registered_records": ("records", "data"),

    # ── Navigation & Buttons ───────────────────────────────────
    "nav_customers": ("Customer List", "Daftar Pelanggan"),
    "nav_addresses": ("Customer Addresses", "Alamat Pelanggan"),
    "nav_contacts": ("Customer Contacts", "Kontak Pelanggan"),
    "btn_add": ("New Customer", "Tambah Pelanggan Baru"),
    "btn_add_address": ("New Address", "Tambah Alamat Baru"),
    "btn_add_contact": ("New Contact", "Tambah Kontak Baru"),
    "btn_edit": ("Edit Customer", "Ubah Pelanggan"),
    "btn_delete": ("Delete", "Hapus"),
    "btn_cancel": ("Cancel", "Batal"),
    "btn_save": ("Save", "Simpan"),
    "btn_back": ("Back to List", "Kembali ke Daftar"),

    # ── KPI Cards & Units ──────────────────────────────────────
    "kpi_total_customers": ("Total Customers", "Total Pelanggan"),
    "kpi_active_customers": ("Active Customers", "Pelanggan Aktif"),
    "kpi_countries": ("Destination Countries", "Negara Tujuan"),
    "kpi_total_addresses": ("Total Addresses", "Total Alamat"),
    "kpi_total_contacts": ("Total Contacts", "Total Kontak"),
    "kpi_linked_customers": ("Linked Customers", "Pelanggan Terhubung"),
    "kpi_customers_represented": ("Customers Represented", "Pelanggan Terwakili"),
    "kpi_customers_with_address": ("Customers with Address", "Pelanggan dengan Alamat"),
    "unit_customers": ("Customers", "Pelanggan"),
    "unit_addresses": ("Addresses", "Alamat"),
    "unit_contacts": ("Contacts", "Kontak"),
    "unit_active": ("Active", "Aktif"),
    "unit_countries": ("Countries", "Negara"),

    # ── Table Columns ──────────────────────────────────────────
    "col_id": ("#", "#"),
    "col_code": ("Customer Code", "Kode Pelanggan"),
    "col_name": ("Company Name", "Nama Perusahaan"),
    "col_initial": ("Initial", "Inisial"),
    "col_shortname": ("Shortname", "Nama Pendek"),
    "col_country": ("Country", "Negara"),
    "col_company": ("Entity (base_company)", "Entitas (base_company)"),
    "col_status": ("Status", "Status"),
    "col_actions": ("Actions", "Aksi"),
    "col_customer": ("Customer", "Pelanggan"),
    "col_address_type": ("Address Type", "Tipe Alamat"),
    "col_addressee": ("Addressee / Recipient", "Nama Penerima"),
    "col_address_detail": ("Address Details", "Rincian Alamat"),
    "col_default": ("Default", "Utama"),
    "col_contact_person": ("Contact Person", "Nama Kontak"),
    "col_contact_name": ("Contact Name", "Nama Kontak"),
    "col_contact_title": ("Job Title / Position", "Jabatan / Posisi"),
    "col_phone": ("Phone", "Telepon"),
    "col_email": ("Email", "Email"),
    "col_primary": ("Primary", "Utama"),

    # ── Action Tooltips ────────────────────────────────────────
    "action_detail": ("View Details", "Lihat Detail"),
    "action_edit": ("Edit", "Ubah"),
    "action_delete": ("Delete", "Hapus"),

    # ── DataTables Localization ────────────────────────────────
    "dt_search": ("Search:", "Cari:"),
    "dt_search_placeholder": ("Search company name, initial, shortname, country...", "Cari nama perusahaan, inisial, negara..."),
    "dt_search_addr_placeholder": ("Search customer, addressee, type, address...", "Cari pelanggan, penerima, tipe, alamat..."),
    "dt_search_contact_placeholder": ("Search customer, name, title, email...", "Cari pelanggan, nama, jabatan, email..."),
    "dt_length_menu": ("Show _MENU_ entries", "Tampilkan _MENU_ data"),
    "dt_info": ("Showing _START_ to _END_ of _TOTAL_ entries", "Menampilkan _START_ sampai _END_ dari _TOTAL_ data"),
    "dt_info_empty": ("Showing 0 to 0 of 0 entries", "Menampilkan 0 sampai 0 dari 0 data"),
    "dt_info_filtered": ("(filtered from _MAX_ total entries)", "(disaring dari _MAX_ total data)"),
    "dt_zero_records": ("No matching records found", "Tidak ada data yang cocok"),
    "dt_empty_table": ("No data available in table", "Tidak ada data tersedia di tabel"),
    "dt_first": ("First", "Pertama"),
    "dt_last": ("Last", "Terakhir"),
    "dt_next": ("Next", "Berikutnya"),
    "dt_previous": ("Previous", "Sebelumnya"),
}


class Command(BaseCommand):
    help = "Seed ID and EN translations for Supply Chain Customer, Addresses, and Contacts."

    def handle(self, *args, **options):
        module, _ = TranslationModule.objects.update_or_create(
            code=TRANSLATION_MODULE_CODE,
            defaults={
                "name": TRANSLATION_MODULE_NAME,
                "description": TRANSLATION_MODULE_DESC,
                "status": 1,
            },
        )
        self.stdout.write(self.style.SUCCESS(f"Module '{module.code}' ready."))

        created_count = 0
        updated_count = 0

        for key_name, (en_val, id_val) in TRANSLATION_KEYS.items():
            tkey, created = TranslationKey.objects.update_or_create(
                module=module,
                key=key_name,
                defaults={
                    "default_value": en_val,
                    "status": 1,
                },
            )
            if created:
                created_count += 1
            else:
                updated_count += 1

            # Language EN
            Translation.objects.update_or_create(
                translation_key=tkey,
                language="en",
                defaults={"value": en_val},
            )
            # Language ID
            Translation.objects.update_or_create(
                translation_key=tkey,
                language="id",
                defaults={"value": id_val},
            )

        clear_translation_cache(TRANSLATION_MODULE_CODE)
        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully seeded Customer translations: {created_count} created, {updated_count} updated. Cache cleared."
            )
        )
