# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Seed Supply Chain Menus, Modules & Master Customer   ║
# ║  Type: Command                                             ║
# ║  Purpose: Setup Export & Domestic Modules, Menus,          ║
# ║           Permissions, Translations, Master Customers,     ║
# ║           Customer Addresses, and Customer Contacts        ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/supplychain/management/commands/               ║
# ║        seed_supplychain_menus.py                           ║
# ║  Created: Oct/19-2026 by Faisal S                          ║
# ║  Updates: Oct/19-2026 - Added CustomerAddress & Contact    ║
# ║           menus, master data, and translations             ║
# ╚════════════════════════════════════════════════════════════╝

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify

from apps.base.context_processors import clear_has_access_cache
from apps.base.models.entity_models import Company
from apps.base.models.currency_models import Currency
from apps.base.models.location_models import Country
from apps.base.models.permission_models import CMSPermission
from apps.base.models.translation_models import (
    Translation,
    TranslationKey,
    TranslationModule,
)
from apps.base.utils.translation_utils import clear_translation_cache
from apps.cms.models.app_managers_models import ApplicationList
from apps.cms.models.menu_system_models import MenuItem
from apps.cms.models.module_managers_models import ModuleList
from apps.supplychain.models.customer_models import (
    Customer,
    CustomerAddress,
    CustomerContact,
    AddressType,
)
from apps.supplychain.models.incoterm_models import Incoterm, Incoterms
from apps.supplychain.models.purchase_order_models import POExportHeader


CUSTOMER_TRANSLATIONS = {
    # Page Headers & Titles
    "page_title": ("Customer", "Pelanggan"),
    "page_subtitle": ("Master data and global address directory for export customers", "Master data dan direktori alamat global pelanggan ekspor"),
    "page_add": ("Add Customer", "Tambah Pelanggan"),
    "page_edit": ("Edit Customer", "Ubah Pelanggan"),
    "page_detail": ("Customer Details", "Detail Pelanggan"),
    "app_name": ("Supply Chain", "Rantai Pasok"),
    "module_name": ("Export", "Ekspor"),
    "registered_records": ("records", "data"),

    # Navigation & Links
    "nav_customers": ("Customer List", "Daftar Pelanggan"),
    "nav_addresses": ("Customer Addresses", "Alamat Pelanggan"),
    "nav_contacts": ("Customer Contacts", "Kontak Pelanggan"),

    # Buttons & Actions
    "btn_add": ("New Customer", "Tambah Pelanggan Baru"),
    "btn_save": ("Save Customer", "Simpan Pelanggan"),
    "btn_cancel": ("Cancel", "Batal"),
    "btn_back": ("Back to List", "Kembali ke Daftar"),
    "btn_edit": ("Edit Customer", "Ubah Pelanggan"),
    "btn_delete": ("Delete", "Hapus"),
    "btn_confirm_delete": ("Yes, Delete!", "Ya, Hapus!"),
    "action_detail": ("View Details", "Lihat Rincian"),
    "action_edit": ("Edit", "Ubah"),
    "action_delete": ("Delete", "Hapus"),

    # KPI Statistics
    "kpi_total_customers": ("Total Customers", "Total Pelanggan"),
    "kpi_active_customers": ("Active Customers", "Pelanggan Aktif"),
    "kpi_countries": ("Destination Countries", "Negara Tujuan"),

    # Table Columns - Customer
    "col_code": ("Customer Code", "Kode Pelanggan"),
    "col_name": ("Company Name", "Nama Perusahaan"),
    "col_initial": ("Initial", "Inisial"),
    "col_shortname": ("Shortname", "Nama Singkat"),
    "col_company": ("Entity (base_company)", "Entitas (base_company)"),
    "col_country": ("Country", "Negara"),
    "col_pic": ("Contact Person (PIC)", "Penanggung Jawab (PIC)"),
    "col_city": ("City / Address", "Kota / Alamat"),
    "col_status": ("Status", "Status"),
    "col_actions": ("Actions", "Aksi"),
    "status_active": ("Active", "Aktif"),
    "status_inactive": ("Inactive", "Non-Aktif"),
    "status_all": ("All", "Semua"),
    "filter_status": ("Status:", "Status:"),

    # Form Sections & Fields - Customer
    "sec_basic_info": ("Primary Customer Information", "Informasi Utama Pelanggan"),
    "sec_finance_info": ("Financial & Trading Terms", "Ketentuan Finansial & Perdagangan"),
    "sec_contact_info": ("Contact & Person In Charge", "Kontak & Penanggung Jawab"),
    "sec_address_info": ("Address & Geolocation", "Alamat & Geolokasi"),
    "field_code": ("Customer Code", "Kode Pelanggan"),
    "field_name": ("Company Name", "Nama Perusahaan"),
    "field_initial": ("Initial", "Inisial"),
    "field_shortname": ("Shortname", "Nama Singkat"),
    "field_company": ("Related Company Entity (base_company)", "Perusahaan Terkait (base_company)"),
    "field_country": ("Country", "Negara"),
    "field_currency": ("Default Currency", "Mata Uang Utama"),
    "field_payment_terms": ("Payment Terms", "Syarat Pembayaran"),
    "field_tax_number": ("Tax ID / NPWP / VAT", "Nomor Pajak / NPWP / VAT"),
    "field_pic_name": ("Contact Person (PIC)", "Nama PIC (Kontak)"),
    "field_pic_phone": ("PIC Phone / Mobile", "Telepon / HP PIC"),
    "field_phone": ("Office Telephone", "Telepon Kantor"),
    "field_email": ("Corporate Email", "Email Perusahaan"),
    "field_address": ("Complete Address (Alamat Lengkap)", "Alamat Lengkap"),
    "field_building": ("Building / Complex", "Gedung / Kompleks"),
    "field_street": ("Street / Road", "Jalan"),
    "field_city": ("City", "Kota"),
    "field_postal_code": ("Postal Code", "Kode Pos"),
    "field_latitude": ("Latitude", "Latitude"),
    "field_longitude": ("Longitude (Longtitude)", "Longitude"),
    "field_status": ("Status", "Status"),
    "help_company": ("Link to internal entity master in base_company", "Tautkan ke master entitas di base_company"),
    "help_lat": ("GPS Latitude coordinate", "Koordinat GPS Latitude"),
    "help_long": ("GPS Longitude coordinate", "Koordinat GPS Longitude"),

    # Detail View Specifics
    "coordinates": ("GPS Coordinates", "Koordinat GPS"),
    "view_on_maps": ("View on Google Maps", "Buka di Google Maps"),
    "recent_pos": ("Export Purchase Orders from this Customer", "Pesanan Pembelian Ekspor dari Pelanggan ini"),
    "no_pos_recorded": ("No export purchase orders recorded for this customer yet.", "Belum ada pesanan pembelian ekspor untuk pelanggan ini."),
    "created_at": ("Created at:", "Dibuat pada:"),
    "updated_at": ("Last updated:", "Terakhir diubah:"),
    "label_by": ("by", "oleh"),

    # Customer Address - Headers & Actions
    "address_page_title": ("Customer Address", "Alamat Pelanggan"),
    "address_page_subtitle": ("Master directory of shipment, consignee, and billing addresses", "Direktori master alamat pengiriman, penerima, dan penagihan pelanggan"),
    "page_add_address": ("Add Customer Address", "Tambah Alamat Pelanggan"),
    "page_edit_address": ("Edit Customer Address", "Ubah Alamat Pelanggan"),
    "btn_add_address": ("New Address", "Tambah Alamat Baru"),
    "btn_save_address": ("Save Address", "Simpan Alamat"),
    "kpi_total_addresses": ("Total Addresses", "Total Alamat"),
    "kpi_customers_with_address": ("Customers with Address", "Pelanggan Memiliki Alamat"),
    "col_customer": ("Customer", "Pelanggan"),
    "col_address_type": ("Address Type", "Jenis Alamat"),
    "col_addressee": ("Addressee / Recipient", "Penerima / Addressee"),
    "col_full_address": ("Full Address", "Alamat Lengkap"),
    "col_postal_code": ("Postal Code", "Kode Pos"),
    "col_phone_1": ("Phone 1", "Telepon 1"),
    "col_phone_2": ("Phone 2", "Telepon 2"),
    "col_fax": ("Fax", "Faks"),
    "col_website": ("Website", "Situs Web"),
    "col_default": ("Default", "Utama"),
    "sec_address_details": ("Address & Shipping Details", "Rincian Alamat & Pengiriman"),
    "sec_contact_numbers": ("Telecommunication & Web", "Telekomunikasi & Web"),
    "field_customer": ("Customer", "Pelanggan"),
    "field_address_type": ("Address Type", "Jenis Alamat"),
    "field_addressee": ("Addressee / Recipient Name", "Nama Penerima / Addressee"),
    "field_full_address": ("Full Address", "Alamat Lengkap"),
    "field_phone_1": ("Phone 1", "Telepon 1"),
    "field_phone_2": ("Phone 2", "Telepon 2"),
    "field_fax": ("Fax", "Faks"),
    "field_website": ("Website", "Situs Web"),
    "field_is_default": ("Set as Default Address", "Jadikan Alamat Utama"),
    "dt_search_addr_placeholder": ("Search customer, addressee, type, address...", "Cari pelanggan, penerima, jenis, alamat..."),

    # Customer Contact - Headers & Actions
    "contact_page_title": ("Customer Contact", "Kontak Pelanggan"),
    "contact_page_subtitle": ("Master personnel directory, representatives and management for customers", "Direktori master perwakilan dan manajemen pelanggan"),
    "page_add_contact": ("Add Customer Contact", "Tambah Kontak Pelanggan"),
    "page_edit_contact": ("Edit Customer Contact", "Ubah Kontak Pelanggan"),
    "btn_add_contact": ("New Contact", "Tambah Kontak Baru"),
    "btn_save_contact": ("Save Contact", "Simpan Kontak"),
    "kpi_total_contacts": ("Total Contacts", "Total Kontak"),
    "kpi_customers_represented": ("Customers Represented", "Pelanggan Terwakili"),
    "col_first_name": ("First Name", "Nama Depan"),
    "col_mid_name": ("Mid Name", "Nama Tengah"),
    "col_last_name": ("Last Name", "Nama Belakang"),
    "col_contact_name": ("Contact Name", "Nama Kontak"),
    "col_title": ("Job Title / Position", "Jabatan / Posisi"),
    "col_mobile": ("Mobile Phone", "Nomor HP"),
    "col_primary": ("Primary", "Utama"),
    "sec_personal_info": ("Personal & Position Details", "Data Diri & Jabatan"),
    "sec_reachability": ("Communication & Reachability", "Komunikasi & Kontak"),
    "field_first_name": ("First Name", "Nama Depan"),
    "field_mid_name": ("Middle Name", "Nama Tengah"),
    "field_last_name": ("Last Name", "Nama Belakang"),
    "field_title": ("Job Title / Position", "Jabatan / Posisi"),
    "field_mobile": ("Mobile Phone", "Nomor HP"),
    "field_is_primary": ("Set as Primary Contact", "Jadikan Kontak Utama"),
    "dt_search_contact_placeholder": ("Search customer, name, title, email...", "Cari pelanggan, nama, jabatan, email..."),

    # DataTables Localization
    "dt_search": ("Search:", "Cari:"),
    "dt_search_placeholder": ("Search company name, initial, shortname, country...", "Cari nama perusahaan, inisial, shortname, negara..."),
    "dt_length_menu": ("Show _MENU_ entries", "Tampilkan _MENU_ data"),
    "dt_info": ("Showing _START_ to _END_ of _TOTAL_ entries", "Menampilkan _START_ sampai _END_ dari _TOTAL_ data"),
    "dt_info_empty": ("Showing 0 to 0 of 0 entries", "Menampilkan 0 sampai 0 dari 0 data"),
    "dt_info_filtered": ("(filtered from _MAX_ total entries)", "(disaring dari _MAX_ total data)"),
    "dt_zero_records": ("No matching records found", "Tidak ada data yang cocok"),
    "dt_empty_table": ("No data available in table", "Tidak ada data di tabel"),
    "dt_all": ("All", "Semua"),
    "dt_first": ("First", "Pertama"),
    "dt_last": ("Last", "Terakhir"),
    "dt_next": ("Next", "Selanjutnya"),
    "dt_previous": ("Previous", "Sebelumnya"),

    # Alerts & Confirmations
    "delete_confirm_title": ("Delete Record?", "Hapus Data?"),
    "delete_confirm_msg": ("Are you sure you want to delete", "Apakah Anda yakin ingin menghapus"),
}


INCOTERM_TRANSLATIONS = {
    # Page Headers & Titles
    "page_title": ("Incoterms", "Incoterm"),
    "page_subtitle": ("International Commercial Terms master for export shipping and logistics contracts", "Master International Commercial Terms untuk kontrak pengiriman dan logistik ekspor"),
    "page_add": ("Add Incoterm", "Tambah Incoterm"),
    "page_edit": ("Edit Incoterm", "Ubah Incoterm"),
    "app_name": ("Supply Chain", "Rantai Pasok"),
    "module_name": ("Export", "Ekspor"),
    "registered_records": ("records", "data"),

    # Buttons & Actions
    "btn_add": ("New Incoterm", "Tambah Incoterm Baru"),
    "btn_save": ("Save Incoterm", "Simpan Incoterm"),
    "btn_cancel": ("Cancel", "Batal"),
    "btn_back": ("Back to List", "Kembali ke Daftar"),
    "btn_edit": ("Edit Incoterm", "Ubah Incoterm"),
    "btn_delete": ("Delete", "Hapus"),
    "btn_confirm_delete": ("Yes, Delete!", "Ya, Hapus!"),
    "action_edit": ("Edit", "Ubah"),
    "action_delete": ("Delete", "Hapus"),

    # KPI Statistics
    "kpi_total": ("Total Incoterms", "Total Incoterm"),
    "kpi_active": ("Active Terms", "Incoterm Aktif"),
    "kpi_pos": ("POs Using Terms", "PO yang Menggunakan"),

    # Table Columns
    "col_code": ("Code", "Kode"),
    "col_name": ("Name", "Nama"),
    "col_description": ("Description / Obligation", "Deskripsi / Kewajiban"),
    "col_status": ("Status", "Status"),
    "col_actions": ("Actions", "Aksi"),
    "status_active": ("Active", "Aktif"),
    "status_inactive": ("Inactive", "Non-Aktif"),
    "status_all": ("All", "Semua"),
    "filter_status": ("Status:", "Status:"),

    # Form Sections & Fields
    "sec_basic": ("Incoterm Information", "Informasi Incoterm"),
    "sec_description": ("Rules, Responsibilities & Scope", "Ketentuan, Tanggung Jawab & Cakupan"),
    "field_code": ("Incoterm Code (e.g. FOB, CIF)", "Kode Incoterm (cth. FOB, CIF)"),
    "field_name": ("Incoterm Name", "Nama Incoterm"),
    "field_description": ("Detailed Description", "Deskripsi Rinci"),
    "field_status": ("Status", "Status"),

    # DataTables Localization
    "dt_search": ("Search:", "Cari:"),
    "dt_search_placeholder": ("Search code, name, description...", "Cari kode, nama, deskripsi..."),
    "dt_length_menu": ("Show _MENU_ entries", "Tampilkan _MENU_ data"),
    "dt_info": ("Showing _START_ to _END_ of _TOTAL_ entries", "Menampilkan _START_ sampai _END_ dari _TOTAL_ data"),
    "dt_info_empty": ("Showing 0 to 0 of 0 entries", "Menampilkan 0 sampai 0 dari 0 data"),
    "dt_info_filtered": ("(filtered from _MAX_ total entries)", "(disaring dari _MAX_ total data)"),
    "dt_zero_records": ("No matching records found", "Tidak ada data yang cocok"),
    "dt_empty_table": ("No data available in table", "Tidak ada data di tabel"),
    "dt_all": ("All", "Semua"),
    "dt_first": ("First", "Pertama"),
    "dt_last": ("Last", "Terakhir"),
    "dt_next": ("Next", "Selanjutnya"),
    "dt_previous": ("Previous", "Sebelumnya"),

    # Alerts & Confirmations
    "delete_confirm_title": ("Delete Incoterm?", "Hapus Incoterm?"),
    "delete_confirm_msg": ("Are you sure you want to delete", "Apakah Anda yakin ingin menghapus"),
}

QAD_SYNC_TRANSLATIONS = {
    "page_title": ("QAD SCM Synchronization Monitor", "Monitor Sinkronisasi QAD SCM"),
    "page_subtitle": ("Real-time ERP synchronization monitoring and change logs between QAD and HiveForest", "Monitoring sinkronisasi real-time ERP dan log perubahan antara QAD dan HiveForest"),
    "sync_monitor_title": ("QAD Sync Monitor (Frontend)", "Monitor Sinkronisasi QAD (Frontend)"),
    "qad_sync_title": ("QAD SCM Sync Monitor", "Monitor Sinkronisasi QAD SCM"),
    "qad_sync_subtitle": ("Real-time ERP synchronization monitoring and change logs between QAD and HiveForest", "Monitoring sinkronisasi real-time ERP dan log perubahan antara QAD dan HiveForest"),
    "badge_frontend_version": ("Frontend Version", "Versi Frontend"),
    "badge_admin_version": ("Admin Version", "Versi Admin"),
    "badge_live_sync": ("Live Connected", "Terhubung Langsung"),
    "btn_refresh": ("Refresh Live Data", "Segarkan Data"),
    "btn_open_admin_version": ("Switch to Admin Version", "Beralih ke Versi Admin"),
    "btn_open_frontend_version": ("Open Frontend Version", "Buka Versi Frontend"),
    "btn_django_admin_tooltip": ("Open Django Admin Manufacturing Items", "Buka Django Admin Item Manufaktur"),
    "kpi_total_datasets": ("Datasets Monitored", "Dataset Dimonitor"),
    "kpi_new_rows": ("Total New Records", "Total Data Baru"),
    "kpi_updated_rows": ("Total Updated Records", "Total Data Diperbarui"),
    "kpi_sync_health": ("ERP Sync Status", "Status Sinkronisasi ERP"),
    "lbl_dataset": ("Dataset Filter", "Filter Dataset"),
    "lbl_sync_date": ("Sync Date", "Tanggal Sinkronisasi"),
    "lbl_source_qad": ("Source File", "File Sumber QAD"),
    "btn_apply_filter": ("Apply", "Terapkan"),
    "btn_reset": ("Reset", "Reset"),
    "dataset_summary_heading": ("Monitored ERP Datasets", "Dataset ERP yang Dimonitor"),
    "dataset_summary_subheading": ("Overview of row count, changes, and last update per dataset entity", "Ikhtisar jumlah baris, perubahan, dan update terakhir per entitas dataset"),
    "col_dataset": ("Dataset Entity", "Entitas Dataset"),
    "col_total_rows": ("Total Rows", "Total Baris"),
    "col_last_sync": ("Last Sync Execution", "Eksekusi Sinkronisasi Terakhir"),
    "col_sync_date": ("Sync Date", "Tanggal Sinkronisasi"),
    "col_new_count": ("New", "Baru"),
    "col_updated_count": ("Updated", "Diperbarui"),
    "col_source_file": ("Source File", "File Sumber"),
    "col_actions": ("Action", "Aksi"),
}


class Command(BaseCommand):
    help = "Seed Supply Chain Modules (Export & Domestic), Menus, Translations, Master Customers, Addresses, and Contacts"

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING("=== SEEDING SUPPLY CHAIN MENUS, MODULES & MASTER DATA ==="))

        with transaction.atomic():
            # ── 1. Application: Supply Chain (SC) ─────────────────────────────────
            app_sc = ApplicationList.objects.filter(code="SC").first()
            if not app_sc:
                app_sc = ApplicationList.objects.create(
                    code="SC",
                    name="Supply Chain Management",
                    shortname="Supply Chain",
                    initial="SC",
                    icon="fas fa-boxes",
                    order=6,
                    status=1,
                    deleted=False,
                )
                self.stdout.write(self.style.SUCCESS(f"[+] Created Application: {app_sc.name}"))
            else:
                self.stdout.write(f"[=] Application found: {app_sc.name} (ID: {app_sc.id})")

            # ── 2. Module 1: Export (SC-EXP) ──────────────────────────────────────
            mod_exp = ModuleList.objects.filter(application=app_sc, code="SC-EXP").first()
            if not mod_exp:
                mod_exp = ModuleList.objects.create(
                    application=app_sc,
                    code="SC-EXP",
                    initial="EXP",
                    name="Export Module",
                    shortname="Export",
                    icon="fas fa-plane-departure",
                    order=1,
                    status=1,
                    deleted=False,
                )
                self.stdout.write(self.style.SUCCESS(f"[+] Created Module: {mod_exp.shortname} ({mod_exp.code})"))
            else:
                mod_exp.name = "Export Module"
                mod_exp.shortname = "Export"
                mod_exp.order = 1
                mod_exp.status = 1
                mod_exp.deleted = False
                mod_exp.icon = "fas fa-plane-departure"
                mod_exp.save()
                self.stdout.write(f"[=] Updated Module: {mod_exp.shortname} ({mod_exp.code})")

            # ── 3. Module 2: Domestic (SC-DOM) ────────────────────────────────────
            mod_dom = ModuleList.objects.filter(application=app_sc, code="SC-DOM").first()
            if not mod_dom:
                mod_dis = ModuleList.objects.filter(application=app_sc, code="SC-DIS").first()
                if mod_dis:
                    mod_dis.code = "SC-DOM"
                    mod_dis.initial = "DOM"
                    mod_dis.name = "Domestic Module"
                    mod_dis.shortname = "Domestic"
                    mod_dis.icon = "fas fa-truck"
                    mod_dis.order = 2
                    mod_dis.status = 1
                    mod_dis.deleted = False
                    mod_dis.save()
                    mod_dom = mod_dis
                    self.stdout.write(self.style.SUCCESS(f"[+] Renamed SC-DIS to Module: {mod_dom.shortname} ({mod_dom.code})"))
                else:
                    mod_dom = ModuleList.objects.create(
                        application=app_sc,
                        code="SC-DOM",
                        initial="DOM",
                        name="Domestic Module",
                        shortname="Domestic",
                        icon="fas fa-truck",
                        order=2,
                        status=1,
                        deleted=False,
                    )
                    self.stdout.write(self.style.SUCCESS(f"[+] Created Module: {mod_dom.shortname} ({mod_dom.code})"))
            else:
                mod_dom.name = "Domestic Module"
                mod_dom.shortname = "Domestic"
                mod_dom.order = 2
                mod_dom.status = 1
                mod_dom.deleted = False
                mod_dom.icon = "fas fa-truck"
                mod_dom.save()
                self.stdout.write(f"[=] Updated Module: {mod_dom.shortname} ({mod_dom.code})")

            # ── 4. Module 3: Manufacturing (SC-MFG) ───────────────────────────────
            mod_mfg = ModuleList.objects.filter(application=app_sc, code="SC-MFG").first()
            if not mod_mfg:
                mod_mfg = ModuleList.objects.create(
                    application=app_sc,
                    code="SC-MFG",
                    initial="MFG",
                    name="Manufacturing Module",
                    shortname="Manufacturing",
                    icon="fas fa-industry",
                    order=3,
                    status=1,
                    deleted=False,
                )
                self.stdout.write(self.style.SUCCESS(f"[+] Created Module: {mod_mfg.shortname} ({mod_mfg.code})"))
            else:
                mod_mfg.name = "Manufacturing Module"
                mod_mfg.shortname = "Manufacturing"
                mod_mfg.order = 3
                mod_mfg.status = 1
                mod_mfg.deleted = False
                mod_mfg.icon = "fas fa-industry"
                mod_mfg.save()
            # Deactivate obsolete SC-DIS and duplicate modules
            ModuleList.objects.filter(application=app_sc, code="SC-DIS").update(status=0, deleted=True)
            for m in [mod_exp, mod_dom, mod_mfg]:
                ModuleList.objects.filter(application=app_sc, code=m.code).exclude(id=m.id).update(status=0, deleted=True)

            # Deactivate deprecated sync menus
            MenuItem.objects.filter(code="SC-MFG-SYNC-FE").update(status=0, deleted=True)

            # Menu 1: SCM sync monitor under Manufacturing (SC-MFG) - Frontend version
            menu_qad_sync = MenuItem.objects.filter(code="SC-MFG-SYNC").first()
            if not menu_qad_sync:
                menu_qad_sync = MenuItem.objects.filter(url="/supplychain/manufacturing/qad-sync/").first()
            if not menu_qad_sync:
                menu_qad_sync = MenuItem.objects.create(
                    application=app_sc,
                    module=mod_mfg,
                    name="SCM sync monitor",
                    shortname="SCM Sync Monitor",
                    initial="SSYNC",
                    code="SC-MFG-SYNC",
                    url="/supplychain/manufacturing/qad-sync/",
                    icon="fas fa-sync-alt",
                    order=2,
                    status=1,
                    deleted=False,
                )
                self.stdout.write(self.style.SUCCESS(f"[+] Created Menu: {menu_qad_sync.name} -> {menu_qad_sync.url}"))
            else:
                menu_qad_sync.application = app_sc
                menu_qad_sync.module = mod_mfg
                menu_qad_sync.name = "SCM sync monitor"
                menu_qad_sync.shortname = "SCM Sync Monitor"
                menu_qad_sync.code = "SC-MFG-SYNC"
                menu_qad_sync.url = "/supplychain/manufacturing/qad-sync/"
                menu_qad_sync.icon = "fas fa-sync-alt"
                menu_qad_sync.order = 2
                menu_qad_sync.status = 1
                menu_qad_sync.deleted = False
                menu_qad_sync.save()
                self.stdout.write(f"[=] Updated Menu: {menu_qad_sync.name} under Manufacturing (order: 2)")

            # Menu 2: QAD Sync (Admin) under Manufacturing (SC-MFG) - Django Admin version
            menu_qad_admin = MenuItem.objects.filter(code="SC-MFG-SYNC-ADM").first()
            if not menu_qad_admin:
                menu_qad_admin = MenuItem.objects.create(
                    application=app_sc,
                    module=mod_mfg,
                    name="QAD Sync (Admin)",
                    shortname="QAD Sync Admin",
                    initial="SSYNC-ADM",
                    code="SC-MFG-SYNC-ADM",
                    url="/admin/supplychain/manufacturingitem/",
                    icon="fas fa-tools",
                    order=3,
                    status=1,
                    deleted=False,
                )
                self.stdout.write(self.style.SUCCESS(f"[+] Created Menu: {menu_qad_admin.name} -> {menu_qad_admin.url}"))
            else:
                menu_qad_admin.application = app_sc
                menu_qad_admin.module = mod_mfg
                menu_qad_admin.name = "QAD Sync (Admin)"
                menu_qad_admin.shortname = "QAD Sync Admin"
                menu_qad_admin.code = "SC-MFG-SYNC-ADM"
                menu_qad_admin.url = "/admin/supplychain/manufacturingitem/"
                menu_qad_admin.icon = "fas fa-tools"
                menu_qad_admin.order = 3
                menu_qad_admin.status = 1
                menu_qad_admin.deleted = False
                menu_qad_admin.save()
                self.stdout.write(f"[=] Updated Menu: {menu_qad_admin.name} under Manufacturing (order: 3)")

            # ── 5. Menu Items Under Export (SC-EXP) ────────────────────────────────
            # Menu 1: Purchase Orders
            menu_po = MenuItem.objects.filter(url="/supplychain/purchase-orders/").first()
            if not menu_po:
                menu_po = MenuItem.objects.create(
                    application=app_sc,
                    module=mod_exp,
                    name="Purchase Orders",
                    shortname="Purchase Orders",
                    initial="PO",
                    code="SC-EXP-PO",
                    url="/supplychain/purchase-orders/",
                    icon="fas fa-shopping-cart",
                    order=1,
                    status=1,
                    deleted=False,
                )
                self.stdout.write(self.style.SUCCESS(f"[+] Created Menu: {menu_po.name} -> {menu_po.url}"))
            else:
                menu_po.application = app_sc
                menu_po.module = mod_exp
                menu_po.name = "Purchase Orders"
                menu_po.shortname = "Purchase Orders"
                menu_po.code = "SC-EXP-PO"
                menu_po.order = 1
                menu_po.status = 1
                menu_po.deleted = False
                menu_po.save()
                self.stdout.write(f"[=] Reassigned Menu: {menu_po.name} to Module {mod_exp.shortname}")

            # Menu 2: Customer (supplychain_customer)
            menu_cust = MenuItem.objects.filter(url="/supplychain/customers/").first()
            if not menu_cust:
                menu_cust = MenuItem.objects.create(
                    application=app_sc,
                    module=mod_exp,
                    name="Customer",
                    shortname="Customer",
                    initial="CUST",
                    code="SC-EXP-CUST",
                    url="/supplychain/customers/",
                    icon="fas fa-building",
                    order=2,
                    status=1,
                    deleted=False,
                )
                self.stdout.write(self.style.SUCCESS(f"[+] Created Menu: {menu_cust.name} -> {menu_cust.url}"))
            else:
                menu_cust.application = app_sc
                menu_cust.module = mod_exp
                menu_cust.name = "Customer"
                menu_cust.shortname = "Customer"
                menu_cust.code = "SC-EXP-CUST"
                menu_cust.order = 2
                menu_cust.status = 1
                menu_cust.deleted = False
                menu_cust.save()
                self.stdout.write(f"[=] Reassigned Menu: {menu_cust.name} to Module {mod_exp.shortname}")

            # Menu 3: Customer Address (supplychain_customer_address)
            menu_caddr = MenuItem.objects.filter(url="/supplychain/customer-addresses/").first()
            if not menu_caddr:
                menu_caddr = MenuItem.objects.create(
                    application=app_sc,
                    module=mod_exp,
                    name="Customer Address",
                    shortname="Customer Address",
                    initial="CADDR",
                    code="SC-EXP-CADDR",
                    url="/supplychain/customer-addresses/",
                    icon="fas fa-map-marked-alt",
                    order=3,
                    status=1,
                    deleted=False,
                )
                self.stdout.write(self.style.SUCCESS(f"[+] Created Menu: {menu_caddr.name} -> {menu_caddr.url}"))
            else:
                menu_caddr.application = app_sc
                menu_caddr.module = mod_exp
                menu_caddr.name = "Customer Address"
                menu_caddr.shortname = "Customer Address"
                menu_caddr.code = "SC-EXP-CADDR"
                menu_caddr.icon = "fas fa-map-marked-alt"
                menu_caddr.order = 3
                menu_caddr.status = 1
                menu_caddr.deleted = False
                menu_caddr.save()
                self.stdout.write(f"[=] Updated Menu: {menu_caddr.name} (order: 3)")

            # Menu 4: Customer Contact (supplychain_customer_contact)
            menu_ccon = MenuItem.objects.filter(url="/supplychain/customer-contacts/").first()
            if not menu_ccon:
                menu_ccon = MenuItem.objects.create(
                    application=app_sc,
                    module=mod_exp,
                    name="Customer Contact",
                    shortname="Customer Contact",
                    initial="CCON",
                    code="SC-EXP-CCON",
                    url="/supplychain/customer-contacts/",
                    icon="fas fa-address-book",
                    order=4,
                    status=1,
                    deleted=False,
                )
                self.stdout.write(self.style.SUCCESS(f"[+] Created Menu: {menu_ccon.name} -> {menu_ccon.url}"))
            else:
                menu_ccon.application = app_sc
                menu_ccon.module = mod_exp
                menu_ccon.name = "Customer Contact"
                menu_ccon.shortname = "Customer Contact"
                menu_ccon.code = "SC-EXP-CCON"
                menu_ccon.icon = "fas fa-address-book"
                menu_ccon.order = 4
                menu_ccon.status = 1
                menu_ccon.deleted = False
                menu_ccon.save()
                self.stdout.write(f"[=] Updated Menu: {menu_ccon.name} (order: 4)")

            # Menu 5: Incoterm (supplychain_incoterm)
            menu_inco = MenuItem.objects.filter(url="/supplychain/incoterms/").first()
            if not menu_inco:
                menu_inco = MenuItem.objects.create(
                    application=app_sc,
                    module=mod_exp,
                    name="Incoterm",
                    shortname="Incoterm",
                    initial="INCO",
                    code="SC-EXP-INCO",
                    url="/supplychain/incoterms/",
                    icon="fas fa-file-contract",
                    order=5,
                    status=1,
                    deleted=False,
                )
                self.stdout.write(self.style.SUCCESS(f"[+] Created Menu: {menu_inco.name} -> {menu_inco.url}"))
            else:
                menu_inco.application = app_sc
                menu_inco.module = mod_exp
                menu_inco.name = "Incoterm"
                menu_inco.shortname = "Incoterm"
                menu_inco.code = "SC-EXP-INCO"
                menu_inco.icon = "fas fa-file-contract"
                menu_inco.order = 5
                menu_inco.status = 1
                menu_inco.deleted = False
                menu_inco.save()
                self.stdout.write(f"[=] Updated Menu: {menu_inco.name} (order: 5)")

            # ── 6. Menu Items Under Domestic (SC-DOM) ─────────────────────────────
            # Menu: Distributor Order List
            menu_orders = MenuItem.objects.filter(url="/supplychain/orders/").first()
            if not menu_orders:
                menu_orders = MenuItem.objects.create(
                    application=app_sc,
                    module=mod_dom,
                    name="Distributor Order List",
                    shortname="Distributor Orders",
                    initial="ORD",
                    code="SC-DOM-ORD",
                    url="/supplychain/orders/",
                    icon="fas fa-list-alt",
                    order=1,
                    status=1,
                    deleted=False,
                )
                self.stdout.write(self.style.SUCCESS(f"[+] Created Menu: {menu_orders.name} -> {menu_orders.url}"))
            else:
                menu_orders.application = app_sc
                menu_orders.module = mod_dom
                menu_orders.name = "Distributor Order List"
                menu_orders.shortname = "Distributor Orders"
                menu_orders.code = "SC-DOM-ORD"
                menu_orders.order = 1
                menu_orders.status = 1
                menu_orders.deleted = False
                menu_orders.save()
                self.stdout.write(f"[=] Updated Menu: {menu_orders.name} (order: 1)")

            # Reassign Branches and Monitors to Domestic Module
            domestic_submenus = [
                ("/supplychain/distribution/branches/", "Branches", "SC-DOM-BR", 2, "fas fa-code-branch"),
                ("/supplychain/bi/dashboard/distpo/", "Distributor Order Monitor", "SC-DOM-DPO", 3, "fas fa-chart-line"),
                ("/supplychain/bi/dashboard/facdo/", "Factory Delivery Monitor", "SC-DOM-FDO", 4, "fas fa-shipping-fast"),
                ("/supplychain/bi/dashboard/mupstock/", "MUP Stock Dashboard", "SC-DOM-MUP", 5, "fas fa-cubes"),
                ("/supplychain/bi/dashboard/facstock/", "Factory Stock Monitor", "SC-DOM-FST", 6, "fas fa-warehouse"),
            ]
            for url, name, code, ord_num, icon in domestic_submenus:
                m_item = MenuItem.objects.filter(url=url).first()
                if m_item:
                    m_item.application = app_sc
                    m_item.module = mod_dom
                    m_item.name = name
                    m_item.order = ord_num
                    m_item.code = code
                    m_item.icon = icon
                    m_item.status = 1
                    m_item.deleted = False
                    m_item.save()
                    self.stdout.write(f"  [=] Reassigned Menu {name} -> Domestic (Order {ord_num})")

            # ── 7. Permissions: Mirror to CMSPermission ────────────────────────────
            for cms_perm in CMSPermission.objects.filter(application=app_sc):
                cms_perm.module.add(mod_exp, mod_dom, mod_mfg)
                cms_perm.menu.add(menu_po, menu_cust, menu_caddr, menu_ccon, menu_inco, menu_orders, menu_qad_sync)
            self.stdout.write(self.style.SUCCESS("[+] Updated CMSPermission for active roles"))

            # ── 8. Seed Customer Master Data ───────────────────────────────────────
            self.stdout.write(self.style.HTTP_INFO("\n[*] Seeding 10 Master Customers & base_company relationships..."))

            CUSTOMER_MASTER_DATA = [
                {
                    "no": 1,
                    "company_name": "Otsuka Phramaceutical (H.K.) Ltd.",
                    "initial": "HKOP",
                    "shortname": "Otsuka Hong Kong",
                    "country_name": "Hong Kong",
                    "country_code": "HK",
                    "company_match_code": "OPHK",
                    "code": "CUST-EXP-001",
                    "currency_code": "USD",
                },
                {
                    "no": 2,
                    "company_name": "Thai Otsuka Pharmaceutical Co. Ltd.",
                    "initial": "TOP",
                    "shortname": "Otsuka Thailand",
                    "country_name": "Thailand",
                    "country_code": "TH",
                    "company_match_code": "TOP",
                    "code": "CUST-EXP-002",
                    "currency_code": "USD",
                },
                {
                    "no": 3,
                    "company_name": "Otsuka (Philippines) Pharmaceutical, Inc.",
                    "initial": "",
                    "shortname": "",
                    "country_name": "Philippines",
                    "country_code": "PH",
                    "company_match_code": "OPPH",
                    "code": "CUST-EXP-003",
                    "currency_code": "USD",
                },
                {
                    "no": 4,
                    "company_name": "AYALUUNPHARM",
                    "initial": "",
                    "shortname": "",
                    "country_name": "Mongolia",
                    "country_code": "MN",
                    "company_match_code": "AYALUUNP",
                    "code": "CUST-EXP-004",
                    "currency_code": "USD",
                },
                {
                    "no": 5,
                    "company_name": "AYALUUNHEALTH",
                    "initial": "",
                    "shortname": "",
                    "country_name": "Mongolia",
                    "country_code": "MN",
                    "company_match_code": "AYALUUNH",
                    "code": "CUST-EXP-005",
                    "currency_code": "USD",
                },
                {
                    "no": 6,
                    "company_name": "Otsuka Pharmaceutical India Pvt Ltd.",
                    "initial": "",
                    "shortname": "",
                    "country_name": "India",
                    "country_code": "IN",
                    "company_match_code": "OPI",
                    "code": "CUST-EXP-006",
                    "currency_code": "USD",
                },
                {
                    "no": 7,
                    "company_name": "Otsuka Pakistan Ltd.",
                    "initial": "",
                    "shortname": "",
                    "country_name": "Pakistan",
                    "country_code": "PK",
                    "company_match_code": "OPPK",
                    "code": "CUST-EXP-007",
                    "currency_code": "USD",
                },
                {
                    "no": 8,
                    "company_name": "Otsuka Pharmaceutical Vietnam Joint Stock Company",
                    "initial": "",
                    "shortname": "",
                    "country_name": "Vietnam",
                    "country_code": "VN",
                    "company_match_code": "OPVN",
                    "code": "CUST-EXP-008",
                    "currency_code": "USD",
                },
                {
                    "no": 9,
                    "company_name": "DKSH South East Asia PTE LTD",
                    "initial": "",
                    "shortname": "",
                    "country_name": "Myanmar",
                    "country_code": "MM",
                    "company_match_code": "DKSHMM",
                    "code": "CUST-EXP-009",
                    "currency_code": "USD",
                },
                {
                    "no": 10,
                    "company_name": "PT MANDIRI LESTARI MEDIKA",
                    "initial": "",
                    "shortname": "",
                    "country_name": "Indonesia",
                    "country_code": "ID",
                    "company_match_code": "MLM",
                    "code": "CUST-EXP-010",
                    "currency_code": "IDR",
                },
            ]

            default_usd = Currency.objects.filter(code="USD").first() or Currency.objects.first()
            default_idr = Currency.objects.filter(code="IDR").first() or default_usd

            saved_customers = {}

            for c_data in CUSTOMER_MASTER_DATA:
                c_name = c_data["company_name"]
                c_init = c_data["initial"]
                c_short = c_data["shortname"]
                cc_code = c_data["country_code"]
                m_code = c_data["company_match_code"]

                # 1. Resolve / Create base_company
                company = (
                    Company.objects.filter(code=m_code).first()
                    or Company.objects.filter(name__iexact=c_name).first()
                    or Company.objects.filter(name__icontains=c_name[:15]).first()
                )
                if not company:
                    company = Company.objects.create(
                        name=c_name,
                        code=m_code,
                        initial=c_init or m_code,
                        shortname=c_short or c_name[:50],
                        status=1,
                        deleted=False,
                    )
                    self.stdout.write(self.style.SUCCESS(f"  [+] Created Company in base_company: {company.name} ({company.code})"))
                else:
                    if c_init and not company.initial:
                        company.initial = c_init
                    if c_short and not company.shortname:
                        company.shortname = c_short
                    company.save()
                    self.stdout.write(f"  [=] Linked Company in base_company: {company.name} (ID: {company.id})")

                # 2. Resolve Country
                country = (
                    Country.objects.filter(code=cc_code).first()
                    or Country.objects.filter(name__iexact=c_data["country_name"]).first()
                    or Country.objects.filter(name__icontains=c_data["country_name"]).first()
                )

                # 3. Currency
                curr = default_idr if c_data.get("currency_code") == "IDR" else default_usd

                # 4. Upsert Customer (supplychain_customer)
                cust = (
                    Customer.objects.filter(name__iexact=c_name).first()
                    or Customer.objects.filter(code=c_data["code"]).first()
                    or Customer.objects.filter(company=company).first()
                )
                if not cust:
                    cust = Customer.objects.create(
                        code=c_data["code"],
                        name=c_name,
                        initial=c_init,
                        shortname=c_short,
                        company=company,
                        country=country,
                        currency=curr,
                        status=1,
                        deleted=False,
                    )
                    self.stdout.write(self.style.SUCCESS(f"  [+] Created Customer: {cust.name} (Code: {cust.code})"))
                else:
                    cust.name = c_name
                    cust.initial = c_init
                    cust.shortname = c_short
                    cust.company = company
                    cust.country = country
                    if not cust.code:
                        cust.code = c_data["code"]
                    if not cust.currency:
                        cust.currency = curr
                    cust.status = 1
                    cust.deleted = False
                    cust.save()
                    self.stdout.write(f"  [=] Updated Customer: {cust.name} (Code: {cust.code})")

                saved_customers[c_name] = cust

            # Link existing PO Export Headers to first customer if unlinked
            first_cust = Customer.objects.first()
            if first_cust:
                updated_pos = POExportHeader.objects.filter(customer__isnull=True).update(customer=first_cust)
                if updated_pos > 0:
                    self.stdout.write(self.style.SUCCESS(f"  [✓] Linked {updated_pos} existing PO Export Headers to customer: {first_cust.name}"))

            # ── 9. Seed Customer Address Master Data ───────────────────────────────
            self.stdout.write(self.style.HTTP_INFO("\n[*] Seeding Customer Addresses (supplychain_customer_address)..."))
            hk_cust = saved_customers.get("Otsuka Phramaceutical (H.K.) Ltd.")
            if hk_cust:
                # Address 1: Shipment
                addr1, created1 = CustomerAddress.objects.get_or_create(
                    customer=hk_cust,
                    type=AddressType.SHIPMENT,
                    addressee="Otsuka Phramaceutical (H.K.) Ltd.",
                    defaults={
                        "full_address": "Rm 1801, 18/F, Lee Garden Three, 1 Sunning Road, Causeway Bay, Hong Kong",
                        "phone_1": "+85228816299",
                        "fax": "+85225775206",
                        "is_default": True,
                        "status": 1,
                        "deleted": False,
                    },
                )
                if not created1:
                    addr1.full_address = "Rm 1801, 18/F, Lee Garden Three, 1 Sunning Road, Causeway Bay, Hong Kong"
                    addr1.phone_1 = "+85228816299"
                    addr1.fax = "+85225775206"
                    addr1.is_default = True
                    addr1.status = 1
                    addr1.deleted = False
                    addr1.save()
                self.stdout.write(self.style.SUCCESS(f"  [✓] Address 1 (Shipment) for {hk_cust.name}: {addr1.addressee}"))

                # Address 2: Consignee & Notify
                addr2, created2 = CustomerAddress.objects.get_or_create(
                    customer=hk_cust,
                    type=AddressType.CONSIGNEE_NOTIFY,
                    addressee="Zuellig Pharma Limited",
                    defaults={
                        "full_address": "6/F, Goodman Interlink, No. 39 Tsing Yi Road, Tsing Yi, Hong Kong",
                        "is_default": False,
                        "status": 1,
                        "deleted": False,
                    },
                )
                if not created2:
                    addr2.full_address = "6/F, Goodman Interlink, No. 39 Tsing Yi Road, Tsing Yi, Hong Kong"
                    addr2.is_default = False
                    addr2.status = 1
                    addr2.deleted = False
                    addr2.save()
                self.stdout.write(self.style.SUCCESS(f"  [✓] Address 2 (Consignee & Notify) for {hk_cust.name}: {addr2.addressee}"))

            # ── 10. Seed Customer Contact Master Data ──────────────────────────────
            self.stdout.write(self.style.HTTP_INFO("\n[*] Seeding Customer Contacts (supplychain_customer_contact)..."))
            if hk_cust:
                contact1, c_created1 = CustomerContact.objects.get_or_create(
                    customer=hk_cust,
                    first_name="Sung",
                    last_name="Duckyong",
                    defaults={
                        "mid_name": "",
                        "title": "Deputy Managing Director",
                        "is_primary": True,
                        "status": 1,
                        "deleted": False,
                    },
                )
                if not c_created1:
                    contact1.mid_name = ""
                    contact1.title = "Deputy Managing Director"
                    contact1.is_primary = True
                    contact1.status = 1
                    contact1.deleted = False
                    contact1.save()
                self.stdout.write(self.style.SUCCESS(f"  [✓] Contact 1 for {hk_cust.name}: {contact1.full_name} ({contact1.title})"))

            # ── 11. Seed Translations for 'customer' Module ────────────────────────
            self.stdout.write(self.style.HTTP_INFO("\n[*] Seeding Translations for Customer Module..."))
            c_mod, _ = TranslationModule.objects.get_or_create(
                code="customer",
                defaults={
                    "name": "Customer Module",
                    "description": "Translations for Supply Chain Master Customer, Addresses, and Contacts",
                    "status": 1,
                },
            )
            for k_code, (en_v, id_v) in CUSTOMER_TRANSLATIONS.items():
                t_key, _ = TranslationKey.objects.get_or_create(
                    module=c_mod,
                    key=k_code,
                    defaults={
                        "name": k_code.replace("_", " ").title(),
                        "default_value": en_v,
                        "status": 1,
                    },
                )
                for l_code, v in [("en", en_v), ("id", id_v)]:
                    trans, _ = Translation.objects.get_or_create(
                        translation_key=t_key,
                        language=l_code,
                        defaults={"value": v, "status": 1},
                    )
                    if trans.value != v:
                        trans.value = v
                        trans.save()
            self.stdout.write(self.style.SUCCESS(f"[+] Seeded {len(CUSTOMER_TRANSLATIONS)} translation keys for Customer."))

            # ── 12. Seed Incoterm Master Data (supplychain_incoterm) ────────────────
            self.stdout.write(self.style.HTTP_INFO("\n[*] Seeding 11 Standard Incoterms (supplychain_incoterm)..."))
            INCOTERMS_DATA = [
                {
                    "code": "FOB",
                    "name": "FOB - Free on Board",
                    "description": "Free on Board: Seller delivers goods on board the vessel nominated by the buyer at the named port of shipment. Risk passes when goods are on board.",
                },
                {
                    "code": "CIF",
                    "name": "CIF - Cost, Insurance, and Freight",
                    "description": "Cost, Insurance, and Freight: Seller delivers goods on board and pays cost, freight, and marine cargo insurance to named port of destination.",
                },
                {
                    "code": "EXW",
                    "name": "EXW - Ex Works",
                    "description": "Ex Works: Seller makes goods available at seller's premises. Buyer incurs all risks and costs from there to destination.",
                },
                {
                    "code": "FCA",
                    "name": "FCA - Free Carrier",
                    "description": "Free Carrier: Seller delivers goods cleared for export to the carrier nominated by buyer at a named place.",
                },
                {
                    "code": "CPT",
                    "name": "CPT - Carriage Paid To",
                    "description": "Carriage Paid To: Seller pays for carriage of goods up to the named place of destination.",
                },
                {
                    "code": "CIP",
                    "name": "CIP - Carriage and Insurance Paid to",
                    "description": "Carriage and Insurance Paid to: Seller pays carriage and comprehensive cargo insurance to the named place of destination.",
                },
                {
                    "code": "DAP",
                    "name": "DAP - Delivered at Place",
                    "description": "Delivered at Place: Seller delivers when goods are placed at buyer's disposal on the arriving means of transport ready for unloading at named place.",
                },
                {
                    "code": "DPU",
                    "name": "DPU - Delivered at Place Unloaded",
                    "description": "Delivered at Place Unloaded: Seller delivers when goods once unloaded from arriving means of transport are placed at disposal of buyer at named place.",
                },
                {
                    "code": "DDP",
                    "name": "DDP - Delivered Duty Paid",
                    "description": "Delivered Duty Paid: Seller delivers goods cleared for import and ready for unloading at named destination with all duties paid.",
                },
                {
                    "code": "CFR",
                    "name": "CFR - Cost and Freight",
                    "description": "Cost and Freight: Seller delivers goods on board and pays freight to named port of destination.",
                },
                {
                    "code": "FAS",
                    "name": "FAS - Free Alongside Ship",
                    "description": "Free Alongside Ship: Seller delivers when goods are placed alongside the vessel nominated by buyer at named port of shipment.",
                },
            ]

            for inco_dict in INCOTERMS_DATA:
                inco_obj, inco_created = Incoterm.objects.get_or_create(
                    code=inco_dict["code"],
                    defaults={
                        "name": inco_dict["name"],
                        "description": inco_dict["description"],
                        "status": 1,
                        "deleted": False,
                    },
                )
                if not inco_created:
                    inco_obj.name = inco_dict["name"]
                    inco_obj.description = inco_dict["description"]
                    inco_obj.status = 1
                    inco_obj.deleted = False
                    inco_obj.save()
                self.stdout.write(self.style.SUCCESS(f"  [✓] Incoterm {inco_obj.code}: {inco_obj.name}"))

            # Link existing PO Export Headers with matching Incoterm
            for po_header in POExportHeader.objects.filter(incoterm__isnull=True):
                if po_header.incoterms:
                    matched_inco = Incoterm.objects.filter(code=po_header.incoterms).first()
                    if matched_inco:
                        po_header.incoterm = matched_inco
                        po_header.save(update_fields=["incoterm"])
                        self.stdout.write(f"  [✓] Linked PO {po_header.po_no} to Incoterm {matched_inco.code}")

            # ── 13. Seed Translations for 'incoterm' Module ─────────────────────────
            self.stdout.write(self.style.HTTP_INFO("\n[*] Seeding Translations for Incoterm Module..."))
            inco_mod, _ = TranslationModule.objects.get_or_create(
                code="incoterm",
                defaults={
                    "name": "Incoterm Module",
                    "description": "Translations for Supply Chain Master Incoterms",
                    "status": 1,
                },
            )
            for k_code, (en_v, id_v) in INCOTERM_TRANSLATIONS.items():
                t_key, _ = TranslationKey.objects.get_or_create(
                    module=inco_mod,
                    key=k_code,
                    defaults={
                        "name": k_code.replace("_", " ").title(),
                        "default_value": en_v,
                        "status": 1,
                    },
                )
                for l_code, v in [("en", en_v), ("id", id_v)]:
                    trans, _ = Translation.objects.get_or_create(
                        translation_key=t_key,
                        language=l_code,
                        defaults={"value": v, "status": 1},
                    )
                    if trans.value != v:
                        trans.value = v
                        trans.save()
            self.stdout.write(self.style.SUCCESS(f"[+] Seeded {len(INCOTERM_TRANSLATIONS)} translation keys for Incoterm."))

            # ── 14. Seed Translations for 'qad_sync' Module ────────────────────────
            self.stdout.write(self.style.HTTP_INFO("\n[*] Seeding Translations for QAD Sync Module..."))
            qad_mod, _ = TranslationModule.objects.get_or_create(
                code="qad_sync",
                defaults={
                    "name": "QAD Sync Module",
                    "description": "Translations for QAD SCM Synchronization Monitor",
                    "status": 1,
                },
            )
            for k_code, (en_v, id_v) in QAD_SYNC_TRANSLATIONS.items():
                t_key, _ = TranslationKey.objects.get_or_create(
                    module=qad_mod,
                    key=k_code,
                    defaults={
                        "name": k_code.replace("_", " ").title(),
                        "default_value": en_v,
                        "status": 1,
                    },
                )
                for l_code, v in [("en", en_v), ("id", id_v)]:
                    trans, _ = Translation.objects.get_or_create(
                        translation_key=t_key,
                        language=l_code,
                        defaults={"value": v, "status": 1},
                    )
                    if trans.value != v:
                        trans.value = v
                        trans.save()
            self.stdout.write(self.style.SUCCESS(f"[+] Seeded {len(QAD_SYNC_TRANSLATIONS)} translation keys for QAD Sync."))

            # ── 15. Cache Flush ────────────────────────────────────────────────────
            clear_has_access_cache()
            clear_translation_cache("customer")
            clear_translation_cache("incoterm")
            clear_translation_cache("purchase_order")
            clear_translation_cache("qad_sync")
            clear_translation_cache()

            self.stdout.write(self.style.SUCCESS("\n[✓] ALL SUPPLY CHAIN MENUS, MASTER CUSTOMERS, ADDRESSES, CONTACTS, INCOTERMS & TRANSLATIONS SEEDED SUCCESSFULLY!"))
