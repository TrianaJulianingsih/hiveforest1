import calendar
import csv
from datetime import date
from urllib.parse import unquote

from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Count, Max, Q, Sum
from django.db.models.functions import ExtractMonth, ExtractYear
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.text import capfirst
from django.utils.translation import get_language
from openpyxl import Workbook

from apps.base.models import Province
from apps.base.utils.translation_utils import get_module_translations
from apps.crm.models import (
    Doctor,
    DoctorEducation,
    DoctorPlace,
    DoctorSpeciality,
    Hospital,
)
from apps.sales.models.product_models import Product, ProductGroup, ProductSubgroup
from apps.sales.models.sales_models import SellingOut
from apps.sales.models.sales_rollup_models import SalesMonthlyRollup
from apps.sales.utils.business_scope_utils import business_choices, get_allowed_business_ids

EXPORT_HEADERS = [
    "No", "Name", "Status", "License", "Start Year", "Start Month",
    "Education", "Place of Practice",
]

HOSPITAL_EXPORT_HEADERS = ["No", "Name", "Type", "Class", "Regency", "Province"]

HOSPITAL_SALES_EXPORT_HEADERS = [
    "No", "Product", "Code", "Business Unit", "Group", "Subgroup", "Last Sale",
    "Quantity", "Quantity Growth %",
    "Gross Value", "Gross Value Growth %",
    "Discount Value", "Discount Value Growth %",
    "Discount Rate %",
    "Net Value", "Net Value Growth %",
    "HJP Value", "HJP Value Growth %",
]

PAGE_SIZE_OPTIONS = [10, 25, 50, 100, 500, 1000]
DEFAULT_PAGE_SIZE = 10

# Hospital List has ~3k rows (vs. Doctor List's ~280k), so an "all" option here is
# safe to actually render - it would not be for the Doctor List/Analytics tables.
HOSPITAL_PAGE_SIZE_OPTIONS = [10, 25, 50, 100, 500, "all"]


def _crm_breadcrumbs(request):
    # "dashboard" is just a URL namespace prefix for these views, not a real
    # page - skip it so the breadcrumb goes Crm > Hcp instead of
    # Crm > Dashboard > Hcp.
    segments = [s for s in request.path.strip("/").split("/") if s != "dashboard"]
    crumbs = []
    url = ""
    for segment in segments:
        if segment.isdigit():
            continue
        url += f"/{segment}"
        crumbs.append({"name": capfirst(unquote(segment.replace("-", " "))), "url": url})
    return crumbs


def _filter_options(request):
    # Cascading facets: each facet's option list is scoped by the OTHER facet's
    # current selection (but never its own), so picking a Specialization narrows
    # the Province list to provinces that actually have doctors with it, and
    # vice versa - rather than always showing every value regardless of context.
    selected_specialities = request.GET.getlist("specialization")
    selected_provinces = request.GET.getlist("province")

    specialities_qs = DoctorSpeciality.objects.exclude(speciality_desc="")
    if selected_provinces:
        specialities_qs = specialities_qs.filter(doctor__doctorplace__province__name__in=selected_provinces)
    specialities = list(
        specialities_qs.values_list("speciality_desc", flat=True).distinct().order_by("speciality_desc")
    )

    provinces_qs = Province.objects.all()
    if selected_specialities:
        provinces_qs = provinces_qs.filter(
            doctorplace__doctor__doctorspeciality__speciality_desc__in=selected_specialities
        )
    provinces = list(provinces_qs.values_list("name", flat=True).distinct().order_by("name"))

    return specialities, provinces


def _chart_filter_options():
    places = list(
        DoctorPlace.objects.exclude(place_desc="")
        .values_list("place_desc", flat=True)
        .distinct()
        .order_by("place_desc")
    )
    education = list(
        DoctorEducation.objects.exclude(institution__isnull=True)
        .exclude(institution="")
        .values_list("institution", flat=True)
        .distinct()
        .order_by("institution")
    )
    return places, education


def _filtered_doctors(request, include_search=True, search_lookup="icontains"):
    doctors = Doctor.nondeleted_objects.order_by("name")

    query = request.GET.get("q", "").strip()
    if include_search and query:
        doctors = doctors.filter(**{f"name__{search_lookup}": query})

    selected_specialities = request.GET.getlist("specialization")
    if selected_specialities:
        doctors = doctors.filter(doctorspeciality__speciality_desc__in=selected_specialities)

    selected_provinces = request.GET.getlist("province")
    if selected_provinces:
        doctors = doctors.filter(doctorplace__province__name__in=selected_provinces)

    if selected_specialities or selected_provinces:
        doctors = doctors.distinct()

    return doctors, query, selected_specialities, selected_provinces


def _page_size(request, options=PAGE_SIZE_OPTIONS):
    raw = request.GET.get("page_size", DEFAULT_PAGE_SIZE)
    if raw == "all" and "all" in options:
        return "all"
    try:
        page_size = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_PAGE_SIZE
    return page_size if page_size in options else DEFAULT_PAGE_SIZE


def _paginate_doctors(request):
    doctors, query, selected_specialities, selected_provinces = _filtered_doctors(request)
    doctors = doctors.select_related("person").prefetch_related(
        "doctoreducation_set", "doctorplace_set", "doctorspeciality_set"
    )

    page_size = _page_size(request)
    paginator = Paginator(doctors, page_size)
    page_obj = paginator.get_page(request.GET.get("page"))
    elided_page_range = list(
        paginator.get_elided_page_range(page_obj.number, on_each_side=2, on_ends=1)
    )
    return page_obj, paginator, elided_page_range, query, selected_specialities, selected_provinces, page_size


def _filter_context(request):
    (
        page_obj,
        paginator,
        elided_page_range,
        query,
        selected_specialities,
        selected_provinces,
        page_size,
    ) = _paginate_doctors(request)
    specialities, provinces = _filter_options(request)

    return {
        "breadcrumbs": _crm_breadcrumbs(request),
        "doctors": page_obj.object_list,
        "page_obj": page_obj,
        "paginator": paginator,
        "elided_page_range": elided_page_range,
        "query": query,
        "specialities": specialities,
        "provinces": provinces,
        "selected_specialities": selected_specialities,
        "selected_provinces": selected_provinces,
        "selected_filter_count": len(selected_specialities) + len(selected_provinces),
        "page_size": page_size,
        "page_size_options": PAGE_SIZE_OPTIONS,
    }


@login_required
def hcp_filter_options(request):
    # Backs the filter panel's live narrowing: called as the user checks/unchecks
    # boxes (before hitting Confirm), so it reads specialization/province straight
    # off the in-progress panel state passed as query params, not the page's own
    # applied filters - same _filter_options() used for the real page render.
    specialities, provinces = _filter_options(request)
    return JsonResponse({"specialities": specialities, "provinces": provinces})


@login_required
def hcp_list(request):
    context = _filter_context(request)
    context["title"] = "Doctors"
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return render(request, "html_dashboard/hcp_table.html", context)
    return render(request, "html_dashboard/hcp_list.html", context)


@login_required
def hcp_profile_dashboard(request):
    doctor = Doctor.nondeleted_objects.order_by("name").first()
    return redirect("crm:hcp_profile", pk=doctor.pk)


@login_required
def hcp_profile(request, pk):
    doctor = get_object_or_404(Doctor.nondeleted_objects.select_related("person"), pk=pk)
    context = {
        "breadcrumbs": _crm_breadcrumbs(request),
        "doctor": doctor,
        "places": doctor.doctorplace_set.all(),
        "educations": doctor.doctoreducation_set.all(),
        "specialities": doctor.doctorspeciality_set.all(),
        "title": doctor.name,
    }
    return render(request, "html_dashboard/hcp_profile.html", context)


def _hospital_filter_options(request):
    # Cascading facets, same idea as _filter_options(): each facet's option list
    # is scoped by every OTHER selected facet (never its own), so e.g. picking a
    # Type narrows Class/Regency/Province to what actually occurs among
    # hospitals of that type, instead of always listing every value.
    selected_types = request.GET.getlist("type")
    selected_classes = request.GET.getlist("class")
    selected_regencies = request.GET.getlist("regency")
    selected_provinces = request.GET.getlist("province")

    def scoped(exclude):
        qs = Hospital.nondeleted_objects.all()
        if exclude != "type" and selected_types:
            qs = qs.filter(hospitaltype__name__in=selected_types)
        if exclude != "class" and selected_classes:
            qs = qs.filter(hospitalclass__name__in=selected_classes)
        if exclude != "regency" and selected_regencies:
            qs = qs.filter(regency__name__in=selected_regencies)
        if exclude != "province" and selected_provinces:
            qs = qs.filter(province__name__in=selected_provinces)
        return qs

    types = list(
        scoped("type").exclude(hospitaltype__isnull=True).exclude(hospitaltype__name="")
        .values_list("hospitaltype__name", flat=True).distinct().order_by("hospitaltype__name")
    )
    classes = list(
        scoped("class").exclude(hospitalclass__isnull=True).exclude(hospitalclass__name="")
        .values_list("hospitalclass__name", flat=True).distinct().order_by("hospitalclass__name")
    )
    regencies = list(
        scoped("regency").exclude(regency__isnull=True)
        .values_list("regency__name", flat=True).distinct().order_by("regency__name")
    )
    provinces = list(
        scoped("province").exclude(province__isnull=True)
        .values_list("province__name", flat=True).distinct().order_by("province__name")
    )
    return types, classes, regencies, provinces


def _filtered_hospitals(request):
    hospitals = Hospital.nondeleted_objects.select_related(
        "hospitaltype", "hospitalclass", "province", "regency"
    ).order_by("name")

    query = request.GET.get("q", "").strip()
    if query:
        hospitals = hospitals.filter(name__icontains=query)

    selected_types = request.GET.getlist("type")
    if selected_types:
        hospitals = hospitals.filter(hospitaltype__name__in=selected_types)

    selected_classes = request.GET.getlist("class")
    if selected_classes:
        hospitals = hospitals.filter(hospitalclass__name__in=selected_classes)

    selected_regencies = request.GET.getlist("regency")
    if selected_regencies:
        hospitals = hospitals.filter(regency__name__in=selected_regencies)

    selected_provinces = request.GET.getlist("province")
    if selected_provinces:
        hospitals = hospitals.filter(province__name__in=selected_provinces)

    if selected_types or selected_classes or selected_regencies or selected_provinces:
        hospitals = hospitals.distinct()

    return hospitals, query, selected_types, selected_classes, selected_regencies, selected_provinces


def _paginate_hospitals(request):
    (
        hospitals,
        query,
        selected_types,
        selected_classes,
        selected_regencies,
        selected_provinces,
    ) = _filtered_hospitals(request)

    page_size = _page_size(request, options=HOSPITAL_PAGE_SIZE_OPTIONS)
    if page_size == "all":
        # Paginator.count would otherwise re-run this same COUNT(*) query itself
        # the moment get_page() touches num_pages - seed its cache with the value
        # we already have to avoid counting the queryset twice.
        total_count = hospitals.count()
        paginator = Paginator(hospitals, max(total_count, 1))
        paginator.__dict__["count"] = total_count
    else:
        paginator = Paginator(hospitals, page_size)
    page_obj = paginator.get_page(request.GET.get("page"))
    elided_page_range = list(
        paginator.get_elided_page_range(page_obj.number, on_each_side=2, on_ends=1)
    )
    return (
        page_obj,
        paginator,
        elided_page_range,
        query,
        selected_types,
        selected_classes,
        selected_regencies,
        selected_provinces,
        page_size,
    )


def _hospital_filter_context(request):
    (
        page_obj,
        paginator,
        elided_page_range,
        query,
        selected_types,
        selected_classes,
        selected_regencies,
        selected_provinces,
        page_size,
    ) = _paginate_hospitals(request)
    types, classes, regencies, provinces = _hospital_filter_options(request)

    return {
        "breadcrumbs": _crm_breadcrumbs(request),
        "hospitals": page_obj.object_list,
        "page_obj": page_obj,
        "paginator": paginator,
        "elided_page_range": elided_page_range,
        "query": query,
        "types": types,
        "classes": classes,
        "regencies": regencies,
        "provinces": provinces,
        "selected_types": selected_types,
        "selected_classes": selected_classes,
        "selected_regencies": selected_regencies,
        "selected_provinces": selected_provinces,
        "selected_filter_count": (
            len(selected_types) + len(selected_classes) + len(selected_regencies) + len(selected_provinces)
        ),
        "page_size": page_size,
        "page_size_options": HOSPITAL_PAGE_SIZE_OPTIONS,
        "title": "Hospitals",
    }


@login_required
def hospital_list(request):
    context = _hospital_filter_context(request)
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return render(request, "html_dashboard/hospital_table.html", context)
    return render(request, "html_dashboard/hospital_list.html", context)


@login_required
def hospital_filter_options(request):
    # Same live-narrowing purpose as hcp_filter_options() - read the filter
    # panel's in-progress (not yet confirmed) checkbox state from query params.
    types, classes, regencies, provinces = _hospital_filter_options(request)
    return JsonResponse({"types": types, "classes": classes, "regencies": regencies, "provinces": provinces})


@login_required
def hospital_suggest(request):
    hospitals, query, *_ = _filtered_hospitals(request)

    suggestions = []
    if query:
        seen = set()
        for hospital in hospitals.order_by("name")[:30]:
            name = hospital.display_name
            if name not in seen:
                seen.add(name)
                suggestions.append(name)
            if len(suggestions) >= 10:
                break
    return JsonResponse({"suggestions": suggestions})


@login_required
def hospital_profile_dashboard(request):
    hospital = Hospital.nondeleted_objects.order_by("name").first()
    return redirect("crm:hospital_profile", pk=hospital.pk)


@login_required
def hospital_profile(request, pk):
    hospital = get_object_or_404(
        Hospital.nondeleted_objects.select_related(
            "village", "district", "regency", "province", "ownership", "hospitaltype", "hospitalclass"
        ),
        pk=pk,
    )
    doctors = Doctor.nondeleted_objects.none()
    if hospital.customer_id:
        doctors = (
            Doctor.nondeleted_objects.filter(doctorplace__customer_id=hospital.customer_id)
            .distinct()
            .order_by("name")
        )
    next_url = request.GET.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        back_url = next_url
    else:
        back_url = reverse("crm:hospital_list")
    context = {
        "breadcrumbs": _crm_breadcrumbs(request),
        "hospital": hospital,
        "back_url": back_url,
        "doctors": doctors,
        "beds": hospital.hospitalbed_set.all(),
        "services": hospital.hospitalservice_set.all(),
        "professionals": hospital.hospitalprofessional_set.all(),
        "title": hospital.display_name,
    }
    return render(request, "html_dashboard/hospital_profile.html", context)


# The dashboard only ever compares these two business units (not "Internal"/"Others",
# which also exist in humancapital_business) - this fixed order matches the agreed
# TMBG-then-CIBG layout regardless of each business's alphabetical code order.
HOSPITAL_SALES_BUSINESS_CODES = ["TMBG", "CIBG"]
HOSPITAL_SALES_START_YEAR = 2019

# One hospital's distinct product list is small next to the ~3k-row Hospital
# List, so "all" is safe to actually render here too.
HOSPITAL_SALES_PAGE_SIZE_OPTIONS = [10, 25, 50, 100, "all"]

HOSPITAL_SALES_PERIOD_MODES = ["ytd", "mtd"]
# Product table column sort - maps the ?sort= value to the row dict key it sorts by.
HOSPITAL_SALES_SORT_FIELDS = {
    "product": "product_name",
    "group": "group_name",
    "last_sale": "last_sale_date",
    "qty": "cur_qty",
    "gross": "cur_gross",
    "disc": "cur_disc",
    "disc_rate": "cur_disc_rate_pct",
    "net": "cur_net",
    "hjp": "cur_hjp",
}
# Text/date columns need a type-matched fallback for blank rows instead of
# numeric 0, which can't be compared against a string or date in Python 3.
HOSPITAL_SALES_SORT_TEXT_FIELDS = {"product_name", "group_name"}
HOSPITAL_SALES_SORT_DATE_FIELDS = {"last_sale_date"}

# The dashboard's figures are company-wide (see _company_sellingout_queryset),
# identical for every hospital's Sales Tab - so the same handful of heavy
# aggregations (4.2M+ SellingOut rows) get recomputed on every single page
# load regardless of which hospital sent you here. Measured cold: ~16s. Sales
# data here is synced periodically (not a live transactional feed the page
# needs second-by-second), so a bounded cache window is safe - longer than
# has_access()'s 5 minutes (apps/base/context_processors.py) since permissions
# need to react faster than sales figures do.
COMPANY_SALES_CACHE_TTL = 1800


def _hospital_sales_businesses(allowed_business_ids):
    # allowed_business_ids: None = unrestricted (superuser), else a set of allowed
    # business id strings (possibly empty, meaning the user can see neither unit).
    by_code = {label.upper(): (business_id, label) for business_id, label in business_choices()}
    businesses = []
    for code in HOSPITAL_SALES_BUSINESS_CODES:
        match = by_code.get(code)
        if not match:
            continue
        business_id, label = match
        if allowed_business_ids is not None and str(business_id) not in allowed_business_ids:
            continue
        businesses.append((business_id, code, label))
    return businesses


def _company_sellingout_queryset(business_ids, customer_id=None):
    # customer_id scopes to one hospital's own SellingOut rows, via
    # SellingOut.outlet -> Outlet.customer <- Hospital.customer. Left unset
    # for callers that intentionally stay company-wide.
    if not business_ids:
        return SellingOut.objects.none()
    qs = SellingOut.objects.filter(
        item__product__isnull=False,
        item__product__business_id__in=business_ids,
        status=1,
        deleted=False,
    )
    if customer_id is not None:
        qs = qs.filter(outlet__customer_id=customer_id)
    return qs


def _company_sales_year_quarter_totals(business_id, customer_id=None):
    # Per-business (not per-selection) - the year/quarter filters on the charts
    # only decide which of these totals to *display*, they don't change the
    # totals themselves, so this is cacheable independent of any request.
    cache_key = f"company_sales_totals_{business_id}" + (f"_c{customer_id}" if customer_id else "")
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    value_by_quarter = {}
    value_by_year = {}

    def add(year, month, value):
        quarter = (month - 1) // 3 + 1
        value_by_quarter[(year, quarter)] = value_by_quarter.get((year, quarter), 0) + value
        value_by_year[year] = value_by_year.get(year, 0) + value

    today = timezone.localdate()

    if customer_id:
        # SalesMonthlyRollup has no customer dimension - a single hospital's
        # Sales tab goes straight to SellingOut for its whole 2019-today span.
        rows = (
            _company_sellingout_queryset([business_id], customer_id)
            .filter(invoice_date__year__gte=HOSPITAL_SALES_START_YEAR)
            .annotate(year=ExtractYear("invoice_date"), month=ExtractMonth("invoice_date"))
            .values("year", "month")
            .annotate(value=Sum("netvalue"))
        )
        for row in rows:
            add(row["year"], row["month"], row["value"] or 0)
    else:
        # Reads from SalesMonthlyRollup for every fully-elapsed month back to
        # HOSPITAL_SALES_START_YEAR, falling back to a live SellingOut query
        # only for the current in-progress month - see
        # _split_complete_partial_window. Before this, a cold cache meant a
        # full multi-year GROUP BY scan of SellingOut on every first chart
        # load after a cache expiry/restart.
        complete, partial = _split_complete_partial_window(
            date(HOSPITAL_SALES_START_YEAR, 1, 1), today
        )

        if complete:
            year_from, month_from, year_to, month_to = complete
            rollup_rows = (
                SalesMonthlyRollup.objects.filter(business_id=business_id)
                .filter(_year_month_q(year_from, month_from, year_to, month_to))
                .values("year", "month")
                .annotate(value=Sum("total_net"))
            )
            for row in rollup_rows:
                add(row["year"], row["month"], row["value"] or 0)

        if partial:
            p_start, p_end = partial
            partial_rows = (
                _company_sellingout_queryset([business_id])
                .filter(invoice_date__range=(p_start, p_end))
                .annotate(year=ExtractYear("invoice_date"), month=ExtractMonth("invoice_date"))
                .values("year", "month")
                .annotate(value=Sum("netvalue"))
            )
            for row in partial_rows:
                add(row["year"], row["month"], row["value"] or 0)

    result = {"value_by_year": value_by_year, "value_by_quarter": value_by_quarter}
    cache.set(cache_key, result, COMPANY_SALES_CACHE_TTL)
    return result


def _merged_sales_year_quarter_totals(business_ids, customer_id=None):
    # _company_sales_year_quarter_totals is cached per single business_id -
    # when the Sales Trends/Growth charts are scoped to "All" businesses
    # (see _hospital_growth_pie_overview) instead of one specific business,
    # this sums that same per-business cache entry across each of them rather
    # than needing a separate cache entry per business combination.
    if len(business_ids) == 1:
        return _company_sales_year_quarter_totals(business_ids[0], customer_id)
    value_by_year = {}
    value_by_quarter = {}
    for business_id in business_ids:
        totals = _company_sales_year_quarter_totals(business_id, customer_id)
        for year, value in totals["value_by_year"].items():
            value_by_year[year] = value_by_year.get(year, 0) + value
        for key, value in totals["value_by_quarter"].items():
            value_by_quarter[key] = value_by_quarter.get(key, 0) + value
    return {"value_by_year": value_by_year, "value_by_quarter": value_by_quarter}


def _company_sales_kpis_and_products(business_ids, customer_id=None):
    # KPIs and the product list are also request-independent (the search box
    # and pagination only narrow/slice what's already here) - cached as one
    # unit, keyed by exactly which businesses (and, for one hospital's Sales
    # tab, which customer) are in scope.
    cache_key = "company_sales_products_" + "-".join(str(b) for b in sorted(business_ids))
    if customer_id:
        cache_key += f"_c{customer_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    today = timezone.localdate()
    current_year = today.year
    previous_year = current_year - 1

    # Period-to-date on both sides (not full-year-so-far vs full-prior-year) -
    # the current year is necessarily incomplete (see the partial-quarter case
    # in the Growth Comparison chart), so comparing it against a *complete*
    # prior year would understate growth just because the year isn't over yet.
    try:
        prev_year_cutoff = today.replace(year=previous_year)
    except ValueError:
        prev_year_cutoff = today.replace(year=previous_year, day=28)

    # Reads from SalesMonthlyRollup instead of scanning SellingOut directly -
    # same hybrid (complete months from the rollup, only the in-progress
    # trailing month read live) as _company_product_period_comparison. A cold
    # cache used to mean a full GROUP BY over every row back to 2019 just for
    # the "all-time" product list (item__product__name is all callers ever
    # read from it - see hospital_sales_product_suggest); now it's a handful
    # of rollup rows plus at most one live month. customer_id (one hospital's
    # Sales tab) bypasses the rollup entirely instead, since it has no
    # customer dimension to filter on.
    if customer_id:
        all_time_sums = _live_product_sums(business_ids, customer_id, date(HOSPITAL_SALES_START_YEAR, 1, 1), today)
        cur_year_sums = _live_product_sums(business_ids, customer_id, date(current_year, 1, 1), today)
        prev_year_sums = _live_product_sums(business_ids, customer_id, date(previous_year, 1, 1), prev_year_cutoff)
    else:
        all_time_sums = _window_product_sums(
            business_ids, date(HOSPITAL_SALES_START_YEAR, 1, 1), today
        )
        cur_year_sums = _window_product_sums(business_ids, date(current_year, 1, 1), today)
        prev_year_sums = _window_product_sums(business_ids, date(previous_year, 1, 1), prev_year_cutoff)

    ytd_sales = sum(v[3] for v in cur_year_sums.values())
    ytd_gross_value = sum(v[1] for v in cur_year_sums.values())
    ytd_disc_value = sum(v[2] for v in cur_year_sums.values())
    prev_ytd_sales = sum(v[3] for v in prev_year_sums.values())

    yoy_growth_pct = (
        (float(ytd_sales) - float(prev_ytd_sales)) / float(prev_ytd_sales) * 100
        if prev_ytd_sales
        else 0.0
    )

    # A raw discount total isn't comparable on its own (bigger business = bigger
    # discount total regardless of pricing discipline) - dividing by gross value
    # gives a rate instead, which stays meaningful even though the underlying mix
    # of products (each with its own price and discount %) varies constantly.
    blended_discount_pct = (
        float(ytd_disc_value) / float(ytd_gross_value) * 100 if ytd_gross_value else 0.0
    )

    # Top Product Share is a YTD figure (matching the other KPI cards), ranked
    # straight out of cur_year_sums rather than a separate query.
    # A per-product average gets skewed by whatever the current mix happens to
    # be (a handful of high-volume products next to a long tail of small ones)
    # and doesn't say anything about whether that's good or concerning. Top
    # product's share of net value is a single well-defined number regardless
    # of the mix, and it's a genuinely useful signal (concentration risk).
    top_product_id, top_product_net_value = None, 0
    for product_id, sums in cur_year_sums.items():
        if sums[3] > top_product_net_value:
            top_product_id, top_product_net_value = product_id, sums[3]
    top_product_share_pct = (
        float(top_product_net_value) / float(ytd_sales) * 100 if ytd_sales else 0.0
    )
    top_product_name = ""
    if top_product_id is not None:
        product = Product.objects.filter(id=top_product_id).values("name").first()
        top_product_name = product["name"] if product else ""

    # Only "item__product__name" is ever read back out of this (search
    # suggestions - see hospital_sales_product_suggest) - the other keys are
    # kept for shape-compatibility with any future caller.
    product_meta = {
        row["id"]: row
        for row in Product.objects.filter(id__in=all_time_sums.keys()).values(
            "id", "code", "name", "business_id"
        )
    }
    product_rows = [
        {
            "item__product_id": product_id,
            "item__product__code": meta["code"],
            "item__product__name": meta["name"],
            "item__product__business_id": meta["business_id"],
            "total_quantity": sums[0],
            "total_gross_value": sums[1],
            "total_net_value": sums[3],
            "last_sale_date": sums[5],
        }
        for product_id, sums in all_time_sums.items()
        if (meta := product_meta.get(product_id))
    ]
    product_rows.sort(key=lambda row: row["total_net_value"] or 0, reverse=True)

    result = {
        "kpis": {
            "yoy_growth_pct": yoy_growth_pct,
            "ytd_sales": ytd_sales,
            "top_product_share_pct": top_product_share_pct,
            "top_product_name": top_product_name,
            "top_product_net_value": top_product_net_value,
            "blended_discount_pct": blended_discount_pct,
        },
        "product_rows": product_rows,
    }
    cache.set(cache_key, result, COMPANY_SALES_CACHE_TTL)
    return result


def _parse_selected_years(raw_values, valid_years):
    valid = set(valid_years)
    years = set()
    for raw in raw_values:
        try:
            year = int(raw)
        except (TypeError, ValueError):
            continue
        if year in valid:
            years.add(year)
    return sorted(years)


def _reset_url_without(request, field):
    # {% querystring %} can't take a field name that's only known at runtime (one
    # per business/chart-type combo here), so build the "clear this filter" link
    # in Python instead, where a dynamic key is just a dict pop.
    params = request.GET.copy()
    params.pop(field, None)
    params.pop("page", None)
    query = params.urlencode()
    return f"{request.path}?{query}" if query else request.path


def _hospital_business_growth_pie_section(business_ids, field_key, business_label, request, customer_id=None):
    # Sales Trends + Sales Growth + Sales by Group for whichever business(es)
    # the shared "Business" filter (the table's own period_business, now also
    # driving these charts - see _hospital_growth_pie_overview below) resolves
    # to: one specific business, or every accessible one combined for "All".
    # field_key is period_business itself ("all", "tmbg", ...), used only to
    # namespace these charts' own query-string fields (trend_years_all, etc.)
    # separately from the table's filters. The KPI cards and product table are
    # combined across every business the user can see, so they're built once
    # in _hospital_sales_overview() instead.
    totals = _merged_sales_year_quarter_totals(business_ids, customer_id)
    value_by_year = totals["value_by_year"]
    value_by_quarter = totals["value_by_quarter"]
    today = timezone.localdate()
    current_year = today.year
    current_quarter = (today.month - 1) // 3 + 1
    start_year = min(HOSPITAL_SALES_START_YEAR, current_year)
    available_years = list(range(start_year, current_year + 1))
    code_lower = field_key.lower()

    # Sales Trends filter: which years' points show on the line (and, in
    # Quarterly mode, which years' quarters). Empty selection = show everything.
    trend_field = f"trend_years_{code_lower}"
    selected_trend_years = _parse_selected_years(request.GET.getlist(trend_field), available_years)
    trend_years = selected_trend_years or available_years
    trend_values = [float(value_by_year.get(year, 0)) for year in trend_years]

    quarter_labels = []
    quarter_values = []
    for year in trend_years:
        last_quarter = current_quarter if year == current_year else 4
        for quarter in range(1, last_quarter + 1):
            quarter_labels.append(f"Q{quarter} {year}")
            quarter_values.append(float(value_by_quarter.get((year, quarter), 0)))

    # Sales Growth Comparison filter: which years to compare as bars. Empty
    # selection defaults to the usual previous-year-vs-current-year pair; picking
    # more years turns it into a wider bar-per-year comparison. Quarterly mode
    # regroups the same years into one grouped bar per quarter (Q1-Q4 on the
    # x-axis, one series per selected year) instead of one bar per year.
    growth_field = f"growth_years_{code_lower}"
    selected_growth_years = _parse_selected_years(request.GET.getlist(growth_field), available_years)
    growth_years = selected_growth_years or [
        year for year in (current_year - 1, current_year) if year in available_years
    ]
    growth_labels = [str(year) for year in growth_years]

    # If the current (still in-progress) year is one of the compared years, a
    # past year's full Jan-Dec total isn't a fair comparison against it - cut
    # every selected year off at today's month/day so they're all measuring
    # the same stretch of the calendar.
    comparing_ytd = current_year in growth_years

    def _year_value_to_date(year):
        if not comparing_ytd or year == current_year:
            return float(value_by_year.get(year, 0))
        cutoff = _mirror_to_year(today, year)
        if customer_id:
            sums = _live_product_sums(business_ids, customer_id, date(year, 1, 1), cutoff)
        else:
            sums = _window_product_sums(business_ids, date(year, 1, 1), cutoff)
        return float(sum(v[3] for v in sums.values()))

    def _quarter_value_to_date(year, quarter):
        if not comparing_ytd or year == current_year or quarter < current_quarter:
            return float(value_by_quarter.get((year, quarter), 0))
        if quarter > current_quarter:
            return 0.0
        q_start_month = (quarter - 1) * 3 + 1
        start = date(year, q_start_month, 1)
        cutoff = _mirror_to_year(today, year)
        if customer_id:
            sums = _live_product_sums(business_ids, customer_id, start, cutoff)
        else:
            sums = _window_product_sums(business_ids, start, cutoff)
        return float(sum(v[3] for v in sums.values()))

    growth_values = [_year_value_to_date(year) for year in growth_years]

    # "Previous/Current Year" phrasing only reads naturally for the default,
    # unfiltered previous-vs-current pair - any other selection (a 3rd year
    # added, or two non-adjacent years picked) just labels each series by year.
    is_default_pair = len(growth_years) == 2
    growth_quarterly_labels = ["Q1", "Q2", "Q3", "Q4"]
    growth_quarterly_datasets = []
    for year in growth_years:
        if is_default_pair and year == current_year:
            label = f"Current Year ({year})"
        elif is_default_pair and year == current_year - 1:
            label = f"Previous Year ({year})"
        else:
            label = str(year)
        growth_quarterly_datasets.append({
            "label": label,
            "data": [_quarter_value_to_date(year, quarter) for quarter in range(1, 5)],
        })

    # Sales by Group pie: single-select Year (unlike Trend/Growth's multi-select
    # above) - a distribution is inherently "for one year", so letting several
    # be picked and summed together wouldn't read as a meaningful % breakdown
    # the way it does for a growth bar chart.
    group_pie_field = f"group_pie_year_{code_lower}"
    try:
        group_pie_year = int(request.GET.get(group_pie_field, current_year))
    except (TypeError, ValueError):
        group_pie_year = current_year
    if group_pie_year not in available_years:
        group_pie_year = current_year
    group_pie_year_options = [(year, str(year)) for year in available_years]
    group_distribution = _group_distribution_for_years(business_ids, customer_id, [group_pie_year])

    return {
        "business_ids": business_ids,
        "business_label": business_label,
        "available_years": available_years,
        "growth_field": growth_field,
        "growth_reset_url": _reset_url_without(request, growth_field),
        "selected_growth_years": selected_growth_years,
        "growth_years": growth_years,
        "growth_labels": growth_labels,
        "growth_values": growth_values,
        "growth_quarterly_labels": growth_quarterly_labels,
        "growth_quarterly_datasets": growth_quarterly_datasets,
        "group_pie_field": group_pie_field,
        "group_pie_reset_url": _reset_url_without(request, group_pie_field),
        "group_pie_year": group_pie_year,
        "group_pie_year_options": group_pie_year_options,
        "group_distribution": group_distribution,
        "trend_field": trend_field,
        "trend_reset_url": _reset_url_without(request, trend_field),
        "selected_trend_years": selected_trend_years,
        "trend_years": trend_years,
        "trend_values": trend_values,
        "quarter_labels": quarter_labels,
        "quarter_values": quarter_values,
    }


def _hospital_growth_pie_overview(business_ids, period_business, business_label, request, customer_id=None):
    # Sales Trends + Sales Growth + Sales by Group, scoped to whichever
    # business(es) the table's own Business filter (period_business) already
    # resolved to - "all" combines every accessible business into one line/
    # bar/pie, a specific code scopes to just that one. Same filter driving
    # the table now drives these charts too, instead of them having their own
    # separate Business selector.
    if not business_ids:
        return None
    return {
        "business": period_business,
        "business_label": business_label,
        "section": _hospital_business_growth_pie_section(
            business_ids, period_business, business_label, request, customer_id
        ),
    }


def _mirror_to_year(source_date, year):
    # Same day-of-year on a different year, for lining up a "to-date" cutoff
    # with the equivalent point in the comparison year - falls back a couple
    # days for Feb 29 landing on a non-leap year.
    try:
        return source_date.replace(year=year)
    except ValueError:
        return source_date.replace(year=year, day=28)


def _period_range(year, month, mode):
    # The end of the range is capped at today when the selected year/month IS
    # the current one - that period is necessarily still in progress, so it
    # can't extend past whatever data exists so far (same reasoning as the
    # YoY Growth KPI's period-to-date cutoff). Any other year/month is already
    # complete, so it runs through its actual last day.
    today = timezone.localdate()
    if year == today.year and month == today.month:
        end = today
    else:
        end = date(year, month, calendar.monthrange(year, month)[1])
    start = date(year, 1, 1) if mode == "ytd" else date(year, month, 1)
    return start, end


def _parse_period_filters(request):
    today = timezone.localdate()
    current_year = today.year

    try:
        year = int(request.GET.get("period_year", current_year))
    except (TypeError, ValueError):
        year = current_year
    if year < HOSPITAL_SALES_START_YEAR or year > current_year:
        year = current_year

    default_month = today.month if year == current_year else 12
    try:
        month = int(request.GET.get("period_month", default_month))
    except (TypeError, ValueError):
        month = default_month
    if month < 1 or month > 12:
        month = default_month
    if year == current_year and month > today.month:
        month = today.month

    mode = request.GET.get("period_mode", "ytd")
    if mode not in HOSPITAL_SALES_PERIOD_MODES:
        mode = "ytd"

    return year, month, mode


def _split_complete_partial_window(start, end):
    # General version of the old single-year split: start/end may span any
    # number of years (unlike _company_product_period_comparison's cur/prev
    # windows, this is also used for all-time/YTD KPI windows that run from
    # 2019 through today). Returns (complete_range, partial):
    #   complete_range - None, or (year_from, month_from, year_to, month_to) -
    #     safe to sum from SalesMonthlyRollup, since a fully-elapsed month's
    #     totals never change again.
    #   partial - None, or (p_start, p_end) - a still-in-progress trailing
    #     month that must be read live from SellingOut instead, since a
    #     rollup bucket for it would go stale before the day is even over.
    last_day_of_end_month = date(end.year, end.month, calendar.monthrange(end.year, end.month)[1])
    if end == last_day_of_end_month:
        complete_end_year, complete_end_month = end.year, end.month
        partial = None
    else:
        partial = (date(end.year, end.month, 1), end)
        if end.month == 1:
            complete_end_year, complete_end_month = end.year - 1, 12
        else:
            complete_end_year, complete_end_month = end.year, end.month - 1

    if (complete_end_year, complete_end_month) < (start.year, start.month):
        complete_range = None
    else:
        complete_range = (start.year, start.month, complete_end_year, complete_end_month)
    return complete_range, partial


def _year_month_q(year_from, month_from, year_to, month_to):
    # OR's together a per-year (year=Y, month between A and B) clause so a
    # SalesMonthlyRollup filter can span multiple years in one indexed query
    # instead of comparing (year, month) as a tuple.
    q = Q()
    for year in range(year_from, year_to + 1):
        m_from = month_from if year == year_from else 1
        m_to = month_to if year == year_to else 12
        q |= Q(year=year, month__gte=m_from, month__lte=m_to)
    return q


def _window_product_sums(business_ids, start, end):
    # Per-product totals for [start, end], blending SalesMonthlyRollup (any
    # whole complete months in range) with a live SellingOut query for a
    # trailing partial month (if any) - see _split_complete_partial_window.
    # Returns {product_id: [qty, gross, disc, net, hjp, last_sale_date]}.
    complete, partial = _split_complete_partial_window(start, end)
    sums = {}

    def add(product_id, qty, gross, disc, net, hjp, last_sale):
        if product_id is None:
            return
        acc = sums.setdefault(product_id, [0, 0, 0, 0, 0, None])
        acc[0] += qty or 0
        acc[1] += gross or 0
        acc[2] += disc or 0
        acc[3] += net or 0
        acc[4] += hjp or 0
        if last_sale and (acc[5] is None or last_sale > acc[5]):
            acc[5] = last_sale

    if complete:
        year_from, month_from, year_to, month_to = complete
        rollup_rows = (
            SalesMonthlyRollup.objects.filter(business_id__in=business_ids)
            .filter(_year_month_q(year_from, month_from, year_to, month_to))
            .values("product_id")
            .annotate(
                qty=Sum("total_qty"), gross=Sum("total_gross"), disc=Sum("total_disc"),
                net=Sum("total_net"), hjp=Sum("total_hjp"), last_sale=Max("last_sale_date"),
            )
        )
        for row in rollup_rows:
            add(row["product_id"], row["qty"], row["gross"], row["disc"], row["net"], row["hjp"], row["last_sale"])

    if partial:
        p_start, p_end = partial
        partial_rows = (
            _company_sellingout_queryset(business_ids)
            .filter(invoice_date__range=(p_start, p_end))
            .values("item__product_id")
            .annotate(
                qty=Sum("qty"), gross=Sum("grossvalue"), disc=Sum("discvalue"),
                net=Sum("netvalue"), hjp=Sum("hjpvalue"), last_sale=Max("invoice_date"),
            )
        )
        for row in partial_rows:
            add(row["item__product_id"], row["qty"], row["gross"], row["disc"], row["net"], row["hjp"], row["last_sale"])

    return sums


def _window_last_sale_and_touched_ids(business_ids, start, end):
    # Matches a quirk of the original (pre-rollup) query: last_sale_date and
    # which products appear in the table at all were both computed over the
    # *full* prev_start..cur_end span (a single ungapped date filter), not
    # just the two specific cur/prev comparison windows within it - so a
    # product with zero activity in both windows but a sale sometime in the
    # gap between them still showed up (with a real Last Sale date, 0 for
    # every metric). Preserved here rather than "fixed" as a silent behavior
    # change; start/end may span two different years (prev_start is always
    # one year before cur_end), unlike _period_bounds_split above.
    last_day_of_end_month = date(end.year, end.month, calendar.monthrange(end.year, end.month)[1])
    if end == last_day_of_end_month:
        complete_end_year, complete_end_month = end.year, end.month
        partial = None
    else:
        partial = (date(end.year, end.month, 1), end)
        if end.month == 1:
            complete_end_year, complete_end_month = end.year - 1, 12
        else:
            complete_end_year, complete_end_month = end.year, end.month - 1

    touched_ids = set()
    last_sale_by_id = {}

    def note(product_id, sale_date):
        if product_id is None:
            return
        touched_ids.add(product_id)
        if sale_date and (product_id not in last_sale_by_id or sale_date > last_sale_by_id[product_id]):
            last_sale_by_id[product_id] = sale_date

    if (complete_end_year, complete_end_month) >= (start.year, start.month):
        month_q = Q()
        y, m = start.year, start.month
        while (y, m) <= (complete_end_year, complete_end_month):
            month_q |= Q(year=y, month=m)
            m += 1
            if m > 12:
                m = 1
                y += 1
        rollup_rows = (
            SalesMonthlyRollup.objects.filter(business_id__in=business_ids).filter(month_q)
            .values("product_id").annotate(last_sale=Max("last_sale_date"))
        )
        for row in rollup_rows:
            note(row["product_id"], row["last_sale"])

    if partial:
        p_start, p_end = partial
        partial_rows = (
            _company_sellingout_queryset(business_ids)
            .filter(invoice_date__range=(p_start, p_end))
            .values("item__product_id").annotate(last_sale=Max("invoice_date"))
        )
        for row in partial_rows:
            note(row["item__product_id"], row["last_sale"])

    return touched_ids, last_sale_by_id


def _live_product_sums(business_ids, customer_id, start, end):
    # Same {product_id: [qty, gross, disc, net, hjp, last_sale_date]} shape as
    # _window_product_sums, but always live against SellingOut - used when a
    # hospital/customer scope is set, since SalesMonthlyRollup has no
    # customer dimension and can't answer a single-hospital query.
    rows = (
        _company_sellingout_queryset(business_ids, customer_id)
        .filter(invoice_date__range=(start, end))
        .values("item__product_id")
        .annotate(
            qty=Sum("qty"), gross=Sum("grossvalue"), disc=Sum("discvalue"),
            net=Sum("netvalue"), hjp=Sum("hjpvalue"), last_sale=Max("invoice_date"),
        )
    )
    sums = {}
    for row in rows:
        product_id = row["item__product_id"]
        if product_id is None:
            continue
        sums[product_id] = [
            row["qty"] or 0, row["gross"] or 0, row["disc"] or 0,
            row["net"] or 0, row["hjp"] or 0, row["last_sale"],
        ]
    return sums


def _live_last_sale_and_touched_ids(business_ids, customer_id, start, end):
    # Live-query counterpart to _window_last_sale_and_touched_ids, same
    # broader ungapped-span quirk preserved - see that function's comment.
    rows = (
        _company_sellingout_queryset(business_ids, customer_id)
        .filter(invoice_date__range=(start, end))
        .values("item__product_id")
        .annotate(last_sale=Max("invoice_date"))
    )
    touched_ids = set()
    last_sale_by_id = {}
    for row in rows:
        product_id = row["item__product_id"]
        if product_id is None:
            continue
        touched_ids.add(product_id)
        last_sale_by_id[product_id] = row["last_sale"]
    return touched_ids, last_sale_by_id


def _company_product_period_comparison(business_ids, year, month, mode, customer_id=None):
    # Current vs. same period last year, per product - keyed by the exact
    # filter combination since (unlike the KPI cards) this table's numbers
    # genuinely change based on what's selected.
    #
    # Reads from SalesMonthlyRollup (a pre-aggregated business/product/
    # year/month table - see apps/sales/models/sales_rollup_models.py and the
    # refresh_sales_rollup management command) for any fully-elapsed month in
    # either window, falling back to a live SellingOut query only for
    # whichever single trailing month is still in progress. Before this, a
    # cold cache on a new business/period combination meant scanning ~2 years
    # of raw transaction rows every time; now it's a handful of already-tiny
    # rollup rows plus at most one month of live data. customer_id (one
    # hospital's Sales tab) bypasses the rollup entirely instead, since it
    # has no customer dimension to filter on.
    cache_key = (
        "company_sales_period_" + "-".join(str(b) for b in sorted(business_ids))
        + f"_{year}_{month}_{mode}" + (f"_c{customer_id}" if customer_id else "")
    )
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    cur_start, cur_end = _period_range(year, month, mode)
    prev_start = _mirror_to_year(cur_start, year - 1)
    prev_end = _mirror_to_year(cur_end, year - 1)

    if customer_id:
        cur_sums = _live_product_sums(business_ids, customer_id, cur_start, cur_end)
        prev_sums = _live_product_sums(business_ids, customer_id, prev_start, prev_end)
        touched_ids, last_sale_by_id = _live_last_sale_and_touched_ids(
            business_ids, customer_id, min(cur_start, prev_start), max(cur_end, prev_end)
        )
    else:
        cur_sums = _window_product_sums(business_ids, cur_start, cur_end)
        prev_sums = _window_product_sums(business_ids, prev_start, prev_end)
        touched_ids, last_sale_by_id = _window_last_sale_and_touched_ids(
            business_ids, min(cur_start, prev_start), max(cur_end, prev_end)
        )

    product_ids = set(cur_sums) | set(prev_sums) | touched_ids
    if not product_ids:
        cache.set(cache_key, [], COMPANY_SALES_CACHE_TTL)
        return []

    meta_by_id = {
        row["id"]: row
        for row in Product.objects.filter(id__in=product_ids).values(
            "id", "code", "name", "business_id", "subgroup_id",
            "subgroup__name", "subgroup__group_id", "subgroup__group__name",
        )
    }

    def growth_pct(cur, prev):
        cur, prev = float(cur or 0), float(prev or 0)
        return (cur - prev) / prev * 100 if prev else 0.0

    def rate_pct(part, whole):
        part, whole = float(part or 0), float(whole or 0)
        return part / whole * 100 if whole else 0.0

    zero = [0, 0, 0, 0, 0, None]
    rows = []
    for product_id in product_ids:
        meta = meta_by_id.get(product_id)
        if not meta:
            continue  # product deleted since these sales were recorded
        cur_qty, cur_gross, cur_disc, cur_net, cur_hjp, _cur_last = cur_sums.get(product_id, zero)
        prev_qty, prev_gross, prev_disc, prev_net, prev_hjp, _prev_last = prev_sums.get(product_id, zero)
        last_sale_date = last_sale_by_id.get(product_id)
        rows.append({
            "product_id": product_id,
            "product_code": meta["code"],
            "product_name": meta["name"],
            "business_id": meta["business_id"],
            "subgroup_id": meta["subgroup_id"],
            "subgroup_name": meta["subgroup__name"] or "",
            "group_id": meta["subgroup__group_id"],
            "group_name": meta["subgroup__group__name"] or "",
            "cur_qty": cur_qty,
            "prev_qty": prev_qty,
            "qty_growth_pct": growth_pct(cur_qty, prev_qty),
            "cur_gross": cur_gross,
            "prev_gross": prev_gross,
            "gross_growth_pct": growth_pct(cur_gross, prev_gross),
            "cur_disc": cur_disc,
            "prev_disc": prev_disc,
            "disc_growth_pct": growth_pct(cur_disc, prev_disc),
            "cur_disc_rate_pct": rate_pct(cur_disc, cur_gross),
            "prev_disc_rate_pct": rate_pct(prev_disc, prev_gross),
            "cur_net": cur_net,
            "prev_net": prev_net,
            "net_growth_pct": growth_pct(cur_net, prev_net),
            "cur_hjp": cur_hjp,
            "prev_hjp": prev_hjp,
            "hjp_growth_pct": growth_pct(cur_hjp, prev_hjp),
            "last_sale_date": last_sale_date,
        })

    rows.sort(key=lambda r: r["cur_net"] or 0, reverse=True)

    cache.set(cache_key, rows, COMPANY_SALES_CACHE_TTL)
    return rows


def _query_without(request, *keys):
    # Builds a "reset this one filter" link: current querystring minus the
    # given keys (and page, since removing a filter can change the row set).
    # Whatever's left just falls back to that field's own default parsing.
    qd = request.GET.copy()
    for key in keys:
        qd.pop(key, None)
    qd.pop("page", None)
    encoded = qd.urlencode()
    return f"?{encoded}" if encoded else "?"


def _parse_optional_float(raw):
    # Discount Rate % range filter - "" (untouched input) and garbage both
    # mean "no bound here" rather than an error, since these are free-typed
    # number inputs, not a constrained dropdown.
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def _group_totals_for_year(business_ids, customer_id, year):
    # Sales-by-Group pie's raw ingredient: per-group net totals for a full
    # calendar year (Jan 1 - Dec 31, or Jan 1 - today for the current year),
    # across the given business(es) - independent of the table's own Period/
    # Year/Group/Subgroup filters, so picking a Group there doesn't collapse
    # the pie to one slice. Not yet bucketed into top-N/Others -
    # _group_distribution_for_years below merges several of these (one per
    # selected year) before bucketing, so a group that's only top-6 in one of
    # several selected years isn't pre-emptively folded into "Others" before
    # the merge even happens.
    cache_key = "group_pie_totals_" + "-".join(str(b) for b in sorted(business_ids)) + f"_{year}"
    if customer_id:
        cache_key += f"_c{customer_id}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    today = timezone.localdate()
    start = date(year, 1, 1)
    end = today if year == today.year else date(year, 12, 31)

    if customer_id:
        sums = _live_product_sums(business_ids, customer_id, start, end)
    else:
        sums = _window_product_sums(business_ids, start, end)

    group_by_product = {
        row["id"]: row["subgroup__group__name"] or "Ungrouped"
        for row in Product.objects.filter(id__in=sums.keys()).values("id", "subgroup__group__name")
    }
    group_totals = {}
    for product_id, values in sums.items():
        name = group_by_product.get(product_id, "Ungrouped")
        group_totals[name] = group_totals.get(name, 0) + float(values[3])

    cache.set(cache_key, group_totals, COMPANY_SALES_CACHE_TTL)
    return group_totals


def _group_distribution_for_years(business_ids, customer_id, years):
    # Merges each selected year's raw group totals before bucketing (not
    # after), then caps to the top 6 groups by combined net value with
    # everything else folded into "Others", so a catalog with dozens of
    # groups stays readable.
    merged = {}
    for year in years:
        for name, value in _group_totals_for_year(business_ids, customer_id, year).items():
            merged[name] = merged.get(name, 0) + value

    positive_groups = sorted(
        ((name, value) for name, value in merged.items() if value > 0),
        key=lambda kv: kv[1], reverse=True,
    )
    GROUP_PIE_TOP_N = 6
    pie_slices = positive_groups[:GROUP_PIE_TOP_N]
    other_total = sum(value for _, value in positive_groups[GROUP_PIE_TOP_N:])
    if other_total > 0:
        pie_slices.append(("Others", other_total))
    pie_total = sum(value for _, value in pie_slices)
    return [
        {"name": name, "value": value, "pct": (value / pie_total * 100) if pie_total else 0}
        for name, value in pie_slices
    ]


def _hospital_sales_overview(business_sections, request, customer_id=None):
    business_ids = [section["business_id"] for section in business_sections]
    label_by_business_id = {section["business_id"]: section["business_label"] for section in business_sections}

    language = getattr(request, "LANGUAGE_CODE", None) or get_language()
    t = get_module_translations("hospital_sales_dashboard", language)
    label_all = t.get("label_all", "All")
    label_selected_suffix = t.get("label_selected_suffix", "selected")
    label_disc_rate_any = t.get("label_disc_rate_any", "Any")

    period_year, period_month, period_mode = _parse_period_filters(request)

    # The table's own Business Unit filter also now scopes the KPI cards above
    # (see the "KPI cards" block below) and, via _hospital_growth_pie_overview,
    # the Sales Trends/Growth/Distribution charts - so picking a specific
    # business here narrows the whole page, not just the table rows.
    business_codes = {section["business_code"] for section in business_sections}
    period_business = request.GET.get("period_business", "all")
    if period_business not in business_codes:
        period_business = "all"
    table_business_ids = (
        business_ids if period_business == "all"
        else [section["business_id"] for section in business_sections if section["business_code"] == period_business]
    )

    period_rows = _company_product_period_comparison(
        table_business_ids, period_year, period_month, period_mode, customer_id
    )
    all_rows = [
        {**row, "business_label": label_by_business_id.get(row["business_id"], "")}
        for row in period_rows
    ]

    # Group filter - multi-select (unlike Year/Month/Period/Business, which
    # each pick exactly one value), so it narrows to "any of these groups"
    # rather than a single one. Options come from ProductGroup
    # (sales_productgroup) - NOT ProductSubgroup (sales_productsubgroup),
    # which is one level more granular (e.g. "BS 500ml"/"BS 1000ml" under the
    # "Basic Solution" group) and is only ever displayed, never filtered on,
    # as the gray subtitle under each row's Group name. This was previously
    # wired to ProductSubgroup by mistake - the filter/column were both
    # labeled "Group" but the options and matching were subgroup-level.
    # Scoped to the selected business (table_business_ids - all accessible
    # businesses when Business is left on "All") via the *products* that
    # actually belong to each group, not ProductGroup's own business field -
    # that field is optional and often unset in the catalog (e.g. the "Kyowa"
    # group has business_id=NULL despite having a real product with real
    # sales under business 1), so filtering on it directly silently dropped
    # groups that do have visible data. Scoped to every accessible business
    # regardless of sales this period, so the list doesn't shrink/reshuffle
    # as Year/Month/Period change - only picking a specific Business cascades
    # into it.
    group_options = list(
        ProductGroup.objects.filter(productsubgroup__product__business_id__in=table_business_ids)
        .order_by("name")
        .values_list("id", "name")
        .distinct()
    )
    group_option_ids = {str(gid) for gid, _ in group_options}
    selected_group_ids = {
        v for v in request.GET.getlist("period_groups") if v in group_option_ids
    }
    if selected_group_ids:
        all_rows = [row for row in all_rows if str(row.get("group_id")) in selected_group_ids]

    # Subgroup filter - same multi-select shape as Group above, but one level
    # more granular (ProductSubgroup / sales_productsubgroup, e.g. "BS 500ml"
    # under the "Basic Solution" group). Cascades off Group: once one or more
    # Groups are selected, the Subgroup options narrow to just those groups'
    # subgroups (mirrors how the Business selection cascades into Group's own
    # options above) - left showing every subgroup for the selected business
    # when no Group is picked yet. Scoped via product__business_id, not
    # ProductSubgroup's own (often-unset) business field - same reasoning as
    # the Group filter above.
    subgroup_qs = ProductSubgroup.objects.filter(product__business_id__in=table_business_ids)
    if selected_group_ids:
        subgroup_qs = subgroup_qs.filter(group_id__in=selected_group_ids)
    subgroup_options = list(subgroup_qs.order_by("name").values_list("id", "name").distinct())
    subgroup_option_ids = {str(sid) for sid, _ in subgroup_options}
    selected_subgroup_ids = {
        v for v in request.GET.getlist("period_subgroups") if v in subgroup_option_ids
    }
    if selected_subgroup_ids:
        all_rows = [row for row in all_rows if str(row.get("subgroup_id")) in selected_subgroup_ids]

    # KPI cards - derived straight from all_rows (Business/Group/Subgroup/Period/
    # Year/Month already applied above) rather than their own separate all-time
    # window, so the top stat tiles are scoped by the exact same filters as the
    # table instead of always covering every business regardless of what's
    # selected. Computed before the Discount Rate filter below, since that one's
    # a row-level table filter, not something a KPI aggregate should be gated by.
    cur_net_total = sum(float(row.get("cur_net") or 0) for row in all_rows)
    cur_gross_total = sum(float(row.get("cur_gross") or 0) for row in all_rows)
    cur_disc_total = sum(float(row.get("cur_disc") or 0) for row in all_rows)
    prev_net_total = sum(float(row.get("prev_net") or 0) for row in all_rows)
    yoy_growth_pct = (
        (cur_net_total - prev_net_total) / prev_net_total * 100 if prev_net_total else 0.0
    )
    blended_discount_pct = cur_disc_total / cur_gross_total * 100 if cur_gross_total else 0.0
    top_row = max(all_rows, key=lambda row: row.get("cur_net") or 0, default=None)
    top_product_net_value = (top_row.get("cur_net") or 0) if top_row else 0
    top_product_name = (top_row.get("product_name") or "") if top_row else ""
    top_product_share_pct = (
        float(top_product_net_value) / cur_net_total * 100 if cur_net_total else 0.0
    )
    kpis = {
        "yoy_growth_pct": yoy_growth_pct,
        "ytd_sales": cur_net_total,
        "top_product_share_pct": top_product_share_pct,
        "top_product_name": top_product_name,
        "top_product_net_value": top_product_net_value,
        "blended_discount_pct": blended_discount_pct,
    }

    # Discount Rate (%) range filter - a min/max pair instead of a single
    # exact value, since "% between 3 and 5" is the useful question here, not
    # "% is exactly 3.7".
    disc_rate_min = _parse_optional_float(request.GET.get("disc_rate_min"))
    disc_rate_max = _parse_optional_float(request.GET.get("disc_rate_max"))
    if disc_rate_min is not None:
        all_rows = [row for row in all_rows if (row.get("cur_disc_rate_pct") or 0) >= disc_rate_min]
    if disc_rate_max is not None:
        all_rows = [row for row in all_rows if (row.get("cur_disc_rate_pct") or 0) <= disc_rate_max]

    # The search box only narrows the table (matches analytics_dashboard's own
    # convention) - it doesn't touch the KPI cards or charts above, which stay
    # scoped to every accessible business regardless of what's typed here.
    # Filtered here in Python (not a DB query) since all_rows is the cached,
    # already-aggregated product list, not a queryset.
    query = request.GET.get("q", "").strip()
    if query:
        needle = query.lower()
        all_rows = [
            row for row in all_rows
            if needle in (row["product_name"] or "").lower()
            or needle in (row["product_code"] or "").lower()
        ]

    # Column sorting: click-to-sort on any numeric column, overriding the
    # default (current net value, descending) set by the DB query above.
    # sort_field_param/sort_dir_param stay None until a column has actually
    # been clicked - kept separate from the "effective" sort_field/sort_dir
    # below so Net Value (whose default already IS net-desc) still gets a
    # real 3-step cycle instead of colliding with the unclicked default.
    sort_field_param = request.GET.get("sort")
    if sort_field_param not in HOSPITAL_SALES_SORT_FIELDS:
        sort_field_param = None
    sort_dir_param = request.GET.get("dir")
    if sort_dir_param not in ("asc", "desc"):
        sort_dir_param = None

    sort_field = sort_field_param or "net"
    sort_dir = sort_dir_param or "desc"
    if not (sort_field == "net" and sort_dir == "desc"):
        sort_key = HOSPITAL_SALES_SORT_FIELDS[sort_field]
        if sort_key in HOSPITAL_SALES_SORT_TEXT_FIELDS:
            all_rows = sorted(all_rows, key=lambda row: (row[sort_key] or "").lower(), reverse=(sort_dir == "desc"))
        elif sort_key in HOSPITAL_SALES_SORT_DATE_FIELDS:
            all_rows = sorted(all_rows, key=lambda row: row[sort_key] or date.min, reverse=(sort_dir == "desc"))
        else:
            all_rows = sorted(all_rows, key=lambda row: row[sort_key] or 0, reverse=(sort_dir == "desc"))

    # Each header cycles through 3 states on repeated clicks: descending ->
    # ascending -> back to the original (unsorted) view - rather than just
    # flipping forever between the two directions.
    sort_next_field = {}
    sort_next_dirval = {}
    for field in HOSPITAL_SALES_SORT_FIELDS:
        if sort_field_param != field:
            sort_next_field[field], sort_next_dirval[field] = field, "desc"
        elif sort_dir_param == "desc":
            sort_next_field[field], sort_next_dirval[field] = field, "asc"
        else:
            sort_next_field[field], sort_next_dirval[field] = None, None

    page_size = _page_size(request, options=HOSPITAL_SALES_PAGE_SIZE_OPTIONS)
    paginator = Paginator(all_rows, max(len(all_rows), 1) if page_size == "all" else page_size)
    page_obj = paginator.get_page(request.GET.get("page"))

    today = timezone.localdate()
    return {
        "kpis": kpis,
        # Every row matching the current filters/sort, before pagination -
        # the table itself only needs the current page (table_rows below),
        # but export needs the full matching set regardless of page size.
        "all_rows": all_rows,
        "table_rows": page_obj.object_list,
        "page_obj": page_obj,
        "paginator": paginator,
        "elided_page_range": list(
            paginator.get_elided_page_range(page_obj.number, on_each_side=1, on_ends=1)
        ),
        "query": query,
        "page_size": page_size,
        "page_size_options": HOSPITAL_SALES_PAGE_SIZE_OPTIONS,
        "period_year": period_year,
        "period_month": period_month,
        "period_mode": period_mode,
        "period_years": list(range(HOSPITAL_SALES_START_YEAR, today.year + 1)),
        "period_year_options": [(y, str(y)) for y in range(HOSPITAL_SALES_START_YEAR, today.year + 1)],
        "period_months": [
            (m, calendar.month_name[m]) for m in range(1, 13)
            if period_year < today.year or m <= today.month
        ],
        "period_mode_options": [("ytd", "YTD"), ("mtd", "MTD")],
        "period_business": period_business,
        "table_business_ids": table_business_ids,
        "period_business_options": [
            (section["business_code"], section["business_label"]) for section in business_sections
        ],
        "period_business_options_all": (
            [("all", label_all)]
            + [(section["business_code"], section["business_label"]) for section in business_sections]
        ),
        "period_month_label": calendar.month_name[period_month],
        "period_mode_label": period_mode.upper(),
        "period_business_label": (
            label_all if period_business == "all"
            else label_by_business_id.get(
                next((s["business_id"] for s in business_sections if s["business_code"] == period_business), None),
                period_business,
            )
        ),
        "period_year_reset_url": _query_without(request, "period_year"),
        "period_month_reset_url": _query_without(request, "period_month"),
        "period_mode_reset_url": _query_without(request, "period_mode"),
        "period_business_reset_url": _query_without(request, "period_business"),
        "period_group_options": [(str(gid), name) for gid, name in group_options],
        "period_groups": selected_group_ids,
        "period_groups_label": (
            label_all if not selected_group_ids
            else (
                {str(gid): name for gid, name in group_options}.get(
                    next(iter(selected_group_ids)), next(iter(selected_group_ids))
                )
                if len(selected_group_ids) == 1
                else f"{len(selected_group_ids)} {label_selected_suffix}"
            )
        ),
        "period_groups_reset_url": _query_without(request, "period_groups"),
        "period_subgroup_options": [(str(sid), name) for sid, name in subgroup_options],
        "period_subgroups": selected_subgroup_ids,
        "period_subgroups_label": (
            label_all if not selected_subgroup_ids
            else (
                {str(sid): name for sid, name in subgroup_options}.get(
                    next(iter(selected_subgroup_ids)), next(iter(selected_subgroup_ids))
                )
                if len(selected_subgroup_ids) == 1
                else f"{len(selected_subgroup_ids)} {label_selected_suffix}"
            )
        ),
        "period_subgroups_reset_url": _query_without(request, "period_subgroups"),
        "disc_rate_min": "" if disc_rate_min is None else disc_rate_min,
        "disc_rate_max": "" if disc_rate_max is None else disc_rate_max,
        "disc_rate_label": (
            label_disc_rate_any if disc_rate_min is None and disc_rate_max is None
            else f"≥{disc_rate_min:g}%" if disc_rate_max is None
            else f"≤{disc_rate_max:g}%" if disc_rate_min is None
            else f"{disc_rate_min:g}–{disc_rate_max:g}%"
        ),
        "disc_rate_reset_url": _query_without(request, "disc_rate_min", "disc_rate_max"),
        "reset_all_filters_url": _query_without(
            request,
            "period_business", "period_groups", "period_subgroups", "period_mode",
            "period_year", "period_month", "disc_rate_min", "disc_rate_max",
        ),
        "sort_field": sort_field,
        "sort_dir": sort_dir,
        # Distinct from sort_field/sort_dir above (which always resolve to
        # "net"/"desc" for actually ordering rows) - this stays None until a
        # column has really been clicked, so Net Value's arrow can go back to
        # neutral on the 3rd click instead of always showing active-desc.
        "sort_field_active": sort_field_param,
        "sort_dir_active": sort_dir_param,
        "sort_next_field": sort_next_field,
        "sort_next_dirval": sort_next_dirval,
    }


def _hospital_sales_ajax_payload(request, overview, growth_pie):
    # Confirming a chart's year/business filter or paging the table both used
    # to submit/navigate the whole page - a full HTML reload, Tailwind's
    # runtime JIT CSS compiler re-running, and every Chart.js instance being
    # torn down and rebuilt, even though the server-side query itself is fast
    # (~85ms). Return just the changed pieces instead: the table fragment
    # (unaffected by chart filters) and the Trend/Growth/Pie series for
    # whichever one business is currently selected - the existing
    # period-toggle JS already knows how to push new labels/data into a live
    # Chart.js instance.
    language = getattr(request, "LANGUAGE_CODE", None) or get_language()
    t = get_module_translations("hospital_sales_dashboard", language)
    trend_prefix = t.get(
        "chart_trend_subtitle", "Annual sales performance and historical revenue trajectory"
    )
    of_word = t.get("label_of", "of")

    growth_pie_payload = None
    if growth_pie:
        gp_section = growth_pie["section"]
        subtitle = (
            f"{trend_prefix} {gp_section['trend_years'][0]}–{gp_section['trend_years'][-1]}"
            f" {of_word} {growth_pie['business_label']}"
        )
        growth_pie_payload = {
            "business": growth_pie["business"],
            "business_label": growth_pie["business_label"],
            "trend": {
                "annual": {"labels": gp_section["trend_years"], "data": gp_section["trend_values"]},
                "quarterly": {"labels": gp_section["quarter_labels"], "data": gp_section["quarter_values"]},
                "subtitle": subtitle,
                "field": gp_section["trend_field"],
                "selected_years": gp_section["selected_trend_years"],
                "reset_url": gp_section["trend_reset_url"],
            },
            "growth": {
                "annual": {"labels": gp_section["growth_labels"], "data": gp_section["growth_values"]},
                "quarterly": {
                    "labels": gp_section["growth_quarterly_labels"],
                    "datasets": gp_section["growth_quarterly_datasets"],
                },
                "field": gp_section["growth_field"],
                "selected_years": gp_section["selected_growth_years"],
                "reset_url": gp_section["growth_reset_url"],
            },
            "group_pie": {
                "distribution": gp_section["group_distribution"],
                "year": gp_section["group_pie_year"],
                "field": gp_section["group_pie_field"],
                "reset_url": gp_section["group_pie_reset_url"],
            },
        }

    render_context = {"overview": overview, "t": t}
    filters_html = render_to_string("html_dashboard/hospital_sales_filters.html", render_context, request=request)
    kpis_html = render_to_string("html_dashboard/hospital_sales_kpis.html", render_context, request=request)
    table_html = render_to_string("html_dashboard/hospital_sales_table.html", render_context, request=request)
    return {
        "filters_html": filters_html,
        "kpis_html": kpis_html,
        "table_html": table_html,
        "growth_pie": growth_pie_payload,
    }


@login_required
def hospital_sales_dashboard(request, pk):
    hospital = get_object_or_404(Hospital.nondeleted_objects, pk=pk)

    allowed_business_ids = get_allowed_business_ids(request.user)
    business_list = _hospital_sales_businesses(allowed_business_ids)
    table_business_sections = [
        {"business_id": business_id, "business_code": business_code, "business_label": business_label}
        for business_id, business_code, business_label in business_list
    ]
    overview = _hospital_sales_overview(table_business_sections, request, hospital.customer_id)
    growth_pie = _hospital_growth_pie_overview(
        overview["table_business_ids"], overview["period_business"], overview["period_business_label"],
        request, hospital.customer_id,
    )

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse(_hospital_sales_ajax_payload(request, overview, growth_pie))

    next_url = request.GET.get("next")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        back_url = next_url
    else:
        back_url = reverse("crm:hospital_profile", kwargs={"pk": hospital.pk})

    context = {
        "breadcrumbs": _crm_breadcrumbs(request),
        "hospital": hospital,
        "back_url": back_url,
        "growth_pie": growth_pie,
        "overview": overview,
        "title": "Sales Dashboard",
    }
    return render(request, "html_dashboard/hospital_sales_dashboard.html", context)


@login_required
def hospital_sales_product_suggest(request, pk):
    # Suggestions only - like hcp_suggest below, this never touches the table
    # itself, so typing doesn't act as a live filter until a suggestion is
    # actually picked (or the search is submitted outright).
    hospital = get_object_or_404(Hospital.nondeleted_objects, pk=pk)
    business_ids = [
        business_id
        for business_id, _, _ in _hospital_sales_businesses(get_allowed_business_ids(request.user))
    ]
    # Reuses the same cached product list the dashboard's own table is built
    # from, rather than a fresh query, so typing here never has to touch the
    # 4.2M-row SellingOut table directly.
    all_rows = _company_sales_kpis_and_products(business_ids, hospital.customer_id)["product_rows"]

    query = request.GET.get("q", "").strip()
    suggestions = []
    if query:
        needle = query.lower()
        seen = set()
        for row in all_rows:
            name = row["item__product__name"]
            if name and needle in name.lower() and name not in seen:
                seen.add(name)
                suggestions.append(name)
            if len(suggestions) == 10:
                break
        suggestions.sort()
    return JsonResponse({"suggestions": suggestions})


def _hospital_sales_export_rows(request, hospital):
    # Export honors every filter the table itself has - Business, Group,
    # Period (YTD/MTD + Year/Month), Discount Rate range, search and sort -
    # and covers every matching row regardless of pagination/page size, so
    # what's exported matches what's currently shown on screen, just without
    # the "Show N entries" cap. Reuses _hospital_sales_overview (the exact
    # same function the table itself is built from) instead of a separate
    # all-time query, so the two can never drift out of sync.
    businesses = _hospital_sales_businesses(get_allowed_business_ids(request.user))
    business_sections = [
        {"business_id": business_id, "business_code": business_code, "business_label": business_label}
        for business_id, business_code, business_label in businesses
    ]
    overview = _hospital_sales_overview(business_sections, request, hospital.customer_id)

    for index, row in enumerate(overview["all_rows"], start=1):
        yield [
            index,
            row["product_name"],
            row["product_code"],
            row["business_label"],
            row["group_name"],
            row["subgroup_name"],
            row["last_sale_date"].strftime("%b %Y") if row["last_sale_date"] else "-",
            row["cur_qty"],
            row["qty_growth_pct"],
            float(row["cur_gross"]),
            row["gross_growth_pct"],
            float(row["cur_disc"]),
            row["disc_growth_pct"],
            row["cur_disc_rate_pct"],
            float(row["cur_net"]),
            row["net_growth_pct"],
            float(row["cur_hjp"]),
            row["hjp_growth_pct"],
        ]


@login_required
def hospital_sales_export_csv(request, pk):
    hospital = get_object_or_404(Hospital.nondeleted_objects, pk=pk)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="sales-dashboard.csv"'

    writer = csv.writer(response)
    writer.writerow(HOSPITAL_SALES_EXPORT_HEADERS)
    for row in _hospital_sales_export_rows(request, hospital):
        writer.writerow(row)
    return response


@login_required
def hospital_sales_export_excel(request, pk):
    hospital = get_object_or_404(Hospital.nondeleted_objects, pk=pk)
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Sales")
    sheet.append(HOSPITAL_SALES_EXPORT_HEADERS)
    for row in _hospital_sales_export_rows(request, hospital):
        sheet.append(row)

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="sales-dashboard.xlsx"'
    workbook.save(response)
    return response


@login_required
def hcp_suggest(request):
    # istartswith (not the list's icontains) so this can use the crm_doctor_active_name_idx
    # b-tree index - a leading-wildcard icontains scan across all ~280k doctors was the
    # actual cause of suggestions feeling slow/unresponsive while typing.
    doctors, query, *_ = _filtered_doctors(request, search_lookup="istartswith")

    suggestions = []
    if query:
        suggestions = list(
            doctors.values_list("name", flat=True).distinct().order_by("name")[:10]
        )
    return JsonResponse({"suggestions": suggestions})


@login_required
def analytics_dashboard(request):
    context = _filter_context(request)
    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        # Table pagination only ever changes which 10 rows are shown - the
        # map/charts above it don't depend on the page number, so skip
        # recomputing them entirely for this request.
        return render(request, "html_dashboard/analytics_table.html", context)

    # Stats/map/charts are scoped to Filter (specialization/province) only - the
    # search box lives above the table now and should only narrow the table,
    # not the aggregate numbers above it.
    doctors, *_ = _filtered_doctors(request, include_search=False)

    # One conditional-aggregation query instead of three separate .count() scans
    # over the ~280k-row Doctor table.
    doctor_counts = doctors.aggregate(
        total=Count("id"),
        active=Count("id", filter=Q(status=1)),
        inactive=Count("id", filter=Q(status=0)),
    )
    total = doctor_counts["total"]
    active = doctor_counts["active"]
    inactive = doctor_counts["inactive"]

    # Likewise, one query for both DoctorPlace-derived counts instead of two.
    place_counts = DoctorPlace.objects.filter(doctor__in=doctors).aggregate(
        facilities=Count("place_desc", filter=~Q(place_desc=""), distinct=True),
        regions=Count("province", distinct=True),
    )
    facilities = place_counts["facilities"] or 0
    regions = place_counts["regions"] or 0

    # Each chart also has its own dedicated filter, independent of the global
    # Filter button above - it only narrows what that one chart displays.
    selected_map_provinces = request.GET.getlist("map_province")
    selected_chart_places = request.GET.getlist("chart_places")
    selected_chart_specialities = request.GET.getlist("chart_specialities")
    selected_chart_education = request.GET.getlist("chart_education")
    place_options, education_options = _chart_filter_options()

    province_rows = (
        DoctorPlace.objects.filter(doctor__in=doctors, province__isnull=False)
        .values("province__name", "province__latitude", "province__longitude")
        .annotate(doctor_count=Count("doctor", distinct=True))
        .order_by("-doctor_count")
    )
    if selected_map_provinces:
        province_rows = province_rows.filter(province__name__in=selected_map_provinces)
    province_data = [
        {
            "name": row["province__name"],
            "lat": float(row["province__latitude"]),
            "lng": float(row["province__longitude"]),
            "count": row["doctor_count"],
        }
        for row in province_rows
    ]

    places_qs = (
        DoctorPlace.objects.filter(doctor__in=doctors)
        .exclude(place_desc="")
        .values("place_desc")
        .annotate(doctor_count=Count("doctor", distinct=True))
        .order_by("-doctor_count")
    )
    places_qs = places_qs.filter(place_desc__in=selected_chart_places) if selected_chart_places else places_qs[:8]
    top_places = [
        {"label": row["place_desc"], "count": row["doctor_count"]} for row in places_qs
    ]

    specialities_qs = (
        DoctorSpeciality.objects.filter(doctor__in=doctors)
        .exclude(speciality_desc="")
        .values("speciality_desc")
        .annotate(doctor_count=Count("doctor", distinct=True))
        .order_by("-doctor_count")
    )
    specialities_qs = (
        specialities_qs.filter(speciality_desc__in=selected_chart_specialities)
        if selected_chart_specialities
        else specialities_qs[:8]
    )
    top_specialities = [
        {"label": row["speciality_desc"], "count": row["doctor_count"]}
        for row in specialities_qs
    ]

    education_qs = (
        DoctorEducation.objects.filter(doctor__in=doctors)
        .exclude(institution__isnull=True)
        .exclude(institution="")
        .values("institution")
        .annotate(doctor_count=Count("doctor", distinct=True))
        .order_by("-doctor_count")
    )
    education_qs = (
        education_qs.filter(institution__in=selected_chart_education)
        if selected_chart_education
        else education_qs[:8]
    )
    top_education = [
        {"label": row["institution"], "count": row["doctor_count"]}
        for row in education_qs
    ]

    context.update({
        "total_count": total,
        "active_count": active,
        "inactive_count": inactive,
        "facility_count": facilities,
        "region_count": regions,
        "province_data": province_data,
        "top_places": top_places,
        "top_specialities": top_specialities,
        "top_education": top_education,
        "place_options": place_options,
        "education_options": education_options,
        "selected_map_provinces": selected_map_provinces,
        "selected_chart_places": selected_chart_places,
        "selected_chart_specialities": selected_chart_specialities,
        "selected_chart_education": selected_chart_education,
        "title": "Doctor Dashboard",
    })
    return render(request, "html_dashboard/analytics_dashboard.html", context)


def _related_first_map(queryset, value_field):
    """Build {doctor_id: value} using the first related row per doctor (by pk),
    matching the semantics of RelatedManager.first(). These related tables are
    small (a few thousand rows) compared to Doctor (280k+), so it's cheaper to
    load them once into a dict than to prefetch per-row across the whole export.
    """
    mapping = {}
    for doctor_id, value in queryset.order_by("doctor_id", "pk").values_list("doctor_id", value_field):
        if doctor_id not in mapping:
            mapping[doctor_id] = value
    return mapping


def _export_rows(request):
    doctors, *_ = _filtered_doctors(request)

    education_map = _related_first_map(
        DoctorEducation.objects.exclude(institution__isnull=True).exclude(institution=""),
        "institution",
    )
    place_map = _related_first_map(
        DoctorPlace.objects.exclude(place_desc=""),
        "place_desc",
    )

    rows = doctors.values_list("id", "name", "status", "license", "start_year", "start_month")
    for index, (doctor_id, name, status, license_no, start_year, start_month) in enumerate(
        rows.iterator(chunk_size=5000), start=1
    ):
        yield [
            index,
            name,
            "Active" if status == 1 else "Inactive",
            license_no or "-",
            start_year if start_year is not None else "-",
            start_month if start_month is not None else "-",
            education_map.get(doctor_id, "-"),
            place_map.get(doctor_id, "-"),
        ]


@login_required
def export_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="healthcare_professionals.csv"'

    writer = csv.writer(response)
    writer.writerow(EXPORT_HEADERS)
    for row in _export_rows(request):
        writer.writerow(row)
    return response


@login_required
def export_excel(request):
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Healthcare Professionals")
    sheet.append(EXPORT_HEADERS)
    for row in _export_rows(request):
        sheet.append(row)

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="healthcare_professionals.xlsx"'
    workbook.save(response)
    return response


def _hospital_export_rows(request):
    hospitals, *_ = _filtered_hospitals(request)
    for index, hospital in enumerate(hospitals.iterator(chunk_size=1000), start=1):
        yield [
            index,
            hospital.display_name,
            hospital.hospitaltype.name if hospital.hospitaltype_id else "-",
            hospital.hospitalclass.name if hospital.hospitalclass_id else "-",
            hospital.regency.name if hospital.regency_id else (hospital.raw_city or "-"),
            hospital.province.name if hospital.province_id else (hospital.raw_province or "-"),
        ]


@login_required
def hospital_export_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="hospitals.csv"'

    writer = csv.writer(response)
    writer.writerow(HOSPITAL_EXPORT_HEADERS)
    for row in _hospital_export_rows(request):
        writer.writerow(row)
    return response


@login_required
def hospital_export_excel(request):
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Hospitals")
    sheet.append(HOSPITAL_EXPORT_HEADERS)
    for row in _hospital_export_rows(request):
        sheet.append(row)

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = 'attachment; filename="hospitals.xlsx"'
    workbook.save(response)
    return response
