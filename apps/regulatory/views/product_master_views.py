import csv
from datetime import date
from openpyxl import Workbook

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from urllib.parse import unquote
from django.utils.text import capfirst

from apps.base.models.location_models import Country
from apps.base.models.system_log_models import LogAction
from apps.base.services.system_log_service import SystemLogService
from apps.regulatory.models import (
    CommercialStatus,
    DosageForm,
    MAHolder,
    PackSize,
    Product,
    ProductBrand,
    ProductManufacturer,
    ProductMaster,
    ProductType,
    RegulatoryStatus,
    Strength,
)

PAGE_SIZE_OPTIONS = [10, 25, 50, 100]
DEFAULT_PAGE_SIZE = 10

EXPORT_HEADERS = [
    "No",
    "Brand Name",
    "Generic Name / Title",
    "Product ID",
    "Product Type",
    "Dosage Form",
    "Strength",
    "Pack Size",
    "License No. (NIE)",
    "Regulatory Status",
    "Commercial Status",
    "MA Holder",
    "Manufacturer",
    "Manufacturing Site",
    "License Validity",
    "Initial Approval Date",
    "Current Approval Date",
    "Storage Condition",
    "Shelf Life",
    "Active Substances",
    "Status",
]


def _ra_breadcrumbs(request, active_title="Product Master"):
    return [
        {"name": "Regulatory Affairs", "url": "/regulatory/product-masters/"},
        {"name": active_title, "url": request.path},
    ]


def _page_size(request, options=PAGE_SIZE_OPTIONS):
    raw = request.GET.get("page_size", DEFAULT_PAGE_SIZE)
    try:
        size = int(raw)
        return size if size in options else DEFAULT_PAGE_SIZE
    except (TypeError, ValueError):
        return DEFAULT_PAGE_SIZE


def _filtered_product_masters(request):
    qs = (
        ProductMaster.objects.filter(deleted=False)
        .select_related(
            "product",
            "product__product_name",
            "product__product_type",
            "product__dosage_form",
            "product__route_of_administration",
            "product__commercial_status",
            "product__country",
            "pack_size",
            "strength",
            "drug_product_manufacturer",
            "drug_product_manufacturer__company",
            "drug_product_manufacturer__site",
            "registration",
            "registration__regulatory_status",
            "registration__ma_holder",
            "registration__ma_holder__company",
            "storage_condition",
            "shelf_life",
        )
        .prefetch_related(
            "drug_substance_links__drug_substance__substance",
            "drug_substance_links__drug_substance__supplier",
        )
        .order_by("-id")
    )

    query = request.GET.get("q", "").strip()
    if query:
        qs = qs.filter(
            Q(name__icontains=query)
            | Q(product__product_name__name__icontains=query)
            | Q(product__name__icontains=query)
            | Q(product__product_id__icontains=query)
            | Q(registration__license_no__icontains=query)
            | Q(drug_product_manufacturer__company__name__icontains=query)
            | Q(drug_product_manufacturer__site__name__icontains=query)
            | Q(strength__name__icontains=query)
            | Q(pack_size__name__icontains=query)
        )

    selected_brands = request.GET.getlist("brand")
    if selected_brands:
        qs = qs.filter(product__product_name__name__in=selected_brands)

    selected_product_types = request.GET.getlist("product_type")
    if selected_product_types:
        qs = qs.filter(product__product_type__name__in=selected_product_types)

    selected_dosage_forms = request.GET.getlist("dosage_form")
    if selected_dosage_forms:
        qs = qs.filter(product__dosage_form__name__in=selected_dosage_forms)

    selected_commercial_statuses = request.GET.getlist("commercial_status")
    if selected_commercial_statuses:
        qs = qs.filter(product__commercial_status__name__in=selected_commercial_statuses)

    selected_regulatory_statuses = request.GET.getlist("regulatory_status")
    if selected_regulatory_statuses:
        qs = qs.filter(registration__regulatory_status__name__in=selected_regulatory_statuses)

    selected_statuses = request.GET.getlist("status")
    if selected_statuses:
        status_ints = []
        for s in selected_statuses:
            if s.isdigit():
                status_ints.append(int(s))
            elif s.lower() == "active":
                status_ints.append(1)
            elif s.lower() == "inactive":
                status_ints.append(2)
        if status_ints:
            qs = qs.filter(status__in=status_ints)

    return (
        qs,
        query,
        selected_brands,
        selected_product_types,
        selected_dosage_forms,
        selected_commercial_statuses,
        selected_regulatory_statuses,
        selected_statuses,
    )


def _product_master_filter_options(request):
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
    regulatory_statuses = list(
        RegulatoryStatus.objects.filter(deleted=False, status=1)
        .values_list("name", flat=True)
        .order_by("name")
        .distinct()
    )
    return brands, product_types, dosage_forms, commercial_statuses, regulatory_statuses


def _paginate_product_masters(request):
    (
        qs,
        query,
        selected_brands,
        selected_product_types,
        selected_dosage_forms,
        selected_commercial_statuses,
        selected_regulatory_statuses,
        selected_statuses,
    ) = _filtered_product_masters(request)

    page_size = _page_size(request)
    paginator = Paginator(qs, page_size)
    page_obj = paginator.get_page(request.GET.get("page", 1))
    elided_page_range = list(
        paginator.get_elided_page_range(page_obj.number, on_each_side=2, on_ends=1)
    )

    return (
        page_obj,
        paginator,
        elided_page_range,
        query,
        selected_brands,
        selected_product_types,
        selected_dosage_forms,
        selected_commercial_statuses,
        selected_regulatory_statuses,
        selected_statuses,
        page_size,
    )


def _product_master_context(request):
    (
        page_obj,
        paginator,
        elided_page_range,
        query,
        selected_brands,
        selected_product_types,
        selected_dosage_forms,
        selected_commercial_statuses,
        selected_regulatory_statuses,
        selected_statuses,
        page_size,
    ) = _paginate_product_masters(request)

    (
        brands,
        product_types,
        dosage_forms,
        commercial_statuses,
        regulatory_statuses,
    ) = _product_master_filter_options(request)

    selected_filter_count = (
        len(selected_brands)
        + len(selected_product_types)
        + len(selected_dosage_forms)
        + len(selected_commercial_statuses)
        + len(selected_regulatory_statuses)
        + len(selected_statuses)
    )

    return {
        "breadcrumbs": _ra_breadcrumbs(request, "Product Master"),
        "title": "Product Master",
        "product_masters": page_obj.object_list,
        "page_obj": page_obj,
        "paginator": paginator,
        "elided_page_range": elided_page_range,
        "query": query,
        "brands": brands,
        "product_types": product_types,
        "dosage_forms": dosage_forms,
        "commercial_statuses": commercial_statuses,
        "regulatory_statuses": regulatory_statuses,
        "selected_brands": selected_brands,
        "selected_product_types": selected_product_types,
        "selected_dosage_forms": selected_dosage_forms,
        "selected_commercial_statuses": selected_commercial_statuses,
        "selected_regulatory_statuses": selected_regulatory_statuses,
        "selected_statuses": selected_statuses,
        "selected_filter_count": selected_filter_count,
        "page_size": page_size,
        "page_size_options": PAGE_SIZE_OPTIONS,
    }


@login_required
def product_master_list(request):
    context = _product_master_context(request)

    # Audit system log
    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="regulatory",
        feature="Product Master List",
        description="Accessed Regulatory Affairs Product Master list table view",
    )

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return render(request, "regulatory/product_master_table.html", context)
    return render(request, "regulatory/product_master_list.html", context)


@login_required
def product_master_filter_options(request):
    (
        brands,
        product_types,
        dosage_forms,
        commercial_statuses,
        regulatory_statuses,
    ) = _product_master_filter_options(request)
    return JsonResponse(
        {
            "brands": brands,
            "product_types": product_types,
            "dosage_forms": dosage_forms,
            "commercial_statuses": commercial_statuses,
            "regulatory_statuses": regulatory_statuses,
        }
    )


@login_required
def product_master_suggest(request):
    qs, query, *_ = _filtered_product_masters(request)
    suggestions = []
    if query:
        seen = set()
        for item in qs[:30]:
            brand = item.product.product_name.name if item.product and item.product.product_name else ""
            license_no = item.registration.license_no if item.registration else ""
            display = f"{brand} ({license_no})" if brand and license_no else (brand or item.name)
            if display and display not in seen:
                seen.add(display)
                suggestions.append(display)
            if len(suggestions) >= 10:
                break
    return JsonResponse({"suggestions": suggestions})


@login_required
def product_master_detail(request, pk):
    pm = get_object_or_404(
        ProductMaster.objects.filter(deleted=False)
        .select_related(
            "product",
            "product__product_name",
            "product__product_type",
            "product__dosage_form",
            "product__route_of_administration",
            "product__commercial_status",
            "product__country",
            "pack_size",
            "strength",
            "drug_product_manufacturer",
            "drug_product_manufacturer__company",
            "drug_product_manufacturer__site",
            "registration",
            "registration__regulatory_status",
            "registration__ma_holder",
            "registration__ma_holder__company",
            "storage_condition",
            "shelf_life",
        )
        .prefetch_related(
            "drug_substance_links__drug_substance__substance",
            "drug_substance_links__drug_substance__supplier",
        ),
        pk=pk,
    )

    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="regulatory",
        feature="Product Master Detail",
        obj=pm,
        description=f"Viewed details for Product Master #{pm.pk} ({pm.name})",
    )

    context = {
        "pm": pm,
        "product": pm.product,
        "registration": pm.registration,
        "manufacturer": pm.drug_product_manufacturer,
        "drug_substances": [
            link.drug_substance
            for link in pm.drug_substance_links.filter(deleted=False)
            if link.drug_substance
        ],
    }

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return render(request, "regulatory/product_master_detail_modal.html", context)
    return render(request, "regulatory/product_master_detail.html", context)


def _export_product_master_rows(request):
    qs, *_ = _filtered_product_masters(request)
    for idx, item in enumerate(qs.iterator(chunk_size=1000), start=1):
        product = item.product
        brand_name = product.product_name.name if product and product.product_name else "-"
        product_id = (product.product_id or "-") if product else "-"
        product_type = product.product_type.name if product and product.product_type else "-"
        dosage_form = product.dosage_form.name if product and product.dosage_form else "-"
        strength = item.strength.name if item.strength else "-"
        pack_size = item.pack_size.name if item.pack_size else "-"

        reg = item.registration
        license_no = (reg.license_no or "-") if reg else "-"
        reg_status = reg.regulatory_status.name if reg and reg.regulatory_status else "-"
        ma_holder = reg.ma_holder.name if reg and reg.ma_holder else "-"

        comm_status = product.commercial_status.name if product and product.commercial_status else "-"

        mfr = item.drug_product_manufacturer
        mfr_name = mfr.company.name if mfr and mfr.company else "-"
        site_name = mfr.site.name if mfr and mfr.site else "-"

        validity = item.license_validity.strftime("%Y-%m-%d") if item.license_validity else "-"
        init_date = item.initial_approval_date.strftime("%Y-%m-%d") if item.initial_approval_date else "-"
        curr_date = item.current_approval_date.strftime("%Y-%m-%d") if item.current_approval_date else "-"

        storage = item.storage_condition.name if item.storage_condition else "-"
        shelf = item.shelf_life.name if item.shelf_life else "-"

        substances = ", ".join(
            link.drug_substance.name
            for link in item.drug_substance_links.all()
            if link.drug_substance
        ) or "-"

        status_label = "Active" if item.status == 1 else "Inactive"

        yield [
            idx,
            brand_name,
            item.name,
            product_id,
            product_type,
            dosage_form,
            strength,
            pack_size,
            license_no,
            reg_status,
            comm_status,
            ma_holder,
            mfr_name,
            site_name,
            validity,
            init_date,
            curr_date,
            storage,
            shelf,
            substances,
            status_label,
        ]


@login_required
def product_master_export_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="regulatory_product_master.csv"'

    writer = csv.writer(response)
    writer.writerow(EXPORT_HEADERS)
    for row in _export_product_master_rows(request):
        writer.writerow(row)

    SystemLogService.log(
        request=request,
        action=LogAction.EXPORT,
        module="REGULATORY",
        feature="Product Master Export CSV",
        description="Exported Product Master data to CSV",
        log_type="DATA_CHANGE",
        metadata={"log_group": "DATA_CHANGE", "export_format": "CSV"},
    )
    return response


@login_required
def product_master_export_excel(request):
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Product Master")
    sheet.append(EXPORT_HEADERS)
    for row in _export_product_master_rows(request):
        sheet.append(row)

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="regulatory_product_master.xlsx"'
    workbook.save(response)

    SystemLogService.log(
        request=request,
        action=LogAction.EXPORT,
        module="REGULATORY",
        feature="Product Master Export Excel",
        description="Exported Product Master data to Excel",
        log_type="DATA_CHANGE",
        metadata={"log_group": "DATA_CHANGE", "export_format": "Excel"},
    )
    return response

