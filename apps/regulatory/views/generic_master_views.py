import csv
from openpyxl import Workbook

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import render

from apps.base.models.system_log_models import LogAction
from apps.base.services.system_log_service import SystemLogService
from apps.regulatory.models import (
    CommercialStatus,
    DosageForm,
    DrugSubstance,
    MAHolder,
    ManufacturingSite,
    PackSize,
    ProductBrand,
    ProductManufacturer,
    ProductType,
    RegulatoryStatus,
    RouteOfAdministration,
    ShelfLife,
    StorageCondition,
    Strength,
    Substance,
    Supplier,
)

PAGE_SIZE_OPTIONS = [10, 25, 50, 100]
DEFAULT_PAGE_SIZE = 10


ENTITY_REGISTRY = {
    "brands": {
        "model": ProductBrand,
        "title": "Product Brands",
        "singular": "Product Brand",
        "search_fields": ["name"],
        "columns": [("name", "Brand Name"), ("status", "Status")],
        "select_related": [],
    },
    "drug-substances": {
        "model": DrugSubstance,
        "title": "Drug Substances",
        "singular": "Drug Substance",
        "search_fields": ["name", "substance__name", "supplier__name"],
        "columns": [
            ("name", "Drug Substance"),
            ("substance.name", "Substance"),
            ("supplier.name", "Supplier"),
            ("status", "Status"),
        ],
        "select_related": ["substance", "supplier"],
    },
    "suppliers": {
        "model": Supplier,
        "title": "Suppliers",
        "singular": "Supplier",
        "search_fields": ["name", "company__name", "site__name"],
        "columns": [
            ("name", "Supplier"),
            ("company.name", "Company"),
            ("site.name", "Site"),
            ("status", "Status"),
        ],
        "select_related": ["company", "site"],
    },
    "manufacturers": {
        "model": ProductManufacturer,
        "title": "Drug Product Manufacturers",
        "singular": "Manufacturer",
        "search_fields": ["company__name", "site__name"],
        "columns": [
            ("company.name", "Company"),
            ("site.name", "Manufacturing Site"),
            ("status", "Status"),
        ],
        "select_related": ["company", "site"],
    },
    "sites": {
        "model": ManufacturingSite,
        "title": "Manufacturing Sites",
        "singular": "Site",
        "search_fields": ["name", "shortname", "initial"],
        "columns": [
            ("name", "Site Name"),
            ("shortname", "Shortname"),
            ("initial", "Initial"),
            ("status", "Status"),
        ],
        "select_related": [],
    },
    "ma-holders": {
        "model": MAHolder,
        "title": "MA Holders",
        "singular": "MA Holder",
        "search_fields": ["name", "company__name"],
        "columns": [
            ("name", "Holder Name"),
            ("company.name", "Company"),
            ("status", "Status"),
        ],
        "select_related": ["company"],
    },
    "dosage-forms": {
        "model": DosageForm,
        "title": "Dosage Forms",
        "singular": "Dosage Form",
        "search_fields": ["name"],
        "columns": [("name", "Dosage Form"), ("status", "Status")],
        "select_related": [],
    },
    "product-types": {
        "model": ProductType,
        "title": "Product Types",
        "singular": "Product Type",
        "search_fields": ["name"],
        "columns": [("name", "Product Type"), ("status", "Status")],
        "select_related": [],
    },
    "routes": {
        "model": RouteOfAdministration,
        "title": "Routes of Administration",
        "singular": "Route",
        "search_fields": ["name"],
        "columns": [("name", "Route of Administration"), ("status", "Status")],
        "select_related": [],
    },
    "strengths": {
        "model": Strength,
        "title": "Strengths",
        "singular": "Strength",
        "search_fields": ["name"],
        "columns": [("name", "Strength"), ("status", "Status")],
        "select_related": [],
    },
    "pack-sizes": {
        "model": PackSize,
        "title": "Pack Sizes",
        "singular": "Pack Size",
        "search_fields": ["name"],
        "columns": [("name", "Pack Size"), ("status", "Status")],
        "select_related": [],
    },
    "shelf-lives": {
        "model": ShelfLife,
        "title": "Shelf Lives",
        "singular": "Shelf Life",
        "search_fields": ["name"],
        "columns": [("name", "Shelf Life"), ("status", "Status")],
        "select_related": [],
    },
    "storage-conditions": {
        "model": StorageCondition,
        "title": "Storage Conditions",
        "singular": "Storage Condition",
        "search_fields": ["name"],
        "columns": [("name", "Storage Condition"), ("status", "Status")],
        "select_related": [],
    },
    "substances": {
        "model": Substance,
        "title": "Substances",
        "singular": "Substance",
        "search_fields": ["name"],
        "columns": [("name", "Substance"), ("status", "Status")],
        "select_related": [],
    },
    "commercial-statuses": {
        "model": CommercialStatus,
        "title": "Commercial Statuses",
        "singular": "Commercial Status",
        "search_fields": ["name"],
        "columns": [("name", "Commercial Status"), ("status", "Status")],
        "select_related": [],
    },
    "regulatory-statuses": {
        "model": RegulatoryStatus,
        "title": "Regulatory Statuses",
        "singular": "Regulatory Status",
        "search_fields": ["name"],
        "columns": [("name", "Regulatory Status"), ("status", "Status")],
        "select_related": [],
    },
}


def _get_entity_cfg(entity_key):
    if entity_key not in ENTITY_REGISTRY:
        raise Http404(f"Entity '{entity_key}' not found.")
    return ENTITY_REGISTRY[entity_key]


def _resolve_attr(obj, attr_path):
    parts = attr_path.split(".")
    val = obj
    for part in parts:
        if val is None:
            return "-"
        val = getattr(val, part, None)
    if val is None:
        return "-"
    if isinstance(val, bool):
        return "Yes" if val else "No"
    return str(val)


def _filtered_entity_qs(cfg, request):
    model = cfg["model"]
    qs = model.objects.filter(deleted=False)
    if cfg["select_related"]:
        qs = qs.select_related(*cfg["select_related"])
    qs = qs.order_by("name" if hasattr(model, "name") else "-id")

    query = request.GET.get("q", "").strip()
    if query:
        q_obj = Q()
        for field in cfg["search_fields"]:
            q_obj |= Q(**{f"{field}__icontains": query})
        qs = qs.filter(q_obj)

    selected_status = request.GET.get("status")
    if selected_status:
        if selected_status.isdigit():
            qs = qs.filter(status=int(selected_status))
        elif selected_status.lower() == "active":
            qs = qs.filter(status=1)
        elif selected_status.lower() == "inactive":
            qs = qs.filter(status=2)

    return qs, query, selected_status


def _generic_master_list(request, entity_key):
    cfg = _get_entity_cfg(entity_key)
    qs, query, selected_status = _filtered_entity_qs(cfg, request)

    raw_page_size = request.GET.get("page_size", DEFAULT_PAGE_SIZE)
    try:
        page_size = int(raw_page_size)
        if page_size not in PAGE_SIZE_OPTIONS:
            page_size = DEFAULT_PAGE_SIZE
    except (TypeError, ValueError):
        page_size = DEFAULT_PAGE_SIZE

    paginator = Paginator(qs, page_size)
    page_obj = paginator.get_page(request.GET.get("page", 1))
    elided_page_range = list(
        paginator.get_elided_page_range(page_obj.number, on_each_side=2, on_ends=1)
    )

    rows = []
    start_no = page_obj.start_index() if page_obj.has_other_pages() or page_obj.object_list else 1
    for i, item in enumerate(page_obj.object_list):
        row_vals = []
        for attr_path, _ in cfg["columns"]:
            if attr_path == "status":
                row_vals.append("Active" if item.status == 1 else "Inactive")
            else:
                row_vals.append(_resolve_attr(item, attr_path))
        rows.append(
            {
                "no": start_no + i,
                "pk": item.pk,
                "status": item.status,
                "values": row_vals,
            }
        )

    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="regulatory",
        feature=f"{cfg['title']} List",
        description=f"Accessed Regulatory Affairs {cfg['title']} master table view",
    )

    context = {
        "breadcrumbs": [
            {"name": "Regulatory Affairs", "url": "/regulatory/product-masters/"},
            {"name": cfg["title"], "url": request.path},
        ],
        "entity_key": entity_key,
        "title": cfg["title"],
        "singular": cfg["singular"],
        "columns": [col_label for _, col_label in cfg["columns"]],
        "rows": rows,
        "page_obj": page_obj,
        "paginator": paginator,
        "elided_page_range": elided_page_range,
        "query": query,
        "selected_status": selected_status,
        "page_size": page_size,
        "page_size_options": PAGE_SIZE_OPTIONS,
    }

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return render(request, "regulatory/generic_master_table.html", context)
    return render(request, "regulatory/generic_master_list.html", context)


# Individual view handlers
@login_required
def brand_list(request):
    return _generic_master_list(request, "brands")


@login_required
def drug_substance_list(request):
    return _generic_master_list(request, "drug-substances")


@login_required
def supplier_list(request):
    return _generic_master_list(request, "suppliers")


@login_required
def manufacturer_list(request):
    return _generic_master_list(request, "manufacturers")


@login_required
def site_list(request):
    return _generic_master_list(request, "sites")


@login_required
def ma_holder_list(request):
    return _generic_master_list(request, "ma-holders")


@login_required
def dosage_form_list(request):
    return _generic_master_list(request, "dosage-forms")


@login_required
def product_type_list(request):
    return _generic_master_list(request, "product-types")


@login_required
def route_list(request):
    return _generic_master_list(request, "routes")


@login_required
def strength_list(request):
    return _generic_master_list(request, "strengths")


@login_required
def pack_size_list(request):
    return _generic_master_list(request, "pack-sizes")


@login_required
def shelf_life_list(request):
    return _generic_master_list(request, "shelf-lives")


@login_required
def storage_condition_list(request):
    return _generic_master_list(request, "storage-conditions")


@login_required
def substance_list(request):
    return _generic_master_list(request, "substances")


@login_required
def commercial_status_list(request):
    return _generic_master_list(request, "commercial-statuses")


@login_required
def regulatory_status_list(request):
    return _generic_master_list(request, "regulatory-statuses")


@login_required
def generic_master_export_csv(request, entity):
    cfg = _get_entity_cfg(entity)
    qs, _, _ = _filtered_entity_qs(cfg, request)

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="regulatory_{entity}.csv"'

    headers = ["No"] + [col_label for _, col_label in cfg["columns"]]
    writer = csv.writer(response)
    writer.writerow(headers)

    for idx, item in enumerate(qs.iterator(chunk_size=1000), start=1):
        row = [idx]
        for attr_path, _ in cfg["columns"]:
            if attr_path == "status":
                row.append("Active" if item.status == 1 else "Inactive")
            else:
                row.append(_resolve_attr(item, attr_path))
        writer.writerow(row)

    SystemLogService.log(
        request=request,
        action=LogAction.EXPORT,
        module="REGULATORY",
        feature=f"{cfg['title']} Export CSV",
        description=f"Exported Regulatory {cfg['title']} to CSV",
        log_type="DATA_CHANGE",
        metadata={"log_group": "DATA_CHANGE", "export_format": "CSV"},
    )
    return response


@login_required
def generic_master_export_excel(request, entity):
    cfg = _get_entity_cfg(entity)
    qs, _, _ = _filtered_entity_qs(cfg, request)

    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet(cfg["title"][:30])
    headers = ["No"] + [col_label for _, col_label in cfg["columns"]]
    sheet.append(headers)

    for idx, item in enumerate(qs.iterator(chunk_size=1000), start=1):
        row = [idx]
        for attr_path, _ in cfg["columns"]:
            if attr_path == "status":
                row.append("Active" if item.status == 1 else "Inactive")
            else:
                row.append(_resolve_attr(item, attr_path))
        sheet.append(row)

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = f'attachment; filename="regulatory_{entity}.xlsx"'
    workbook.save(response)

    SystemLogService.log(
        request=request,
        action=LogAction.EXPORT,
        module="REGULATORY",
        feature=f"{cfg['title']} Export Excel",
        description=f"Exported Regulatory {cfg['title']} to Excel",
        log_type="DATA_CHANGE",
        metadata={"log_group": "DATA_CHANGE", "export_format": "Excel"},
    )
    return response
