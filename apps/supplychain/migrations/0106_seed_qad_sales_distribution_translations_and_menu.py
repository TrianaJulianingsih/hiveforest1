from django.db import migrations
from django.db.models import Q

TRANSLATION_MODULE_CODE = "qad_sales_distribution"
TRANSLATION_MODULE_NAME = "QAD Sales & Distribution Module"
TRANSLATION_MODULE_DESC = "Translations for QAD Sales Orders, Delivery Orders, Invoices and Work Orders"

TRANSLATION_KEYS = {
    # ── Page Titles & Headings ────────────────────────────────
    "title_sales_orders": ("QAD Sales Orders", "Sales Order QAD"),
    "title_delivery_orders": ("QAD Delivery Orders", "Delivery Order QAD"),
    "title_invoices": ("QAD Invoices", "Invoice QAD"),
    "title_work_orders": ("QAD Work Orders", "Work Order QAD"),
    "detail_title_sales_orders": ("Sales Order Details (Line Items)", "Detail Sales Order (Item Baris)"),
    "detail_title_invoices": ("Invoice Details (Line Items)", "Detail Invoice (Item Baris)"),
    "detail_title_work_orders": ("Work Order Details (Components)", "Detail Work Order (Komponen)"),

    # ── Action Buttons ─────────────────────────────────────────
    "btn_expand_all": ("Expand all", "Buka semua"),
    "btn_collapse_all": ("Collapse all", "Tutup semua"),
    "btn_toggle_detail": ("Show / hide detail lines", "Tampilkan / sembunyikan detail"),
    "btn_open_full_record": ("Open full record", "Buka data lengkap"),

    # ── Detail Lines ───────────────────────────────────────────
    "qad_reference": ("QAD Reference", "Referensi QAD"),
    "qad_table": ("QAD Table", "Tabel QAD"),
    "source": ("Source", "Sumber"),
    "line_singular": ("line", "baris"),
    "line_plural": ("lines", "baris"),
    "no_detail": ("No detail lines for this record.", "Tidak ada detail untuk data ini."),
    "loading_detail": ("Loading detail lines...", "Memuat detail..."),
    "load_detail_failed": ("Failed to load detail lines.", "Gagal memuat detail."),

    # ── DataTable ──────────────────────────────────────────────
    "dt_length_menu": ("Show _MENU_ entries", "Tampilkan _MENU_ data"),
    "dt_search": ("Search:", "Cari:"),
    "dt_info": ("Showing _START_ to _END_ of _TOTAL_ entries", "Menampilkan _START_ sampai _END_ dari _TOTAL_ data"),
    "dt_info_empty": ("Showing 0 to 0 of 0 entries", "Menampilkan 0 sampai 0 dari 0 data"),
    "dt_info_filtered": ("(filtered from _MAX_ total entries)", "(disaring dari _MAX_ total data)"),
    "dt_processing": ("Loading...", "Memuat..."),
    "dt_first": ("First", "Pertama"),
    "dt_last": ("Last", "Terakhir"),
    "dt_next": ("Next", "Selanjutnya"),
    "dt_previous": ("Previous", "Sebelumnya"),
    "no_data": ("No data available.", "Tidak ada data."),
    "no_match": ("No matching records found.", "Tidak ada data yang cocok."),

    # ── Table & Field Labels (shared) ──────────────────────────
    "col_detail": ("Detail", "Detail"),
    "col_destination": ("Destination", "Tujuan"),
    "col_qad_uat": ("Last Sync", "Sinkronisasi Terakhir"),

    # ── Sales Orders (so_mstr / sod_det) ───────────────────────
    "col_so_nbr": ("SO Number", "Nomor SO"),
    "col_so_cust": ("Customer", "Pelanggan"),
    "col_so_bill": ("Bill-To", "Bill-To"),
    "col_so_ship": ("Ship-To", "Ship-To"),
    "col_so_site": ("Site", "Site"),
    "col_so_ord_date": ("Order Date", "Tanggal Order"),
    "col_so_req_date": ("Req. Date", "Tanggal Permintaan"),
    "col_so_due_date": ("Due Date", "Jatuh Tempo"),
    "col_so_curr": ("Curr", "Mata Uang"),
    "col_so_cr_terms": ("Credit Terms", "Termin Kredit"),
    "col_sod_line": ("Line", "Baris"),
    "col_sod_part": ("Part (QAD SKU)", "Part (SKU QAD)"),
    "col_sod_site": ("Site", "Site"),
    "col_sod_loc": ("Location", "Lokasi"),
    "col_sod_um": ("UM", "Satuan"),
    "col_sod_qty_ord": ("Qty Ordered", "Qty Dipesan"),
    "col_sod_qty_all": ("Qty Allocated", "Qty Dialokasikan"),
    "col_sod_qty_pick": ("Qty Picked", "Qty Dipick"),
    "col_sod_qty_ship": ("Qty Shipped", "Qty Dikirim"),
    "col_sod_qty_inv": ("Qty Invoiced", "Qty Ditagih"),
    "col_sod_list_pr": ("List Price", "Harga List"),
    "col_sod_price": ("Net Price", "Harga Net"),
    "col_sod_disc_pct": ("Disc %", "Diskon %"),
    "col_sod_due_date": ("Due Date", "Jatuh Tempo"),
    "col_sod_req_date": ("Req. Date", "Tanggal Permintaan"),

    # ── Delivery Orders (tr_hist) ──────────────────────────────
    "col_tr_nbr": ("Order No", "Nomor Order"),
    "col_tr_line": ("Line", "Baris"),
    "col_tr_type": ("Type", "Tipe"),
    "col_tr_part": ("Part", "Part"),
    "col_tr_site": ("Site", "Site"),
    "col_tr_loc": ("Location", "Lokasi"),
    "col_tr_lot": ("Lot", "Lot"),
    "col_tr_qty_loc": ("Qty", "Qty"),
    "col_tr_um": ("UM", "Satuan"),
    "col_tr_effdate": ("Effective Date", "Tanggal Efektif"),
    "col_tr_ship_date": ("Ship Date", "Tanggal Kirim"),

    # ── Invoices (ih_hist / idh_hist) ──────────────────────────
    "col_ih_inv_nbr": ("Invoice No", "Nomor Invoice"),
    "col_ih_nbr": ("SO Number", "Nomor SO"),
    "col_ih_cust": ("Customer", "Pelanggan"),
    "col_ih_bill": ("Bill-To", "Bill-To"),
    "col_ih_site": ("Site", "Site"),
    "col_ih_inv_date": ("Invoice Date", "Tanggal Invoice"),
    "col_ih_due_date": ("Due Date", "Jatuh Tempo"),
    "col_ih_curr": ("Curr", "Mata Uang"),
    "col_ih_invoicetotal": ("Invoice Total", "Total Invoice"),
    "col_idh_line": ("Line", "Baris"),
    "col_idh_part": ("Part (QAD SKU)", "Part (SKU QAD)"),
    "col_idh_site": ("Site", "Site"),
    "col_idh_um": ("UM", "Satuan"),
    "col_idh_qty_ord": ("Qty Ordered", "Qty Dipesan"),
    "col_idh_qty_ship": ("Qty Shipped", "Qty Dikirim"),
    "col_idh_qty_inv": ("Qty Invoiced", "Qty Ditagih"),
    "col_idh_list_pr": ("List Price", "Harga List"),
    "col_idh_price": ("Net Price", "Harga Net"),
    "col_idh_disc_pct": ("Disc %", "Diskon %"),
    "col_idh_due_date": ("Due Date", "Jatuh Tempo"),

    # ── Work Orders (wo_mstr / wod_det) ────────────────────────
    "col_wo_nbr": ("WO Number", "Nomor WO"),
    "col_wo_lot": ("WO ID (Lot)", "ID WO (Lot)"),
    "col_wo_part": ("Item", "Item"),
    "col_wo_site": ("Site", "Site"),
    "col_wo_status": ("Status", "Status"),
    "col_wo_qty_ord": ("Qty Ordered", "Qty Dipesan"),
    "col_wo_qty_comp": ("Qty Completed", "Qty Selesai"),
    "col_wo_qty_rjct": ("Qty Rejected", "Qty Ditolak"),
    "col_wo_ord_date": ("Order Date", "Tanggal Order"),
    "col_wo_rel_date": ("Release Date", "Tanggal Rilis"),
    "col_wo_due_date": ("Due Date", "Jatuh Tempo"),
    "col_wod_op": ("Op", "Op"),
    "col_wod_part": ("Component Part", "Part Komponen"),
    "col_wod_site": ("Site", "Site"),
    "col_wod_loc": ("Location", "Lokasi"),
    "col_wod_lot": ("Lot", "Lot"),
    "col_wod_bom_qty": ("BOM Qty", "Qty BOM"),
    "col_wod_qty_req": ("Qty Required", "Qty Dibutuhkan"),
    "col_wod_qty_all": ("Qty Allocated", "Qty Dialokasikan"),
    "col_wod_qty_pick": ("Qty Picked", "Qty Dipick"),
    "col_wod_qty_iss": ("Qty Issued", "Qty Dikeluarkan"),
    "col_wod_qty_ret": ("Qty Returned", "Qty Dikembalikan"),
    "col_wod_iss_date": ("Issue Date", "Tanggal Keluar"),
}

MANUFACTURING_MODULE_INITIAL = "Mfg"
MANUFACTURING_MODULE_NAME = "Manufacturing Module"
ACCESS_ROLE_NAMES = ("Administration", "System Administrator", "SysAdmin")

PARENT_MENU = ("SC-QSD", "Sales & Distribution", "QSD", "fas fa-truck-loading", None, 10)
CHILD_MENUS = (
    ("SC-QSD-SO", "Sales Orders", "SO", "fas fa-file-signature", "/supplychain/manufacturing/qad/sales-orders/", 1),
    ("SC-QSD-DO", "Delivery Orders", "DO", "fas fa-truck", "/supplychain/manufacturing/qad/delivery-orders/", 2),
    ("SC-QSD-INV", "Invoices", "INV", "fas fa-file-invoice-dollar", "/supplychain/manufacturing/qad/invoices/", 3),
    ("SC-QSD-WO", "Work Orders", "WO", "fas fa-tools", "/supplychain/manufacturing/qad/work-orders/", 4),
)


def _seed_translations(apps):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module, _ = TranslationModule.objects.get_or_create(
        code=TRANSLATION_MODULE_CODE,
        defaults={
            "name": TRANSLATION_MODULE_NAME,
            "description": TRANSLATION_MODULE_DESC,
            "status": 1,
        },
    )

    for key_code, (en_val, id_val) in TRANSLATION_KEYS.items():
        trans_key, _ = TranslationKey.objects.get_or_create(
            module=module,
            key=key_code,
            defaults={
                "name": key_code.replace("_", " ").title(),
                "default_value": en_val,
                "status": 1,
            },
        )
        Translation.objects.get_or_create(
            translation_key=trans_key,
            language="en",
            defaults={"value": en_val, "status": 1},
        )
        Translation.objects.get_or_create(
            translation_key=trans_key,
            language="id",
            defaults={"value": id_val, "status": 1},
        )


def _supply_chain_app(ApplicationList):
    return (
        ApplicationList.objects.filter(code__iexact="SC").first()
        or ApplicationList.objects.filter(name__icontains="Supply Chain").first()
        or ApplicationList.objects.filter(shortname__icontains="Supply Chain").first()
    )


def _manufacturing_module(ModuleList, app):
    module = (
        ModuleList.objects.filter(application=app, code__iexact=f"{app.code}-{MANUFACTURING_MODULE_INITIAL}").first()
        or ModuleList.objects.filter(application=app, name__icontains="Manufactur").first()
    )
    if module is None:
        module = ModuleList.objects.create(
            application=app,
            name=MANUFACTURING_MODULE_NAME,
            shortname="Manufacturing",
            initial=MANUFACTURING_MODULE_INITIAL,
            code=f"{app.code}-{MANUFACTURING_MODULE_INITIAL}",
            description=f"{MANUFACTURING_MODULE_NAME} in {app.name}",
            icon="fas fa-industry",
            status=1,
        )
    return module


def _upsert_menu(MenuItem, spec, app, module, parent):
    code, name, initial, icon, url, order = spec
    menu, _created = MenuItem.objects.update_or_create(
        code=code,
        defaults={
            "name": name,
            "shortname": name,
            "initial": initial,
            "application": app,
            "module": module,
            "parent": parent,
            "icon": icon,
            "url": url,
            "order": order,
            "status": 1,
            "deleted": False,
        },
    )
    return menu


def _seed_menu_and_access(apps):
    ApplicationList = apps.get_model("cms", "ApplicationList")
    ModuleList = apps.get_model("cms", "ModuleList")
    MenuItem = apps.get_model("cms", "MenuItem")
    Role = apps.get_model("base", "Role")
    CMSPermission = apps.get_model("base", "CMSPermission")

    app = _supply_chain_app(ApplicationList)
    if not app:
        return
    module = _manufacturing_module(ModuleList, app)

    parent = _upsert_menu(MenuItem, PARENT_MENU, app, module, None)
    menus = [parent] + [_upsert_menu(MenuItem, spec, app, module, parent) for spec in CHILD_MENUS]

    role_filter = Q()
    for role_name in ACCESS_ROLE_NAMES:
        role_filter |= Q(name__iexact=role_name) | Q(shortname__iexact=role_name)
    roles = Role.objects.filter(role_filter, deleted=False)
    for role in roles:
        if CMSPermission.objects.filter(
            role=role, apps_state="allow_all", mods_state="allow_all", menu_state="allow_all",
        ).exists():
            continue
        permission = CMSPermission.objects.filter(
            role=role, apps_state="allow", mods_state="allow", menu_state="allow", status=1,
        ).first()
        if permission is None:
            permission = CMSPermission.objects.create(
                role=role,
                apps_state="allow",
                mods_state="allow",
                menu_state="allow",
                status=1,
                name=f"{role.name} Access",
            )
        permission.application.add(app)
        permission.module.add(module)
        permission.menu.add(*menus)


def seed_translations_and_menu(apps, schema_editor):
    _seed_translations(apps)
    _seed_menu_and_access(apps)


def remove_translations_and_menu(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    MenuItem = apps.get_model("cms", "MenuItem")

    TranslationModule.objects.filter(code=TRANSLATION_MODULE_CODE).delete()
    MenuItem.objects.filter(code__in=[spec[0] for spec in CHILD_MENUS]).delete()
    MenuItem.objects.filter(code=PARENT_MENU[0]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("supplychain", "0105_manufacturingitem_source_file"),
        ("cms", "0031_user_access_direct_link"),
        ("base", "0123_seed_console_data_access_label"),
    ]

    operations = [
        migrations.RunPython(seed_translations_and_menu, remove_translations_and_menu),
    ]
