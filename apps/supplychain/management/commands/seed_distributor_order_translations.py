from django.core.management.base import BaseCommand
from apps.base.models.translation_models import TranslationModule, TranslationKey, Translation
from apps.base.utils.translation_utils import clear_translation_cache


TRANSLATION_MODULE_CODE = "order"
TRANSLATION_MODULE_NAME = "Distributor Order Module"
TRANSLATION_MODULE_DESC = "Translations and localization for Supply Chain Distributor Orders"

TRANSLATION_KEYS = {
    # Page Titles & Headings
    "page_title": ("Distributor Orders", "Pesanan Distributor"),
    "page_subtitle": ("Monitoring and master management of distributor orders", "Pemantauan dan pengelolaan master pesanan distributor"),
    "page_add": ("New Distributor Order", "Tambah Pesanan Distributor"),
    "page_edit": ("Edit Distributor Order", "Ubah Pesanan Distributor"),
    "page_view": ("Distributor Order Details", "Detail Pesanan Distributor"),
    "page_detail": ("Distributor Order Details", "Detail Pesanan Distributor"),
    "records": ("records", "data"),

    # Action Buttons
    "btn_add": ("New Order", "Order Baru"),
    "btn_back": ("Back to List", "Kembali ke Daftar"),
    "btn_view": ("View", "Lihat"),
    "btn_view_order": ("View Order", "Lihat Order"),
    "btn_edit": ("Edit", "Ubah"),
    "btn_delete": ("Delete", "Hapus"),
    "btn_reset": ("Reset", "Reset"),
    "btn_save_order": ("Save Order", "Simpan Order"),
    "btn_save_changes": ("Save Changes", "Simpan Perubahan"),
    "btn_add_item": ("Add Line", "Tambah Baris"),

    # KPI Metrics
    "kpi_total_orders": ("Total Orders", "Total Pesanan"),
    "kpi_active_orders": ("Active Orders", "Pesanan Aktif"),
    "kpi_distributors": ("Distributors", "Distributor"),
    "kpi_branches": ("Branches", "Cabang"),
    "unit_orders": ("Orders", "Order"),
    "unit_active": ("Active", "Aktif"),
    "unit_distrib": ("Distributors", "Distributor"),
    "unit_branches": ("Branches", "Cabang"),
    "unit_lines": ("Lines", "Baris"),

    # Filters
    "search_placeholder": ("Search Order No, distributor, branch...", "Cari Nomor Order, distributor, cabang..."),
    "filter_all_distributors": ("All Distributors", "Semua Distributor"),
    "filter_all_branches": ("All Branches", "Semua Cabang"),
    "filter_all_ordertypes": ("All Order Types", "Semua Tipe Order"),
    "filter_all_status": ("All Status", "Semua Status"),
    "status_active": ("Active", "Aktif"),
    "status_inactive": ("Inactive", "Non-Aktif"),
    "dt_show": ("Show", "Tampilkan"),
    "dt_entries": ("entries", "baris"),
    "dt_all": ("All", "Semua"),
    "btn_reset_filters": ("Reset", "Reset"),

    # Table Column Headers
    "col_id": ("#", "#"),
    "col_order_no": ("Order No", "Nomor Order"),
    "col_distributor": ("Distributor", "Distributor"),
    "col_branch": ("Branch", "Cabang"),
    "col_type": ("Type", "Tipe"),
    "col_date": ("Order Date", "Tanggal Order"),
    "col_due": ("Due Date", "Jatuh Tempo"),
    "col_desc": ("Description", "Deskripsi"),
    "col_remarks": ("Remarks", "Catatan"),
    "col_lines": ("Lines", "Baris"),
    "col_value": ("Total Value", "Total Nilai"),
    "col_progress": ("Progress", "Progress"),
    "col_status": ("Status", "Status"),
    "col_actions": ("Actions", "Aksi"),
    "col_line": ("Line", "Baris"),
    "col_group": ("Item Group", "Grup Barang"),
    "col_item": ("Product Item", "Barang Produk"),
    "col_qty": ("Qty", "Qty"),
    "col_uom": ("UoM", "Satuan"),
    "col_unit_price": ("Price", "Harga"),
    "col_amount": ("Amount", "Jumlah"),
    "col_delete": ("Delete", "Hapus"),
    "total_overall": ("Grand Total:", "Total Keseluruhan:"),

    # SweetAlert & Dialogs
    "confirm_delete_title": ("Hapus Order?", "Hapus Order?"),
    "confirm_delete_text": ("Apakah Anda yakin ingin menghapus Order", "Apakah Anda yakin ingin menghapus Order"),
    "btn_confirm_delete": ("Ya, Hapus!", "Ya, Hapus!"),
    "btn_cancel": ("Batal", "Batal"),
    "msg_deleted_title": ("Terhapus!", "Terhapus!"),
    "msg_deleted_text": ("Order berhasil dihapus.", "Order berhasil dihapus."),

    # Form & Sections
    "form_subtitle": ("Input distributor order parameters and configure line items", "Input parameter pesanan distributor dan konfigurasikan baris produk"),
    "form_edit_subtitle": ("Modify order details, schedule dates, and configure item lines", "Ubah detail pesanan, tanggal jadwal, dan konfigurasi baris produk"),
    "form_check_errors": ("Please check the following form errors:", "Silakan periksa kesalahan input form berikut:"),
    "sec_order_info": ("Order Header & Distribution Information", "Informasi Header & Distribusi Pesanan"),
    "sec_order_sub": ("Distributor selection, delivery branch, order type, and dates", "Pilihan distributor, cabang pengiriman, tipe order, dan tanggal"),
    "sec_order_sub2": ("Branch allocation, descriptions, remarks, and audit status", "Alokasi cabang, deskripsi, catatan, dan status audit"),
    "sec_order_items": ("Order Line Items Detail", "Rincian Baris Produk Pesanan"),
    "sec_order_items_sub": ("Configure products, quantities, unit prices, and line amounts", "Konfigurasi produk, kuantitas, harga satuan, dan total nilai"),
    "help_distributor_select": ("Select distributor to populate branches", "Pilih distributor untuk memuat cabang"),
    "label_order_total_value": ("Total Order Value", "Total Nilai Pesanan"),
    "card_order_header_info": ("Order Header Information", "Informasi Header Pesanan"),
    "card_order_delivery_info": ("Fulfillment & Status Information", "Informasi Pengiriman & Status"),
    "no_remarks": ("No remarks provided.", "Tidak ada catatan."),
    "created_at": ("Created At", "Dibuat Pada"),
    "updated_at": ("Last Updated", "Terakhir Diperbarui"),
    "audit_created": ("Created", "Dibuat"),
    "audit_updated": ("Updated", "Diperbarui"),
    "audit_by": ("by", "oleh"),

    # DataTables Defaults
    "dt_search": ("Search:", "Cari:"),
    "dt_search_placeholder": ("Search Order No, distributor, branch...", "Cari Nomor Order, distributor, cabang..."),
    "dt_length_menu": ("Show _MENU_ entries", "Tampilkan _MENU_ data"),
    "dt_info": ("Showing _START_ to _END_ of _TOTAL_ entries", "Menampilkan _START_ sampai _END_ dari _TOTAL_ data"),
    "dt_info_empty": ("Showing 0 to 0 of 0 entries", "Menampilkan 0 sampai 0 dari 0 data"),
    "dt_info_filtered": ("(filtered from _MAX_ total entries)", "(disaring dari _MAX_ total data)"),
    "dt_zero_records": ("No matching records found", "Tidak ada data yang cocok"),
    "dt_empty_table": ("No orders available", "Tidak ada order tersedia"),
    "dt_first": ("First", "Pertama"),
    "dt_last": ("Last", "Terakhir"),
    "dt_next": ("Next", "Berikutnya"),
    "dt_previous": ("Previous", "Sebelumnya"),
}


class Command(BaseCommand):
    help = "Seed translations for Distributor Orders module (order)"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding translations for module 'order'..."))
        module, _ = TranslationModule.objects.update_or_create(
            code=TRANSLATION_MODULE_CODE,
            defaults={
                "name": TRANSLATION_MODULE_NAME,
                "description": TRANSLATION_MODULE_DESC,
            },
        )

        created_keys = 0
        created_trans = 0

        for key_str, (val_en, val_id) in TRANSLATION_KEYS.items():
            tkey, created = TranslationKey.objects.update_or_create(
                module=module,
                key=key_str,
                defaults={"default_value": val_en},
            )
            if created:
                created_keys += 1

            for lang, val in (("en", val_en), ("id", val_id)):
                _, t_created = Translation.objects.update_or_create(
                    translation_key=tkey,
                    language=lang,
                    defaults={"value": val},
                )
                if t_created:
                    created_trans += 1

        clear_translation_cache()
        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully seeded '{TRANSLATION_MODULE_CODE}': {len(TRANSLATION_KEYS)} keys processed."
            )
        )
