"""
qad_sd_service.py
QAD Sales & Distribution datasets (Supply Chain > Manufacturing): header
columns, header/detail relations, translations ('qad_sales_distribution'
module, keys col_<field> / title_<dataset> / detail_title_<dataset>) and value
formatting shared by the user pages (apps/supplychain/views/qad_sd_views.py)
and the Django admin (apps/supplychain/admin/qad_sales_distribution_admin.py).
"""

from datetime import date, datetime
from decimal import Decimal

from django.db import models
from django.utils import timezone
from django.utils.translation import get_language

from apps.base.utils.translation_utils import get_module_translations
from apps.supplychain.models.manufacturing_models import (
    DeliveryOrder,
    Invoice,
    SalesOrder,
    WorkOrder,
)

TRANSLATION_MODULE_CODE = "qad_sales_distribution"

NUMERIC_FIELD_TYPES = (models.DecimalField, models.IntegerField, models.BigIntegerField, models.FloatField)

SALES_ORDER_ITEM_COLUMNS = (
    ("sod_line", "Line"),
    ("sod_part", "Part (QAD SKU)"),
    ("sod_site", "Site"),
    ("sod_loc", "Location"),
    ("sod_um", "UM"),
    ("sod_qty_ord", "Qty Ordered"),
    ("sod_qty_all", "Qty Allocated"),
    ("sod_qty_pick", "Qty Picked"),
    ("sod_qty_ship", "Qty Shipped"),
    ("sod_qty_inv", "Qty Invoiced"),
    ("sod_list_pr", "List Price"),
    ("sod_price", "Net Price"),
    ("sod_disc_pct", "Disc %"),
    ("sod_due_date", "Due Date"),
    ("sod_req_date", "Req. Date"),
)

INVOICE_ITEM_COLUMNS = (
    ("idh_line", "Line"),
    ("idh_part", "Part (QAD SKU)"),
    ("idh_site", "Site"),
    ("idh_um", "UM"),
    ("idh_qty_ord", "Qty Ordered"),
    ("idh_qty_ship", "Qty Shipped"),
    ("idh_qty_inv", "Qty Invoiced"),
    ("idh_list_pr", "List Price"),
    ("idh_price", "Net Price"),
    ("idh_disc_pct", "Disc %"),
    ("idh_due_date", "Due Date"),
)

WORK_ORDER_COMPONENT_COLUMNS = (
    ("wod_op", "Op"),
    ("wod_part", "Component Part"),
    ("wod_site", "Site"),
    ("wod_loc", "Location"),
    ("wod_lot", "Lot"),
    ("wod_bom_qty", "BOM Qty"),
    ("wod_qty_req", "Qty Required"),
    ("wod_qty_all", "Qty Allocated"),
    ("wod_qty_pick", "Qty Picked"),
    ("wod_qty_iss", "Qty Issued"),
    ("wod_qty_ret", "Qty Returned"),
    ("wod_iss_date", "Issue Date"),
)

QAD_SD_DATASETS = {
    "sales-orders": {
        "access_key": "salesorder",
        "model": SalesOrder,
        "title": "QAD Sales Orders",
        "icon": "fas fa-file-signature",
        "columns": (
            ("so_nbr", "SO Number"),
            ("so_cust", "Customer"),
            ("so_bill", "Bill-To"),
            ("so_ship", "Ship-To"),
            ("so_site", "Site"),
            ("so_ord_date", "Order Date"),
            ("so_req_date", "Req. Date"),
            ("so_due_date", "Due Date"),
            ("so_curr", "Curr"),
            ("so_cr_terms", "Credit Terms"),
            ("destination", "Destination"),
            ("qad_uat", "Last Sync"),
        ),
        "default_order": ("-so_ord_date", "so_nbr"),
        "detail": {
            "related_name": "items",
            "columns": SALES_ORDER_ITEM_COLUMNS,
            "ordering": ("sod_line",),
            "title": "Sales Order Details (Line Items)",
            "ref_field": "so_nbr",
            "qad_tables": "sod_det / so_mstr",
        },
    },
    "delivery-orders": {
        "access_key": "deliveryorder",
        "model": DeliveryOrder,
        "title": "QAD Delivery Orders",
        "icon": "fas fa-truck",
        "columns": (
            ("tr_nbr", "Order No"),
            ("tr_line", "Line"),
            ("tr_type", "Type"),
            ("tr_part", "Part"),
            ("tr_site", "Site"),
            ("tr_loc", "Location"),
            ("tr_lot", "Lot"),
            ("tr_qty_loc", "Qty"),
            ("tr_um", "UM"),
            ("tr_effdate", "Effective Date"),
            ("tr_ship_date", "Ship Date"),
            ("destination", "Destination"),
            ("qad_uat", "Last Sync"),
        ),
        "default_order": ("-tr_effdate", "tr_nbr", "tr_line"),
        "detail": None,
    },
    "invoices": {
        "access_key": "invoice",
        "model": Invoice,
        "title": "QAD Invoices",
        "icon": "fas fa-file-invoice-dollar",
        "columns": (
            ("ih_inv_nbr", "Invoice No"),
            ("ih_nbr", "SO Number"),
            ("ih_cust", "Customer"),
            ("ih_bill", "Bill-To"),
            ("ih_site", "Site"),
            ("ih_inv_date", "Invoice Date"),
            ("ih_due_date", "Due Date"),
            ("ih_curr", "Curr"),
            ("ih_invoicetotal", "Invoice Total"),
            ("destination", "Destination"),
            ("qad_uat", "Last Sync"),
        ),
        "default_order": ("-ih_inv_date", "ih_inv_nbr"),
        "detail": {
            "related_name": "items",
            "columns": INVOICE_ITEM_COLUMNS,
            "ordering": ("idh_line",),
            "title": "Invoice Details (Line Items)",
            "ref_field": "ih_inv_nbr",
            "qad_tables": "idh_hist / ih_hist",
        },
    },
    "work-orders": {
        "access_key": "workorder",
        "model": WorkOrder,
        "title": "QAD Work Orders",
        "icon": "fas fa-tools",
        "columns": (
            ("wo_nbr", "WO Number"),
            ("wo_lot", "WO ID (Lot)"),
            ("wo_part", "Item"),
            ("wo_site", "Site"),
            ("wo_status", "Status"),
            ("wo_qty_ord", "Qty Ordered"),
            ("wo_qty_comp", "Qty Completed"),
            ("wo_qty_rjct", "Qty Rejected"),
            ("wo_ord_date", "Order Date"),
            ("wo_rel_date", "Release Date"),
            ("wo_due_date", "Due Date"),
            ("destination", "Destination"),
            ("qad_uat", "Last Sync"),
        ),
        "default_order": ("-wo_ord_date", "wo_nbr"),
        "detail": {
            "related_name": "components",
            "columns": WORK_ORDER_COMPONENT_COLUMNS,
            "ordering": ("wod_op", "wod_part"),
            "title": "Work Order Details (Components)",
            "ref_field": "wo_nbr",
            "qad_tables": "wod_det / wo_mstr",
        },
    },
}


def qad_sd_translations():
    return get_module_translations(TRANSLATION_MODULE_CODE, get_language())


def dataset_title(t, dataset):
    return t.get(f"title_{dataset.replace('-', '_')}", QAD_SD_DATASETS[dataset]["title"])


def column_label(t, field, default):
    return t.get(f"col_{field}", default)


def format_qad_value(value):
    if value is None or value == "":
        return "-"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return f"{int(value):,}"
        return format(value.normalize(), ",f")
    if isinstance(value, datetime):
        if timezone.is_aware(value):
            value = timezone.localtime(value)
        return value.strftime("%d %b %Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d %b %Y")
    return value


def is_numeric_field(model, field_name):
    return isinstance(model._meta.get_field(field_name), NUMERIC_FIELD_TYPES)


def field_value(obj, field_name):
    if field_name == "destination":
        return obj.get_destination_display() if obj.destination else None
    return getattr(obj, field_name)


def detail_lines_context(obj, dataset):
    """Template context for qad_sd/detail_lines.html (the expanded detail row)."""
    t = qad_sd_translations()
    detail = QAD_SD_DATASETS[dataset]["detail"]
    detail_model = obj._meta.get_field(detail["related_name"]).related_model
    numeric = {field: is_numeric_field(detail_model, field) for field, _label in detail["columns"]}
    lines = getattr(obj, detail["related_name"]).order_by(*detail["ordering"])
    return {
        "t": t,
        "title": t.get(f"detail_title_{dataset.replace('-', '_')}", detail["title"]),
        "reference": getattr(obj, detail["ref_field"]) or obj.pk,
        "columns": [
            {"label": column_label(t, field, label), "numeric": numeric[field]}
            for field, label in detail["columns"]
        ],
        "rows": [
            [
                {"value": format_qad_value(getattr(line, field)), "numeric": numeric[field]}
                for field, _label in detail["columns"]
            ]
            for line in lines
        ],
        "qad_tables": detail["qad_tables"],
        "destination": obj.get_destination_display() if obj.destination else "",
        "source_file": obj.source_file,
        "last_sync": format_qad_value(obj.qad_uat),
    }
