import csv
from openpyxl import Workbook

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render

from apps.base.models.location_models import Country
from apps.base.models.system_log_models import LogAction
from apps.base.services.system_log_service import SystemLogService
from apps.regulatory.models import MAHolder, Registration, RegulatoryStatus

PAGE_SIZE_OPTIONS = [10, 25, 50, 100]
DEFAULT_PAGE_SIZE = 10

EXPORT_HEADERS = [
    "No",
    "License No. (NIE)",
    "Country",
    "MA Holder",
    "Regulatory Status",
    "Approved Indication",
    "Status",
]


def _page_size(request, options=PAGE_SIZE_OPTIONS):
    raw = request.GET.get("page_size", DEFAULT_PAGE_SIZE)
    try:
        size = int(raw)
        return size if size in options else DEFAULT_PAGE_SIZE
    except (TypeError, ValueError):
        return DEFAULT_PAGE_SIZE


def _filtered_registrations(request):
    qs = (
        Registration.objects.filter(deleted=False)
        .select_related("country", "ma_holder", "ma_holder__company", "regulatory_status")
        .order_by("-id")
    )

    query = request.GET.get("q", "").strip()
    if query:
        qs = qs.filter(
            Q(license_no__icontains=query)
            | Q(approved_indication__icontains=query)
            | Q(ma_holder__name__icontains=query)
            | Q(ma_holder__company__name__icontains=query)
        )

    selected_reg_statuses = request.GET.getlist("regulatory_status")
    if selected_reg_statuses:
        qs = qs.filter(regulatory_status__name__in=selected_reg_statuses)

    selected_ma_holders = request.GET.getlist("ma_holder")
    if selected_ma_holders:
        qs = qs.filter(ma_holder__name__in=selected_ma_holders)

    selected_countries = request.GET.getlist("country")
    if selected_countries:
        qs = qs.filter(country__name__in=selected_countries)

    return qs, query, selected_reg_statuses, selected_ma_holders, selected_countries


@login_required
def registration_list(request):
    (
        qs,
        query,
        selected_reg_statuses,
        selected_ma_holders,
        selected_countries,
    ) = _filtered_registrations(request)

    page_size = _page_size(request)
    paginator = Paginator(qs, page_size)
    page_obj = paginator.get_page(request.GET.get("page", 1))
    elided_page_range = list(
        paginator.get_elided_page_range(page_obj.number, on_each_side=2, on_ends=1)
    )

    reg_statuses = list(
        RegulatoryStatus.objects.filter(deleted=False, status=1)
        .values_list("name", flat=True)
        .order_by("name")
        .distinct()
    )
    ma_holders = list(
        MAHolder.objects.filter(deleted=False, status=1)
        .values_list("name", flat=True)
        .order_by("name")
        .distinct()
    )
    countries = list(
        Country.objects.filter(deleted=False, status=1)
        .values_list("name", flat=True)
        .order_by("name")
        .distinct()
    )

    selected_filter_count = (
        len(selected_reg_statuses) + len(selected_ma_holders) + len(selected_countries)
    )

    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="regulatory",
        feature="Registration List",
        description="Accessed Regulatory Affairs Registrations list table view",
    )

    context = {
        "breadcrumbs": [
            {"name": "Regulatory Affairs", "url": "/regulatory/product-masters/"},
            {"name": "Registrations", "url": request.path},
        ],
        "title": "Registrations",
        "registrations": page_obj.object_list,
        "page_obj": page_obj,
        "paginator": paginator,
        "elided_page_range": elided_page_range,
        "query": query,
        "reg_statuses": reg_statuses,
        "ma_holders": ma_holders,
        "countries": countries,
        "selected_reg_statuses": selected_reg_statuses,
        "selected_ma_holders": selected_ma_holders,
        "selected_countries": selected_countries,
        "selected_filter_count": selected_filter_count,
        "page_size": page_size,
        "page_size_options": PAGE_SIZE_OPTIONS,
    }

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return render(request, "regulatory/registration_table.html", context)
    return render(request, "regulatory/registration_list.html", context)


def _export_registration_rows(request):
    qs, *_ = _filtered_registrations(request)
    for idx, r in enumerate(qs.iterator(chunk_size=1000), start=1):
        lic = r.license_no or "-"
        country = r.country.name if r.country else "-"
        mah = r.ma_holder.name if r.ma_holder else "-"
        stat = r.regulatory_status.name if r.regulatory_status else "-"
        ind = r.approved_indication or "-"
        status = "Active" if r.status == 1 else "Inactive"
        yield [idx, lic, country, mah, stat, ind, status]


@login_required
def registration_export_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="regulatory_registrations.csv"'
    writer = csv.writer(response)
    writer.writerow(EXPORT_HEADERS)
    for row in _export_registration_rows(request):
        writer.writerow(row)

    SystemLogService.log(
        request=request,
        action=LogAction.EXPORT,
        module="regulatory",
        feature="Registration Export CSV",
        description="Exported Registrations data to CSV",
    )
    return response


@login_required
def registration_export_excel(request):
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Registrations")
    sheet.append(EXPORT_HEADERS)
    for row in _export_registration_rows(request):
        sheet.append(row)

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="regulatory_registrations.xlsx"'
    workbook.save(response)

    SystemLogService.log(
        request=request,
        action=LogAction.EXPORT,
        module="regulatory",
        feature="Registration Export Excel",
        description="Exported Registrations data to Excel",
    )
    return response
