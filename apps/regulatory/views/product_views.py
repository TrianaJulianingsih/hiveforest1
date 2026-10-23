import csv
from openpyxl import Workbook

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render

from apps.base.models.system_log_models import LogAction
from apps.base.services.system_log_service import SystemLogService
from apps.regulatory.models import (
    CommercialStatus,
    DosageForm,
    Product,
    ProductBrand,
    ProductType,
)

PAGE_SIZE_OPTIONS = [10, 25, 50, 100]
DEFAULT_PAGE_SIZE = 10

EXPORT_HEADERS = [
    "No",
    "Brand Name",
    "Unique Name",
    "Product ID",
    "Country",
    "Product Group",
    "Product Type",
    "Dosage Form",
    "Commercial Status",
    "Status",
]


def _page_size(request, options=PAGE_SIZE_OPTIONS):
    raw = request.GET.get("page_size", DEFAULT_PAGE_SIZE)
    try:
        size = int(raw)
        return size if size in options else DEFAULT_PAGE_SIZE
    except (TypeError, ValueError):
        return DEFAULT_PAGE_SIZE


def _filtered_products(request):
    qs = (
        Product.objects.filter(deleted=False)
        .select_related(
            "product_name",
            "country",
            "business",
            "product_type",
            "dosage_form",
            "route_of_administration",
            "commercial_status",
            "manufacturing_item",
        )
        .order_by("-id")
    )

    query = request.GET.get("q", "").strip()
    if query:
        qs = qs.filter(
            Q(name__icontains=query)
            | Q(product_name__name__icontains=query)
            | Q(product_id__icontains=query)
            | Q(ra_code__icontains=query)
        )

    selected_brands = request.GET.getlist("brand")
    if selected_brands:
        qs = qs.filter(product_name__name__in=selected_brands)

    selected_types = request.GET.getlist("product_type")
    if selected_types:
        qs = qs.filter(product_type__name__in=selected_types)

    selected_dosage_forms = request.GET.getlist("dosage_form")
    if selected_dosage_forms:
        qs = qs.filter(dosage_form__name__in=selected_dosage_forms)

    selected_comm_statuses = request.GET.getlist("commercial_status")
    if selected_comm_statuses:
        qs = qs.filter(commercial_status__name__in=selected_comm_statuses)

    return qs, query, selected_brands, selected_types, selected_dosage_forms, selected_comm_statuses


@login_required
def product_list(request):
    (
        qs,
        query,
        selected_brands,
        selected_types,
        selected_dosage_forms,
        selected_comm_statuses,
    ) = _filtered_products(request)

    page_size = _page_size(request)
    paginator = Paginator(qs, page_size)
    page_obj = paginator.get_page(request.GET.get("page", 1))
    elided_page_range = list(
        paginator.get_elided_page_range(page_obj.number, on_each_side=2, on_ends=1)
    )

    brands = list(
        ProductBrand.objects.filter(deleted=False, status=1)
        .values_list("name", flat=True)
        .order_by("name")
        .distinct()
    )
    product_types = list(
        ProductType.objects.filter(deleted=False, status=1)
        .values_list("name", flat=True)
        .order_by("name")
        .distinct()
    )
    dosage_forms = list(
        DosageForm.objects.filter(deleted=False, status=1)
        .values_list("name", flat=True)
        .order_by("name")
        .distinct()
    )
    commercial_statuses = list(
        CommercialStatus.objects.filter(deleted=False, status=1)
        .values_list("name", flat=True)
        .order_by("name")
        .distinct()
    )

    selected_filter_count = (
        len(selected_brands)
        + len(selected_types)
        + len(selected_dosage_forms)
        + len(selected_comm_statuses)
    )

    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="regulatory",
        feature="Product List",
        description="Accessed Regulatory Affairs Products list table view",
    )

    context = {
        "breadcrumbs": [
            {"name": "Regulatory Affairs", "url": "/regulatory/product-masters/"},
            {"name": "Products", "url": request.path},
        ],
        "title": "Products",
        "products": page_obj.object_list,
        "page_obj": page_obj,
        "paginator": paginator,
        "elided_page_range": elided_page_range,
        "query": query,
        "brands": brands,
        "product_types": product_types,
        "dosage_forms": dosage_forms,
        "commercial_statuses": commercial_statuses,
        "selected_brands": selected_brands,
        "selected_types": selected_types,
        "selected_dosage_forms": selected_dosage_forms,
        "selected_comm_statuses": selected_comm_statuses,
        "selected_filter_count": selected_filter_count,
        "page_size": page_size,
        "page_size_options": PAGE_SIZE_OPTIONS,
    }

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return render(request, "regulatory/product_table.html", context)
    return render(request, "regulatory/product_list.html", context)


def _export_product_rows(request):
    qs, *_ = _filtered_products(request)
    for idx, p in enumerate(qs.iterator(chunk_size=1000), start=1):
        brand = p.product_name.name if p.product_name else "-"
        code = p.product_id or "-"
        country = p.country.name if p.country else "-"
        biz = p.business.name if p.business else "-"
        ptype = p.product_type.name if p.product_type else "-"
        df = p.dosage_form.name if p.dosage_form else "-"
        comm = p.commercial_status.name if p.commercial_status else "-"
        status = "Active" if p.status == 1 else "Inactive"
        yield [idx, brand, p.name, code, country, biz, ptype, df, comm, status]


@login_required
def product_export_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="regulatory_products.csv"'
    writer = csv.writer(response)
    writer.writerow(EXPORT_HEADERS)
    for row in _export_product_rows(request):
        writer.writerow(row)

    SystemLogService.log(
        request=request,
        action=LogAction.EXPORT,
        module="regulatory",
        feature="Product Export CSV",
        description="Exported Products data to CSV",
    )
    return response


@login_required
def product_export_excel(request):
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Products")
    sheet.append(EXPORT_HEADERS)
    for row in _export_product_rows(request):
        sheet.append(row)

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="regulatory_products.xlsx"'
    workbook.save(response)

    SystemLogService.log(
        request=request,
        action=LogAction.EXPORT,
        module="regulatory",
        feature="Product Export Excel",
        description="Exported Products data to Excel",
    )
    return response
