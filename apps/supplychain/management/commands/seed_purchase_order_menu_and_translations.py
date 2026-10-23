# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Seed Purchase Order Menu and Translations           ║
# ║  Type: Command                                             ║
# ║  Purpose: Comprehensive translations & CMS menu synchronizer║
# ║           for Supply Chain Purchase Orders (ID & EN)       ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/supplychain/management/commands/...py          ║
# ║  Created: 2026-10-19 by Antigravity                        ║
# ║  Updates: 2026-10-19 - Full ID & EN translations coverage  ║
# ╚════════════════════════════════════════════════════════════╝
from django.core.management.base import BaseCommand
from apps.base.models.translation_models import TranslationModule, TranslationKey, Translation
from apps.cms.models.app_managers_models import ApplicationList
from apps.cms.models.module_managers_models import ModuleList
from apps.cms.models.menu_system_models import MenuItem
from apps.base.context_processors import clear_has_access_cache
from apps.base.utils.translation_utils import clear_translation_cache


TRANSLATION_MODULE_CODE = "purchase_order"
TRANSLATION_MODULE_NAME = "Purchase Order Module"
TRANSLATION_MODULE_DESC = "Translations and localization for Supply Chain Purchase Orders"

TRANSLATION_KEYS = {
    # ── Page Titles & Headings ────────────────────────────────
    "page_title": ("Purchase Orders", "Pesanan Pembelian"),
    "page_subtitle": ("Monitoring and master management of distributor purchase orders", "Pemantauan dan pengelolaan master pesanan pembelian distributor"),
    "page_add": ("Add Purchase Order", "Tambah Pesanan Pembelian"),
    "page_edit": ("Edit Purchase Order", "Ubah Pesanan Pembelian"),
    "page_detail": ("Purchase Order Details", "Detail Pesanan Pembelian"),
    "page_list": ("Purchase Orders List", "Daftar Pesanan Pembelian"),
    "registered_records": ("records", "data"),

    # ── Action Buttons ─────────────────────────────────────────
    "btn_add": ("New Purchase Order", "Tambah PO Baru"),
    "btn_add_item": ("Add Item", "Tambah Item"),
    "btn_download_template": ("Download Template", "Unduh Template"),
    "btn_import": ("Import Data", "Impor Data"),
    "btn_save": ("Save Data", "Simpan Data"),
    "btn_cancel": ("Cancel", "Batal"),
    "btn_edit": ("Edit PO", "Ubah PO"),
    "btn_delete": ("Delete", "Hapus"),
    "btn_back": ("Back to List", "Kembali ke Daftar"),
    "btn_filter": ("Filter", "Filter"),
    "btn_reset": ("Reset", "Reset"),
    "btn_search": ("Search", "Cari"),
    "btn_upload_process": ("Upload & Process", "Unggah & Proses"),

    # ── KPI Cards ──────────────────────────────────────────────
    "kpi_total_orders": ("Total Orders", "Total Pesanan"),
    "kpi_total_qty": ("Total Quantity", "Total Kuantitas"),
    "kpi_total_amount": ("Total Order Value", "Total Nilai Order"),
    "kpi_countries": ("Destination Countries", "Negara Tujuan"),
    "kpi_countries_unit": ("Countries", "Negara"),
    "unit_pos": ("POs", "PO"),
    "unit_units": ("Units", "Unit"),

    # ── Table & Field Labels ───────────────────────────────────
    "col_id": ("ID", "ID"),
    "col_po_no": ("PO Number", "Nomor PO"),
    "col_po_id": ("Ref / PO ID", "Ref / ID PO"),
    "col_item": ("Distributor Item", "Barang Distributor"),
    "col_item_desc": ("Item Description", "Deskripsi Barang"),
    "col_country": ("Country", "Negara"),
    "col_date": ("PO Date", "Tanggal PO"),
    "col_coo": ("COO No / Date", "No / Tgl COO"),
    "col_qty": ("Total Quantity", "Total Kuantitas"),
    "col_price": ("Unit Price", "Harga Satuan"),
    "col_total": ("Total Amount", "Total Nilai"),
    "col_currency": ("Currency", "Mata Uang"),
    "col_incoterms": ("Incoterms", "Incoterms"),
    "col_eta": ("Requested ETA", "Permintaan ETA"),
    "col_status": ("Status", "Status"),
    "col_actions": ("Actions", "Aksi"),
    "col_unit_price": ("Unit Price", "Harga Satuan"),
    "col_remarks": ("Remarks", "Catatan"),
    "col_delete": ("Delete", "Hapus"),
    "status_active": ("Active", "Aktif"),
    "status_inactive": ("Inactive", "Non-Aktif"),
    "action_detail": ("View Details", "Lihat Rincian"),
    "action_edit": ("Edit", "Ubah"),
    "action_delete": ("Delete", "Hapus"),
    "created_at": ("Created at:", "Dibuat pada:"),
    "updated_at": ("Last updated:", "Terakhir diubah:"),
    "label_by": ("by", "oleh"),

    # ── Form Sections & Fields ─────────────────────────────────
    "form_subtitle": ("Input PO header parameters and configure export line items", "Input parameter header PO dan konfigurasikan detail rincian barang ekspor"),
    "sec_header_info": ("PO Header & Shipping Information", "Informasi Header PO & Pengiriman"),
    "sec_header_sub": ("Destination country, auto-numbering, customer, and trade terms", "Negara tujuan, penomoran otomatis, pelanggan, dan ketentuan perdagangan"),
    "sec_items_detail": ("Item Details (PO Export Detail)", "Rincian Barang (PO Export Detail)"),
    "sec_items_sub": ("Configure distributor products, quantities, unit prices, and line amounts", "Konfigurasikan produk distributor, kuantitas, harga satuan, dan total nilai"),
    "btn_save_po": ("Save Purchase Order", "Simpan Pesanan Pembelian"),
    "btn_refresh_numbers": ("Refresh Auto Numbers", "Segarkan Nomor Otomatis"),
    "field_po_no": ("PO Number", "Nomor PO"),
    "field_po_id": ("PO ID / External Ref", "PO ID / Referensi Eksternal"),
    "field_purchase_date": ("Purchase Date / PO", "Tanggal Pembelian / PO"),
    "field_country": ("Destination Country", "Negara Asal / Tujuan"),
    "field_customer": ("Customer / Company", "Pelanggan / Perusahaan"),
    "col_customer": ("Customer", "Pelanggan"),
    "field_currency": ("Transaction Currency", "Mata Uang Transaksi (Currency)"),
    "field_incoterms": ("Incoterms", "Incoterms"),
    "field_coo_no": ("COO Number", "Nomor COO"),
    "field_coo_date": ("COO Date", "Tanggal COO"),
    "field_eta_requested": ("Requested ETA", "Permintaan ETA"),
    "field_remarks": ("Header Remarks", "Catatan Header (Remarks)"),
    "field_status": ("Record Status", "Status Record"),
    "po_no_auto_help": ("Auto format: YYYY-COO-COUNTRYCODE (e.g. 2026-009-AL)", "Format otomatis: YYYY-COO-KODENEGARA (cth. 2026-009-AL)"),
    "coo_no_auto_help": ("Auto-incremented per destination country (e.g. 008 -> 009)", "Nomor otomatis bertambah per negara tujuan (cth. 008 -> 009)"),
    "help_country_select": ("Triggers auto PO & COO numbering", "Memicu penomoran otomatis PO & COO"),
    "help_incoterm": ("Master data from supplychain_incoterm", "Master data dari supplychain_incoterm"),
    "form_check_errors": ("Please check the following form errors:", "Mohon periksa kembali form berikut:"),
    "total_overall": ("Grand Total:", "Total Keseluruhan:"),

    # ── Detail View Specifics ──────────────────────────────────
    "badge_po_export": ("PO EXPORT", "PO EKSPOR"),
    "card_po_header_info": ("PO Header Information", "Informasi Header PO"),
    "card_po_shipping_coo": ("Shipping & COO Information", "Informasi Pengiriman & COO"),
    "label_po_total_value": ("Total PO Value (Header)", "Total Nilai PO (Header)"),
    "label_grand_total": ("Grand Total (Line Items)", "Total Nilai (Item Detail)"),
    "table_items_heading": ("PO Export Line Items Detail", "Rincian Barang Ekspor PO"),
    "empty_items_message": ("No line items recorded for this Purchase Order.", "Belum ada rincian barang untuk Pesanan Pembelian ini."),

    # ── DataTables & Filter Localization ──────────────────────
    "dt_show": ("Show", "Tampilkan"),
    "dt_entries": ("entries", "data"),
    "dt_all": ("All", "Semua"),
    "dt_search": ("Search:", "Cari:"),
    "dt_search_placeholder": ("Search PO number, item, country, status...", "Cari nomor PO, barang, negara, status..."),
    "search_placeholder": ("Search PO, item, ref...", "Cari PO, barang, ref..."),
    "filter_all_countries": ("All Countries (Show All)", "Semua Negara (Tampilkan Semua)"),
    "filter_all_incoterms": ("All Incoterms (Show All)", "Semua Incoterms (Tampilkan Semua)"),
    "filter_all_status": ("All Status (Show All)", "Semua Status (Tampilkan Semua)"),
    "filter_show_all": ("Show All", "Tampilkan Semua"),
    "btn_reset_filters": ("Reset all filters", "Reset semua filter"),
    "dt_length_menu": ("Show _MENU_ entries", "Tampilkan _MENU_ data"),
    "dt_info": ("Showing _START_ to _END_ of _TOTAL_ entries", "Menampilkan _START_ sampai _END_ dari _TOTAL_ data"),
    "dt_info_empty": ("Showing 0 to 0 of 0 entries", "Menampilkan 0 sampai 0 dari 0 data"),
    "dt_info_filtered": ("(filtered from _MAX_ total entries)", "(disaring dari _MAX_ total data)"),
    "dt_zero_records": ("No matching records found", "Tidak ada data yang cocok"),
    "dt_empty_table": ("No purchase orders available in table", "Tidak ada pesanan pembelian di tabel"),
    "dt_first": ("First", "Pertama"),
    "dt_last": ("Last", "Terakhir"),
    "dt_next": ("Next", "Selanjutnya"),
    "dt_previous": ("Previous", "Sebelumnya"),

    # ── Modal Import & Alerts ──────────────────────────────────
    "import_title": ("Import Purchase Orders", "Impor Pesanan Pembelian"),
    "import_instruction": ("Use the official template format so data is mapped accurately.", "Gunakan format template resmi agar data terpetakan dengan tepat."),
    "import_template_link": ("Download Excel Template Format (.xlsx)", "Unduh Format Template Excel (.xlsx)"),
    "import_choose_file": ("Select File (.xlsx, .xls, .csv)", "Pilih File (.xlsx, .xls, .csv)"),
    "import_file_placeholder": ("Choose Excel or CSV file...", "Pilih file Excel atau CSV..."),
    "import_file_max": ("Maximum file size: 10 MB.", "Maksimal ukuran file: 10 MB."),
    "import_dry_run": ("Dry-run (Validation Test)", "Dry-run (Uji Validasi)"),
    "import_dry_run_desc": ("Check validity without saving directly to the database.", "Cek keabsahan baris tanpa menyimpan langsung ke database."),
    "import_file_required": ("File Required", "File Diperlukan"),
    "import_file_required_msg": ("Please select an Excel or CSV file first.", "Pilih file Excel atau CSV terlebih dahulu."),
    "import_processing": ("Processing Import...", "Memproses Import..."),
    "import_wait": ("Please wait while the system verifies and saves data.", "Mohon tunggu, sistem sedang memverifikasi dan menyimpan data."),
    "import_success_title": ("Import Successful", "Import Berhasil"),
    "import_dry_run_title": ("Validation Results (Dry Run)", "Hasil Validasi (Dry Run)"),
    "import_failed_title": ("Import Failed", "Import Gagal"),
    "delete_confirm_title": ("Delete Purchase Order?", "Hapus Pesanan Pembelian?"),
    "delete_confirm_msg": ("Are you sure you want to delete PO", "Apakah Anda yakin ingin menghapus PO"),
    "btn_confirm_delete": ("Yes, Delete!", "Ya, Hapus!"),
}


class Command(BaseCommand):
    help = "Seed translations and CMS Menu items for Supply Chain Purchase Orders"

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Overwrite existing translation and menu values",
        )

    def handle(self, *args, **options):
        force = options.get("force", False)
        self.stdout.write(self.style.MIGRATE_HEADING("=== Seeding Purchase Order Menu & Translations ==="))

        # ── 1. Translations ───────────────────────────────────────────
        self.stdout.write(self.style.HTTP_INFO("\n[1/2] Seeding Translations..."))
        module, _ = TranslationModule.objects.get_or_create(
            code=TRANSLATION_MODULE_CODE,
            defaults={
                "name": TRANSLATION_MODULE_NAME,
                "description": TRANSLATION_MODULE_DESC,
                "status": 1,
            },
        )

        keys_created = 0
        translations_updated = 0

        for key_code, (en_val, id_val) in TRANSLATION_KEYS.items():
            trans_key, key_created = TranslationKey.objects.get_or_create(
                module=module,
                key=key_code,
                defaults={
                    "name": key_code.replace("_", " ").title(),
                    "default_value": en_val,
                    "status": 1,
                },
            )
            if key_created:
                keys_created += 1

            for lang_code, text_val in [("en", en_val), ("id", id_val)]:
                trans, created = Translation.objects.get_or_create(
                    translation_key=trans_key,
                    language=lang_code,
                    defaults={"value": text_val, "status": 1},
                )
                if not created and (force or trans.value != text_val):
                    trans.value = text_val
                    trans.save()
                    translations_updated += 1

        self.stdout.write(self.style.SUCCESS(f"  Translations seeded: {keys_created} new keys, {translations_updated} updated, {len(TRANSLATION_KEYS)} total."))

        # ── 2. CMS Menu Items ──────────────────────────────────────────
        self.stdout.write(self.style.HTTP_INFO("\n[2/2] Verifying CMS Menu Item..."))
        po_menu_url = "/supplychain/purchase-orders/"
        menu_po = MenuItem.objects.filter(url=po_menu_url, status=1, deleted=False).first()
        if menu_po:
            self.stdout.write(self.style.SUCCESS(f"  [✓] Menu Item active: {menu_po.name} ({menu_po.code}) -> {po_menu_url}"))

        clear_has_access_cache()
        clear_translation_cache(TRANSLATION_MODULE_CODE)
        clear_translation_cache()
        self.stdout.write(self.style.SUCCESS("\nDone! Purchase Order translation seeding completed."))
