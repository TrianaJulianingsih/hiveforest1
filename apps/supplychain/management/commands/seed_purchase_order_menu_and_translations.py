"""
seed_purchase_order_menu_and_translations.py
Management command to seed:
1. TranslationModule, TranslationKey, and Translation for Purchase Order ('purchase_order')
2. CMS MenuItem for Purchase Orders (/supplychain/purchase-orders/) in Supply Chain Management app
3. Permissions for Purchase Order menu

Usage:
    python manage.py seed_purchase_order_menu_and_translations
    python manage.py seed_purchase_order_menu_and_translations --force
"""

from django.core.management.base import BaseCommand
from apps.base.models.translation_models import TranslationModule, TranslationKey, Translation
from apps.cms.models.app_managers_models import ApplicationList
from apps.cms.models.module_managers_models import ModuleList
from apps.cms.models.menu_system_models import MenuItem


TRANSLATION_MODULE_CODE = "purchase_order"
TRANSLATION_MODULE_NAME = "Purchase Order Module"
TRANSLATION_MODULE_DESC = "Translations and localization for Supply Chain Purchase Orders"

TRANSLATION_KEYS = {
    # ── Page Titles & Headings ────────────────────────────────
    "page_title": ("Purchase Orders", "Pesanan Pembelian"),
    "page_subtitle": ("Manage and track international & domestic purchase orders", "Kelola dan lacak pesanan pembelian internasional & domestik"),
    "page_add": ("Add Purchase Order", "Tambah Pesanan Pembelian"),
    "page_edit": ("Edit Purchase Order", "Ubah Pesanan Pembelian"),
    "page_detail": ("Purchase Order Details", "Detail Pesanan Pembelian"),
    "page_list": ("Purchase Orders List", "Daftar Pesanan Pembelian"),
    "add_title": ("Add Purchase Order", "Tambah Pesanan Pembelian"),
    "edit_title": ("Edit Purchase Order", "Ubah Pesanan Pembelian"),
    "detail_title": ("Purchase Order Details", "Detail Pesanan Pembelian"),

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

    # ── KPI Cards ──────────────────────────────────────────────
    "kpi_total_orders": ("Total Orders", "Total Pesanan"),
    "kpi_total_qty": ("Total Quantity", "Total Kuantitas"),
    "kpi_total_amount": ("Total Order Value", "Total Nilai Order"),
    "kpi_countries": ("Destination Countries", "Negara Tujuan"),
    "registered_records": ("registered records", "data terdaftar"),

    # ── Table & Field Labels ───────────────────────────────────
    "col_id": ("ID", "ID"),
    "col_po_no": ("PO Number", "Nomor PO"),
    "col_po_id": ("Ref / PO ID", "Ref / ID PO"),
    "col_item": ("Distributor Item", "Barang Distributor"),
    "col_country": ("Country", "Negara"),
    "col_date": ("PO Date", "Tanggal PO"),
    "col_coo": ("COO No / Date", "Nomor / Tgl COO"),
    "col_qty": ("Quantity", "Kuantitas"),
    "col_price": ("Unit Price", "Harga Satuan"),
    "col_total": ("Total Amount", "Total Nilai"),
    "col_currency": ("Currency", "Mata Uang"),
    "col_incoterms": ("Incoterms", "Incoterms"),
    "col_eta": ("Requested ETA", "Permintaan ETA"),
    "col_status": ("Status", "Status"),
    "col_actions": ("Actions", "Aksi"),
    "status_active": ("Active", "Aktif"),
    "status_inactive": ("Inactive", "Non-Aktif"),
    "action_detail": ("View Details", "Lihat Rincian"),
    "action_edit": ("Edit", "Ubah"),
    "action_delete": ("Delete", "Hapus"),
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
                if not created and force:
                    trans.value = text_val
                    trans.save()
                    translations_updated += 1

        self.stdout.write(self.style.SUCCESS(f"  Translations seeded: {keys_created} new keys, {len(TRANSLATION_KEYS)} verified."))

        # ── 2. CMS Menu Items ──────────────────────────────────────────
        self.stdout.write(self.style.HTTP_INFO("\n[2/2] Seeding CMS Menu Items..."))

        # Find Supply Chain Application (ID: 6 or code: SC)
        app = (
            ApplicationList.objects.filter(id=6).first()
            or ApplicationList.objects.filter(code__iexact="SC").first()
            or ApplicationList.objects.filter(name__icontains="Supply Chain").first()
        )

        # Find Distribution Module (ID: 1 or code: SC-Dist)
        mod = None
        if app:
            mod = (
                ModuleList.objects.filter(application=app, code__iexact="SC-Dist").first()
                or ModuleList.objects.filter(application=app, id=1).first()
                or ModuleList.objects.filter(application=app).first()
            )

        po_menu_code = "SC105"
        po_menu_url = "/supplychain/purchase-orders/"

        menu_po, po_created = MenuItem.objects.get_or_create(
            code=po_menu_code,
            defaults={
                "name": "Purchase Orders",
                "shortname": "Purchase Orders",
                "initial": "PO",
                "application": app,
                "module": mod,
                "icon": "nav-icon fas fa-file-invoice-dollar",
                "url": po_menu_url,
                "order": 5,
                "status": 1,
                "deleted": False,
            },
        )

        if po_created:
            self.stdout.write(self.style.SUCCESS(f"  [+] Menu Item created : {menu_po.name} ({po_menu_url})"))
        else:
            if force:
                menu_po.name = "Purchase Orders"
                menu_po.shortname = "Purchase Orders"
                menu_po.initial = "PO"
                menu_po.url = po_menu_url
                menu_po.icon = "nav-icon fas fa-file-invoice-dollar"
                menu_po.application = app
                menu_po.module = mod
                menu_po.status = 1
                menu_po.deleted = False
                menu_po.save()
                self.stdout.write(self.style.SUCCESS(f"  [^] Menu Item updated : {menu_po.name}"))
            else:
                self.stdout.write(f"  [=] Menu Item exists  : {menu_po.name} ({menu_po.code})")

        self.stdout.write(self.style.SUCCESS("\nDone! Menu and translations seeding completed."))
