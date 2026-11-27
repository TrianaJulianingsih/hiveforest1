from django.shortcuts import redirect, render
from django.contrib.auth.decorators import login_required
from apps.sales.models.territory_models import SalesRegion, RegionProvince, SalesArea, AreaRegency, TerritoryAssignment, TerritoryAssignmentHistory
from apps.sales.models.customer_models import Customer, CustomerType
from apps.sales.views.product_assignment_views import build_product_group_assignment_context, _position_business_map
from apps.base.models.location_models import Island, Province, Regency, RegencyType
from apps.humancapital.models.business_models import Business
from apps.humancapital.models.structure_models import Organization, Assignment, Position
from apps.humancapital.utils import (
    get_user_site_id,
    get_user_assignment,
)
from apps.sales.territory_access import (
    TITLE_MR,
    TITLE_NSM,
    can_access_area_matrix,
    can_access_region_matrix,
    can_edit_area_matrix,
    can_edit_region_matrix,
    can_manage_territory_assignments,
    get_user_assignment_position_scope,
    get_user_title_code,
    has_full_territory_access,
    region_matrix_admin_business_codes,
)
from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.http import JsonResponse, HttpResponseBadRequest, HttpResponseForbidden
from django.views.decorators.http import require_POST
from django.utils.text import slugify
from django.utils.timezone import now
from django.urls import reverse
from datetime import datetime
from collections import defaultdict
import json
import re

from uuid import uuid4
from django.db import transaction

from apps.base.services.system_log_service import SystemLogService
from apps.base.models.system_log_models import LogAction

TERRITORY_MATRIX_PAGE_SIZE = 500


def _natural_key(text):
    """Sort key that puts R2 before R10 and SM 2 before SM 10."""
    return [
        int(part) if part.isdigit() else part.lower()
        for part in re.split(r"(\d+)", text or "")
    ]


@login_required
def region_matrix_view(request):
    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="Sales",
        feature="Region Province Matrix",
        description="User accessed Region Province Matrix view.",
        status="SUCCESS",
        log_type="SYSTEM",
    )

    user_site_id = get_user_site_id(request.user)
    is_admin = request.user.is_superuser or request.user.is_staff
    can_edit_effective_date = can_edit_region_matrix(request.user)

    if not can_access_region_matrix(request.user):
        return HttpResponseForbidden("Permission denied.")

    provinces = Province.objects.select_related("island").order_by(
        "code", "island__name"
    )
    regions = SalesRegion.objects.filter(deleted=False, status=1).select_related("business")

    regionprovinces = RegionProvince.objects.select_related(
        "province", "region"
    ).order_by("province_id", "region_id", "-id")

    user_scope = get_user_region_scope(request.user)
    if user_scope is not None:
        provinces = user_scope["provinces"].select_related("island").order_by(
            "code", "island__name"
        )
        regions = user_scope["regions"].select_related("business")
        regionprovinces = regionprovinces.filter(
            region__in=regions,
            province__in=provinces,
        )

    active_map = {}
    for rp in regionprovinces:
        key = (rp.province_id, rp.region_id)
        if key not in active_map:
            active_map[key] = rp

    # The header regroups adjacent columns by business. Natural order keeps
    # R2 before R10; regions without a position (e.g. Oncology) go last.
    regions = sorted(
        regions,
        key=lambda region: (
            region.business_id or 0,
            region.position_id is None,
            _natural_key(region.shortname),
        ),
    )
    for region in regions:
        name = region.shortname.strip()
        region.display_shortname = (
            name.replace(" West", "").replace(" East", "").strip()
        )

    shared_province_ids = (
        RegionProvince.objects.filter(status=1, deleted=False, region__in=regions)
        .values("province")
        .annotate(total=Count("id"))
        .filter(total__gt=1)
        .values_list("province", flat=True)
    )

    context = {
        "provinces": provinces,
        "regions": regions,
        "active_map": active_map,
        "shared_province_ids": shared_province_ids,
        "is_admin": is_admin,
        "can_edit_effective_date": can_edit_effective_date,
        "can_edit_mapping": can_edit_region_matrix(request.user),
        "user_site_id": user_site_id,
    }
    return render(request, "sales/territory/region_matrix.html", context)


def parse_date(val):
    if not val:
        return None
    try:
        return datetime.strptime(val, "%Y-%m-%d").date()
    except ValueError:
        return None


def get_user_region_scope(user):
    """Return the region scope, None for full access, or empty querysets."""
    def empty_scope():
        return {
            "islands": Island.objects.none(),
            "provinces": Province.objects.none(),
            "businesses": Organization.objects.none(),
            "organizations": Organization.objects.none(),
            "regions": SalesRegion.objects.none(),
            "areas": SalesArea.objects.none(),
            "regencies": Regency.objects.none(),
        }

    if user.is_superuser:
        return None

    admin_business_codes = region_matrix_admin_business_codes(user)
    if admin_business_codes:
        # Sales Admin maps provinces for the whole business, including provinces
        # not mapped to any of its regions yet.
        scope = _build_user_region_scope(
            SalesRegion.objects.filter(
                business__code__in=admin_business_codes,
                deleted=False,
                status=1,
            ).select_related("business", "position")
        )
        scope["provinces"] = Province.objects.all()
        scope["islands"] = Island.objects.all()
        return scope

    assignment = get_user_assignment(user)

    if assignment and get_user_title_code(user) == TITLE_NSM:
        regions = SalesRegion.objects.filter(
            position__in=get_user_assignment_position_scope(user),
            deleted=False,
            status=1,
        ).select_related("business", "position")
        return _build_user_region_scope(regions)

    if user.is_staff:
        return None

    user_site_id = get_user_site_id(user)

    if user_site_id == 1:
        return None

    if not assignment or not assignment.position:
        return empty_scope()

    regions = SalesRegion.objects.filter(
        position=assignment.position,
        deleted=False,
        status=1,
    ).select_related("business", "position")

    return _build_user_region_scope(regions)


def _build_user_region_scope(regions):
    """Derive the remaining matrix scope from explicitly scoped SalesRegions."""

    region_ids = regions.values_list("id", flat=True)

    active_region_mappings = RegionProvince.objects.filter(
        region_id__in=region_ids,
        deleted=False,
        status=1,
    )
    province_ids = active_region_mappings.values_list(
        "province_id", flat=True
    ).distinct()
    provinces = Province.objects.filter(id__in=province_ids)
    island_ids = provinces.values_list("island_id", flat=True).distinct()

    areas = SalesArea.objects.filter(
        region__in=regions,
        deleted=False,
        status=1,
    )
    regency_ids = AreaRegency.objects.filter(
        area__in=areas,
        deleted=False,
        status=1,
    ).values_list("regency_id", flat=True).distinct()

    organization_ids = (
        Position.objects.filter(id__in=regions.values_list("position_id", flat=True))
        .exclude(organization_id__isnull=True)
        .values_list("organization_id", flat=True)
        .distinct()
    )

    return {
        "islands": Island.objects.filter(id__in=island_ids),
        "provinces": provinces,
        "businesses": Business.objects.filter(
            id__in=regions.values_list("business_id", flat=True).distinct()
        ),
        "organizations": Organization.objects.filter(id__in=organization_ids),
        "regions": regions,
        "areas": areas,
        "regencies": Regency.objects.filter(id__in=regency_ids),
    }


def _reserve_slug(model, desired_slug):
    """Ensure `desired_slug` is free for new record by renaming existing records
    that currently use the same base slug. Old records will be renamed to
    desired_slug-1, desired_slug-2, ... in order of ascending id (oldest first).

    This is done inside a transaction and uses temporary uuids to avoid
    intermediate unique constraint collisions.

    Returns the desired_slug (for convenience).
    """
    # Quick exit if no conflicts
    conflicts = model.objects.filter(slug__startswith=desired_slug).order_by('id')
    if not conflicts.exists():
        return desired_slug

    pks = [c.pk for c in conflicts]

    with transaction.atomic():
        # Temporarily rename all conflicting slugs to unique tmp values
        tmp_map = {}
        for pk in pks:
            obj = model.objects.select_for_update().get(pk=pk)
            tmp = f"__tmp__{uuid4().hex}"
            obj.slug = tmp
            obj.save(update_fields=['slug'])
            tmp_map[pk] = tmp

        # Reassign stable numeric suffixes starting at 1 for oldest first
        for idx, pk in enumerate(pks, start=1):
            obj = model.objects.get(pk=pk)
            obj.slug = f"{desired_slug}-{idx}"
            obj.save(update_fields=['slug'])

    return desired_slug


def is_area_mapping_in_user_scope(user, area, regency):
    scope = get_user_region_scope(user)
    if scope is None:
        return True

    return (
        scope["regions"].filter(id=area.region_id).exists()
        and scope["provinces"].filter(id=regency.province_id).exists()
    )


@login_required
@require_POST
@transaction.atomic
def region_matrix_update(request):
    province_id = request.POST.get("province_id")
    region_id = request.POST.get("region_id")
    action = request.POST.get("action")
    is_admin = request.user.is_superuser or request.user.is_staff
    can_edit_effective_date = can_edit_region_matrix(request.user)

    # Allow Admin, HO and RM
    if not can_edit_region_matrix(request.user):
        return HttpResponseForbidden("Permission denied.")

    if not province_id or not region_id:
        return HttpResponseBadRequest("Missing required data.")

    if action not in {"save", "inactive", "delete"}:
        return HttpResponseBadRequest("Invalid action.")

    # Non-admin is not permitted to perform the inactive action; a Sales Admin
    # owns its business's mapping, so it may.
    if action == "inactive" and not (
        is_admin or region_matrix_admin_business_codes(request.user)
    ):
        return HttpResponseBadRequest("Permission denied.")

    effective_date = parse_date(request.POST.get("effective"))
    terminated_date = parse_date(request.POST.get("terminated"))

    # Validate dates only when a non-empty value is submitted
    if can_edit_effective_date and ("effective" in request.POST and request.POST.get("effective") != "") and not effective_date:
        return HttpResponseBadRequest("Invalid effective date format.")
    if ("terminated" in request.POST and request.POST.get("terminated") != "") and not terminated_date:
        return HttpResponseBadRequest("Invalid terminated date format.")

    try:
        province = Province.objects.get(id=province_id)
        region = SalesRegion.objects.get(id=region_id)
    except (Province.DoesNotExist, SalesRegion.DoesNotExist):
        return HttpResponseBadRequest("Province or Region not found.")

    scope = get_user_region_scope(request.user)
    if scope is not None and (
        not scope["regions"].filter(id=region.id).exists()
        or not scope["provinces"].filter(id=province.id).exists()
    ):
        return HttpResponseForbidden("Province or Region is outside your scope.")

    mapping = (
        RegionProvince.objects.filter(province=province, region=region)
        .order_by("-id")
        .first()
    )
    if not mapping:
        if action != "save":
            return HttpResponseBadRequest("Mapping not found.")
        # Creating a new mapping requires a non-empty effective date field
        if not ("effective" in request.POST and request.POST.get("effective") != "") or not effective_date:
            return HttpResponseBadRequest(
                "Mapping not found and no effective date provided."
            )

        desired_slug = region.slug + "-" + province.shortname.lower()
        try:
            _reserve_slug(RegionProvince, desired_slug)
        except Exception:
            # best-effort: if reserve fails, append uuid to avoid blocking
            desired_slug = desired_slug + "-" + uuid4().hex[:8]

        mapping = RegionProvince.objects.create(
            slug=desired_slug,
            province_id=province_id,
            region_id=region_id,
            effective=effective_date,
            status=1,
            cat=now(),
            cby_id=request.user,
        )
        SystemLogService.log(
            request=request,
            action=LogAction.CREATE,
            module="Sales",
            feature="Region Province Matrix",
            description=f"Created mapping for Province {province.name} and Region {region.name}.",
            obj=mapping,
            status="SUCCESS",
            log_type="SYSTEM",
        )
        return JsonResponse({"status": "created"})

    old_effective = mapping.effective
    old_terminated = mapping.terminated
    if action in {"inactive", "delete"}:
        # Deactivate existing record (history)
        mapping.status = 0
        mapping.uat = now()
        mapping.uby = request.user
        if action == "delete":
            mapping.dat = now()
            mapping.dby = request.user
        mapping.save()

        # Create new inactive record mirroring the mapping but with status=0
        desired_slug = region.slug + "-" + province.shortname.lower()
        try:
            _reserve_slug(RegionProvince, desired_slug)
        except Exception:
            desired_slug = desired_slug + "-" + uuid4().hex[:8]

        new_mapping = RegionProvince.objects.create(
            slug=desired_slug,
            province_id=province_id,
            region_id=region_id,
            effective=None,
            terminated=None,
            status=0,
            cat=now(),
            cby_id=request.user,
        )
        SystemLogService.log(
            request=request,
            action=LogAction.DELETE if action == "delete" else LogAction.UPDATE,
            module="Sales",
            feature="Region Province Matrix",
            description=f"Inactivated mapping for Province {province.name} and Region {region.name}.",
            obj=new_mapping,
            status="SUCCESS",
            log_type="SYSTEM",
        )
        return JsonResponse({"status": "inactivated"})
    else:
        # Versioning: deactivate current active record, then insert new record
        # Determine new values
        new_effective = old_effective
        # Only update effective when user provided a non-empty value
        if can_edit_effective_date and ("effective" in request.POST and request.POST.get("effective") != ""):
            new_effective = effective_date

        new_terminated = old_terminated
        # An emptied field clears the date (re-activates the mapping).
        if "terminated" in request.POST:
            new_terminated = terminated_date

        # New record status: terminated -> 0, else 1
        new_status = 0 if new_terminated else 1

        # If new record will be active, ensure an effective date was provided
        if new_status == 1 and not new_effective:
            return HttpResponseBadRequest("Effective date required for activation.")

        mapping.status = 0
        mapping.uat = now()
        mapping.uby = request.user
        mapping.save()

        desired_slug = region.slug + "-" + province.shortname.lower()
        try:
            _reserve_slug(RegionProvince, desired_slug)
        except Exception:
            desired_slug = desired_slug + "-" + uuid4().hex[:8]

        new_mapping = RegionProvince.objects.create(
            slug=desired_slug,
            province_id=province_id,
            region_id=region_id,
            effective=new_effective,
            terminated=new_terminated,
            status=new_status,
            cat=now(),
            cby_id=request.user,
        )


    SystemLogService.log(
        request=request,
        action=LogAction.UPDATE,
        module="Sales",
        feature="Region Province Matrix",
        description=f"Updated mapping for Province {province.name} and Region {region.name}.",
        obj=new_mapping,
        status="SUCCESS",
        log_type="SYSTEM",
    )

    return JsonResponse({"status": "ok"})




@login_required
def area_matrix_view(request):
    if not can_access_area_matrix(request.user):
        return HttpResponseForbidden("Permission denied.")

    user_site_id = get_user_site_id(request.user)
    is_admin = request.user.is_superuser or request.user.is_staff
    
    region_scope = get_user_region_scope(request.user)

    if region_scope is None:
        # Full access user: can see all options
        islands = Island.objects.order_by("code")
        provinces = Province.objects.order_by("code")
        businesses = Business.objects.filter(region_business__isnull=False).distinct().order_by("name")
        organization_ids = (
            SalesRegion.objects.exclude(position__organization_id__isnull=True)
            .values_list("position__organization_id", flat=True)
            .distinct()
        )
        organizations = Organization.objects.filter(id__in=organization_ids).distinct().order_by("name")
        regions = SalesRegion.objects.order_by("code")
    else:
        # Filtered access user: restricted to their assigned regions/provinces/organizations
        islands = region_scope["islands"].order_by("code")
        provinces = region_scope["provinces"].order_by("code")
        businesses = region_scope["businesses"].distinct().order_by("name")
        organizations = region_scope["organizations"].distinct().order_by("name")
        regions = region_scope["regions"].order_by("code")
    
    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="Sales",
        feature="Area Regency Matrix",
        description="User accessed Area Regency Matrix view.",
        status="SUCCESS",
        log_type="SYSTEM",
    )
    
    regencies = Regency.objects.order_by("code")
    areas = SalesArea.objects.filter(region__in=regions).order_by("code")
    # Keep the newest mapping for each Regency and Area pair.
    active_map = {}
    area_mappings_qs = (
        AreaRegency.objects.select_related("regency", "area").order_by("regency_id", "area_id", "-id")
    )
    for mapping in area_mappings_qs:
        key = (mapping.regency_id, mapping.area_id)
        if key not in active_map:
            active_map[key] = mapping
    shared_regency_ids = (
        AreaRegency.objects.filter(status=1)
        .values("regency")
        .annotate(total=Count("id"))
        .filter(total__gt=1)
        .values_list("regency", flat=True)
    )

    selected_island_ids = []
    selected_province_ids = []
    selected_business_ids = []
    selected_organization_ids = []
    selected_region_ids = []

    if request.method == "POST":
        try:
            selected_island_ids = list(
                map(
                    int,
                    request.POST.getlist("island[]") or request.POST.getlist("island"),
                )
            )
            selected_province_ids = list(
                map(
                    int,
                    request.POST.getlist("province[]")
                    or request.POST.getlist("province"),
                )
            )
            selected_business_ids = list(
                map(
                    int,
                    request.POST.getlist("business[]")
                    or request.POST.getlist("business"),
                )
            )
            selected_organization_ids = list(
                map(
                    int,
                    request.POST.getlist("organization[]")
                    or request.POST.getlist("organization"),
                )
            )
            selected_region_ids = list(
                map(
                    int,
                    request.POST.getlist("region[]") or request.POST.getlist("region"),
                )
            )
        except ValueError:
            pass

    selected_islands = islands.filter(id__in=selected_island_ids).order_by(
        "code"
    )
    selected_provinces = provinces.filter(id__in=selected_province_ids).order_by(
        "code"
    )
    selected_businesses = Business.objects.filter(
        id__in=selected_business_ids
    ).order_by("code")
    selected_organizations = organizations.filter(
        id__in=selected_organization_ids
    ).order_by("code")
    selected_regions = regions.filter(id__in=selected_region_ids).order_by(
        "code"
    )

    organizations_by_business = {}
    for biz in selected_businesses:
        filtered_orgs = selected_organizations.filter(
            id__in=SalesRegion.objects.filter(
                business=biz,
                position__organization_id__isnull=False,
            ).values_list("position__organization_id", flat=True)
        ).distinct()
        organizations_by_business[str(biz.id)] = list(
            {
                org.id: {"id": org.id, "shortname": org.shortname}
                for org in filtered_orgs
            }.values()
        )

    regions_by_organization = {}
    for org in selected_organizations:
        filtered_regions = selected_regions.filter(
            position__organization=org
        ).distinct()
        regions_by_organization[str(org.id)] = sorted(
            {
                reg.id: {"id": reg.id, "shortname": reg.shortname}
                for reg in filtered_regions
            }.values(),
            key=lambda region: _natural_key(region["shortname"]),
        )

    areas_by_region = {}
    area_counts_by_region = {}
    for reg in selected_regions:
        areas = SalesArea.objects.filter(region=reg).values(
            "id", "initial", "shortname", "name"
        )
        areas_list = list(areas)
        areas_by_region[str(reg.id)] = areas_list
        area_counts_by_region[str(reg.id)] = len(areas_list) or 1

    area_counts_by_org = {}
    for org in selected_organizations:
        total = 0
        regions = regions_by_organization.get(str(org.id), [])
        for region in regions:
            region_id = region["id"]
            count = area_counts_by_region.get(str(region_id), 1)
            total += count
        area_counts_by_org[str(org.id)] = total or 1

    colspan_by_business = {}
    for biz in selected_businesses:
        total = 0
        orgs = organizations_by_business.get(str(biz.id), [])
        for org in orgs:
            org_id = org["id"]
            count = area_counts_by_org.get(str(org_id), 1)
            total += count
        colspan_by_business[str(biz.id)] = total or 1

    if not selected_island_ids:
        mode = "no_island"
    elif selected_island_ids and not selected_province_ids:
        mode = "island_only"
    elif selected_island_ids and selected_province_ids:
        mode = "island_and_province"
    else:
        mode = "unknown"

    context = {
        "islands": islands,
        "provinces": provinces,
        "regencies": regencies,
        "businesses": businesses,
        "organizations": organizations,
        "regions": regions,
        "selected_island_ids": [str(i) for i in selected_island_ids],
        "selected_province_ids": [str(i) for i in selected_province_ids],
        "selected_business_ids": [str(i) for i in selected_business_ids],
        "selected_organization_ids": [str(i) for i in selected_organization_ids],
        "selected_region_ids": [str(i) for i in selected_region_ids],
        "selected_islands": selected_islands,
        "selected_provinces": selected_provinces,
        "selected_businesses": selected_businesses,
        "selected_organizations": selected_organizations,
        "selected_regions": selected_regions,
        "organizations_by_business": organizations_by_business,
        "regions_by_organization": regions_by_organization,
        "areas_by_region": areas_by_region,
        "area_counts_by_region": area_counts_by_region,
        "area_counts_by_org": area_counts_by_org,
        "colspan_by_business": colspan_by_business,
        "active_map": active_map,
        "shared_regency_ids": shared_regency_ids,
        "mode": mode,
        "is_admin": request.user.is_superuser or request.user.is_staff,
        "user_site_id": get_user_site_id(request.user),
        "can_edit_effective_date": can_edit_area_matrix(request.user),
    }

    return render(request, "sales/territory/area_matrix.html", context)


@login_required
def ajax_filter_provinces(request):
    if not can_access_area_matrix(request.user):
        return HttpResponseForbidden("Permission denied.")

    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="Sales",
        feature="AJAX Filter Provinces",
        description="User filtered provinces via AJAX.",
        status="SUCCESS",
        log_type="SYSTEM",
    )
    island_ids = request.GET.getlist("island_ids[]")
    region_scope = get_user_region_scope(request.user)
    provinces = Province.objects.filter(island_id__in=island_ids)
    if region_scope is not None:
        provinces = provinces.filter(id__in=region_scope["provinces"].values_list("id", flat=True))
    provinces = provinces.values("id", "name")
    return JsonResponse(list(provinces), safe=False)


@login_required
def ajax_filter_organizations(request):
    if not can_access_area_matrix(request.user):
        return HttpResponseForbidden("Permission denied.")

    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="Sales",
        feature="AJAX Filter Organizations",
        description="User filtered organizations via AJAX.",
        status="SUCCESS",
        log_type="SYSTEM",
    )
    business_ids = request.GET.getlist("business_ids[]")
    region_scope = get_user_region_scope(request.user)
    organization_ids = (
        SalesRegion.objects.filter(
            business_id__in=business_ids,
            position__organization_id__isnull=False,
        )
        .values_list("position__organization_id", flat=True)
        .distinct()
    )
    organizations = (
        Organization.objects.filter(id__in=organization_ids)
        .distinct()
        .order_by("shortname")
    )
    if region_scope is not None:
        organizations = organizations.filter(id__in=region_scope["organizations"].values_list("id", flat=True))

    org_list = [{"id": org.id, "shortname": org.shortname} for org in organizations]
    return JsonResponse(org_list, safe=False)


@login_required
def ajax_filter_regions(request):
    if not can_access_area_matrix(request.user):
        return HttpResponseForbidden("Permission denied.")

    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="Sales",
        feature="AJAX Filter Regions",
        description="User filtered regions via AJAX.",
        status="SUCCESS",
        log_type="SYSTEM",
    )
    org_ids = request.GET.getlist("organization_ids[]")
    region_scope = get_user_region_scope(request.user)
    regions = (
        SalesRegion.objects.filter(position__organization_id__in=org_ids)
        .select_related("position", "position__organization")
        .order_by("code")
        .distinct()
    )
    if region_scope is not None:
        regions = regions.filter(id__in=region_scope["regions"].values_list("id", flat=True))

    region_list = [{"id": reg.id, "shortname": reg.shortname} for reg in regions]
    return JsonResponse(region_list, safe=False)


@login_required
def ajax_filter_territory_areas(request):
    """Live Business -> Sales Area cascade for Territory Assignment."""
    if not can_manage_territory_assignments(request.user):
        return HttpResponseForbidden("Permission denied.")

    business_id = request.GET.get("business", "")
    if not business_id.isdecimal():
        return JsonResponse([], safe=False)

    # Same rule as territory_assignment_view's area_options.
    customer_regency_ids = get_scoped_assignable_customers(request.user).filter(
        regency_id__isnull=False,
    ).values_list("regency_id", flat=True)
    areas = (
        get_user_sales_area_scope(request.user)
        .filter(
            region__business_id=business_id,
            arearegency__regency_id__in=customer_regency_ids,
            arearegency__deleted=False,
            arearegency__status=1,
        )
        .distinct()
        .order_by("initial", "shortname", "name")
    )
    data = [
        {"id": area.id, "name": area.shortname or area.initial or area.name}
        for area in areas
    ]
    return JsonResponse(data, safe=False)


@login_required
def ajax_filter_territory_regencies(request):
    """Live Sales Area -> Regency cascade within the user's customer scope."""
    if not can_manage_territory_assignments(request.user):
        return HttpResponseForbidden("Permission denied.")

    area_ids = request.GET.getlist("area_ids[]")
    business_id = request.GET.get("business")
    if not business_id or not business_id.isdecimal():
        return JsonResponse({"regencies": [], "medreps": []})

    customers = get_scoped_assignable_customers(request.user).filter(
        regency_id__isnull=False,
    )
    valid_area_ids = get_user_sales_area_scope(request.user).filter(
        id__in=area_ids, region__business_id=business_id
    ).values_list("id", flat=True)
    mapped_regency_ids = AreaRegency.objects.filter(
        area_id__in=valid_area_ids,
        deleted=False,
        status=1,
        regency_id__isnull=False,
    ).values_list("regency_id", flat=True)
    regency_ids = customers.filter(
        regency_id__in=mapped_regency_ids
    ).values_list("regency_id", flat=True).distinct()
    regencies = Regency.objects.filter(id__in=regency_ids).select_related("type").order_by("name")

    is_full_access = has_full_territory_access(request.user)
    user_assignment = get_user_assignment(request.user)
    candidate_positions = get_user_assignment_position_scope(request.user)
    if is_full_access:
        candidate_positions = Position.objects.filter(deleted=False, status=1)
    medrep_positions = get_business_medrep_position_scope(candidate_positions, business_id)
    medreps = (
        Assignment.objects.filter(
            Q(position__title__code__iexact=TITLE_MR)
            | Q(title__code__iexact=TITLE_MR)
        )
        .filter(
            position__in=medrep_positions,
            status=1,
            terminated__isnull=True,
            deleted=False,
            position__deleted=False,
            position__status=1,
        )
        .select_related("employee", "position")
        .order_by("position__name", "employee__name")
    )
    if not is_full_access and user_assignment and user_assignment.position_id:
        medreps = medreps.exclude(position_id=user_assignment.position_id)

    return JsonResponse(
        {
            "regencies": [
                {
                    "id": r.id,
                    "name": f"{r.type.code}{'.' if r.type.code == 'Kab' else ''} {r.name}" if r.type else r.name,
                }
                for r in regencies
            ],
            "medreps": [
                {
                    "id": assignment.id,
                    "name": assignment.employee.name if assignment.employee else assignment.name,
                    "position": assignment.position.name if assignment.position else "-",
                }
                for assignment in medreps
            ],
        }
    )


# FaisalS | HF-30 - Area Matrix UI
@login_required
@require_POST
@transaction.atomic
def area_matrix_update(request):
    if not can_edit_area_matrix(request.user):
        return HttpResponseForbidden("Permission denied.")

    regency_id = request.POST.get("regency_id")
    area_id = request.POST.get("area_id")
    effective_date = parse_date(request.POST.get("effective"))
    terminated_date = parse_date(request.POST.get("terminated"))
    action = request.POST.get("action")
    bulk_mode = request.POST.get("bulk_mode")
    bulk_operation = request.POST.get("bulk_operation")
    is_admin = request.user.is_superuser or request.user.is_staff
    can_edit_effective_date = can_edit_area_matrix(request.user)

    if not regency_id or not area_id:
        return HttpResponseBadRequest("Missing required data.")

    if action not in {"save", "delete"}:
        return HttpResponseBadRequest("Invalid action.")

    if action == "delete" and not is_admin:
        return HttpResponseBadRequest("Permission denied.")

    # Validate dates only when a non-empty value is submitted
    if can_edit_effective_date and ("effective" in request.POST and request.POST.get("effective") != "") and not effective_date:
        return HttpResponseBadRequest("Invalid effective date format.")
    if ("terminated" in request.POST and request.POST.get("terminated") != "") and not terminated_date:
        return HttpResponseBadRequest("Invalid terminated date format.")

    try:
        regency = Regency.objects.get(id=regency_id)
        area = SalesArea.objects.get(id=area_id)
    except (Regency.DoesNotExist, SalesArea.DoesNotExist):
        return HttpResponseBadRequest("Regency or Area not found.")

    if not is_area_mapping_in_user_scope(request.user, area, regency):
        return HttpResponseForbidden("Permission denied.")

    mapping = (
        AreaRegency.objects.filter(regency=regency, area=area).order_by("-id").first()
    )

    if bulk_mode == "true":
        if bulk_operation == "activate":
            if mapping and mapping.status == 1:
                return JsonResponse({"status": "no_change", "operation": bulk_operation})

            desired_slug = f"{area.initial}-{regency.code}"
            try:
                _reserve_slug(AreaRegency, desired_slug)
            except Exception:
                desired_slug = desired_slug + "-" + uuid4().hex[:8]

            new_mapping = AreaRegency.objects.create(
                slug=desired_slug,
                initial=f"{area.initial}-{regency.code}",
                shortname=f"{area.initial}-{regency.type.code if regency.type else ''}. {regency.name}",
                regency_id=regency_id,
                area_id=area_id,
                effective=effective_date or now().date(),
                status=1,
                terminated=None,
                cat=now(),
                cby_id=request.user,
            )
            SystemLogService.log(
                request=request,
                action=LogAction.UPDATE if mapping else LogAction.CREATE,
                module="Sales",
                feature="Area Regency Matrix",
                description=f"Bulk activated mapping for Regency {regency.name} and Area {area.name}.",
                obj=new_mapping,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            return JsonResponse({"status": "created", "operation": bulk_operation})

        elif bulk_operation == "deactivate":
            if mapping and mapping.status == 1:
                if not terminated_date:
                    return JsonResponse({
                        "status": "error",
                        "message": "Termination date required for deactivation",
                    })

                # Deactivate existing record (mark as history)
                mapping.status = 0
                mapping.uat = now()
                mapping.uby = request.user
                mapping.save()

                desired_slug = f"{area.initial}-{regency.code}"
                try:
                    _reserve_slug(AreaRegency, desired_slug)
                except Exception:
                    desired_slug = desired_slug + "-" + uuid4().hex[:8]

                # Insert new inactive record with provided terminated date
                new_mapping = AreaRegency.objects.create(
                    slug=desired_slug,
                    initial=f"{area.initial}-{regency.code}",
                    shortname=f"{area.initial}-{regency.type.code if regency.type else ''}. {regency.name}",
                    regency_id=regency_id,
                    area_id=area_id,
                    effective=None,
                    terminated=terminated_date,
                    status=0,
                    cat=now(),
                    cby_id=request.user,
                )
                
                SystemLogService.log(
                    request=request,
                    action=LogAction.UPDATE,
                    module="Sales",
                    feature="Area Regency Matrix",
                    description=f"Bulk deactivated mapping for Regency {regency.name} and Area {area.name}.",
                    obj=new_mapping,
                    status="SUCCESS",
                    log_type="SYSTEM",
                )
                return JsonResponse({"status": "updated", "operation": bulk_operation})
            else:
                return JsonResponse({"status": "no_change", "operation": bulk_operation})
        else:
            return JsonResponse({"status": "invalid_operation"})

    if not mapping:
        if action != "save":
            return HttpResponseBadRequest("Mapping not found.")
        # Creating a new mapping requires a non-empty effective date field
        if not ("effective" in request.POST and request.POST.get("effective") != "") or not effective_date:
            return HttpResponseBadRequest(
                "Mapping not found and no effective date provided."
            )

        desired_slug = f"{area.initial}-{regency.code}"
        try:
            _reserve_slug(AreaRegency, desired_slug)
        except Exception:
            desired_slug = desired_slug + "-" + uuid4().hex[:8]

        mapping = AreaRegency.objects.create(
            slug=desired_slug,
            initial=f"{area.initial}-{regency.code}",
            shortname=f"{area.initial}-{regency.type.code if hasattr(regency, 'type') and regency.type else ''}. {regency.name}",
            regency_id=regency_id,
            area_id=area_id,
            effective=effective_date,
            status=1,
            cat=now(),
            cby_id=request.user,
        )
        SystemLogService.log(
            request=request,
            action=LogAction.CREATE,
            module="Sales",
            feature="Area Regency Matrix",
            description=f"Created mapping for Regency {regency.name} and Area {area.name}.",
            obj=mapping,
            status="SUCCESS",
            log_type="SYSTEM",
        )
        return JsonResponse({"status": "created"})

    if action == "delete":
        # Deactivate existing record (history)
        mapping.status = 0
        mapping.uat = now()
        mapping.uby = request.user
        mapping.dat = now()
        mapping.dby = request.user
        mapping.save()

        desired_slug = f"{area.initial}-{regency.code}"
        try:
            _reserve_slug(AreaRegency, desired_slug)
        except Exception:
            desired_slug = desired_slug + "-" + uuid4().hex[:8]

        new_mapping = AreaRegency.objects.create(
            slug=desired_slug,
            initial=f"{area.initial}-{regency.code}",
            shortname=f"{area.initial}-{regency.type.code if regency.type else ''}. {regency.name}",
            regency_id=regency_id,
            area_id=area_id,
            effective=None,
            terminated=None,
            status=0,
            cat=now(),
            cby_id=request.user,
        )

        log_act = LogAction.DELETE
        desc = f"Deleted mapping for Regency {regency.name} and Area {area.name}."
        response_status = "inactivated"
    else:
        new_effective = mapping.effective
        # Only update effective when user provided a non-empty value
        if can_edit_effective_date and ("effective" in request.POST and request.POST.get("effective") != ""):
            new_effective = effective_date

        new_terminated = mapping.terminated
        # An emptied field clears the date (re-activates the mapping).
        if "terminated" in request.POST:
            new_terminated = terminated_date

        new_status = 0 if new_terminated else 1

        # If new record will be active, ensure an effective date was provided
        if new_status == 1 and not new_effective:
            return HttpResponseBadRequest("Effective date required for activation.")

        # Versioning: keep the old row as history, then insert the new state.
        mapping.status = 0
        mapping.uat = now()
        mapping.uby = request.user
        mapping.save()

        desired_slug = f"{area.initial}-{regency.code}"
        try:
            _reserve_slug(AreaRegency, desired_slug)
        except Exception:
            desired_slug = desired_slug + "-" + uuid4().hex[:8]

        new_mapping = AreaRegency.objects.create(
            slug=desired_slug,
            initial=f"{area.initial}-{regency.code}",
            shortname=f"{area.initial}-{regency.type.code if regency.type else ''}. {regency.name}",
            regency_id=regency_id,
            area_id=area_id,
            effective=new_effective,
            terminated=new_terminated,
            status=new_status,
            cat=now(),
            cby_id=request.user,
        )
        log_act = LogAction.UPDATE
        desc = f"Updated mapping for Regency {regency.name} and Area {area.name}."
        response_status = "ok"

    SystemLogService.log(
        request=request,
        action=log_act,
        module="Sales",
        feature="Area Regency Matrix",
        description=desc,
        obj=new_mapping,
        status="SUCCESS",
        log_type="SYSTEM",
    )

    return JsonResponse({"status": response_status})






def get_user_territory_province_scope(user):
    if has_full_territory_access(user):
        return None

    assignment = get_user_assignment(user)
    position = getattr(assignment, "position", None)
    user_position = position
    visited_ids = set()

    if user_position:
        subtree_regions = SalesRegion.objects.filter(
            position__in=get_user_assignment_position_scope(user),
            deleted=False,
            status=1,
        )
        if subtree_regions.exists():
            province_ids = RegionProvince.objects.filter(
                region__in=subtree_regions, deleted=False, status=1
            ).values_list("province_id", flat=True)
            return Province.objects.filter(id__in=province_ids).distinct()

    # ponytail: AM/MR without their own SalesRegion inherit the whole region of
    # the nearest ancestor. Narrow it once Position<->SalesArea is a real relation.
    while position and position.id not in visited_ids:
        visited_ids.add(position.id)
        regions = SalesRegion.objects.filter(
            position=position, deleted=False, status=1
        )
        if regions.exists():
            province_ids = RegionProvince.objects.filter(
                region__in=regions, deleted=False, status=1
            ).values_list("province_id", flat=True)
            return Province.objects.filter(id__in=province_ids).distinct()
        position = position.parent

    return Province.objects.none()



def get_user_sales_area_scope(user):
    active_areas = SalesArea.objects.filter(deleted=False, status=1)
    if has_full_territory_access(user):
        return active_areas

    assignment = get_user_assignment(user)
    user_position = getattr(assignment, "position", None)
    if not user_position:
        return SalesArea.objects.none()

    scoped_positions = get_user_assignment_position_scope(user)
    subtree_regions = SalesRegion.objects.filter(
        position__in=scoped_positions,
        deleted=False,
        status=1,
    )
    if subtree_regions.exists():
        return active_areas.filter(region__in=subtree_regions).distinct()

    position = user_position.parent
    visited_ids = {user_position.id}
    while position and position.id not in visited_ids:
        visited_ids.add(position.id)
        parent_regions = SalesRegion.objects.filter(
            position=position,
            deleted=False,
            status=1,
        )
        if parent_regions.exists():
            # ponytail: whole ancestor region, see get_user_territory_province_scope.
            return active_areas.filter(region__in=parent_regions).distinct()
        position = position.parent

    return SalesArea.objects.none()


def get_business_medrep_position_scope(candidate_positions, business_id):
    if not str(business_id or "").isdecimal():
        return Position.objects.none()
    position_ids = list(
        candidate_positions.filter(
            Q(title__code__iexact=TITLE_MR)
            | Q(assignment__title__code__iexact=TITLE_MR)
        )
        .distinct()
        .values_list("id", flat=True)
    )
    if not position_ids:
        return Position.objects.none()

    business_map = _position_business_map(position_ids)
    matching_ids = {
        position_id for position_id in position_ids
        if str(business_map[position_id]["business_id"]) == str(business_id)
    }

    return Position.objects.filter(id__in=matching_ids, deleted=False, status=1)


def is_assignment_in_user_position_scope(user, assignment):
    if has_full_territory_access(user):
        return True
    user_assignment = get_user_assignment(user)
    if (
        user_assignment
        and user_assignment.position_id
        and user_assignment.position_id == assignment.position_id
    ):
        return False
    scoped_positions = get_user_assignment_position_scope(user)
    return scoped_positions.filter(id=assignment.position_id).exists()


def get_scoped_assignable_customers(user):
    customers = Customer.nondeleted_objects.select_related(
        "province", "regency", "district"
    )
    provinces = get_user_territory_province_scope(user)
    if provinces is not None:
        customers = customers.filter(province__in=provinces)
    return customers


@login_required
def territory_assignment_view(request):
    if not can_manage_territory_assignments(request.user):
        return redirect("sales:coverage_overview")

    # Product Group tab is loaded on demand.
    if request.GET.get("partial") == "product_groups":
        return render(
            request,
            "sales/territory/_product_group_matrix.html",
            build_product_group_assignment_context(request.user),
        )

    is_full_access = has_full_territory_access(request.user)
    user_assignment = get_user_assignment(request.user)
    scoped_positions = get_user_assignment_position_scope(request.user)

    assignment_options = (
        Assignment.objects.filter(
            Q(position__title__code__iexact=TITLE_MR)
            | Q(title__code__iexact=TITLE_MR)
        )
        .filter(
            status=1,
            terminated__isnull=True,
            deleted=False,
            position__deleted=False,
            position__status=1,
        )
        .select_related("employee", "position")
        .order_by("position__name", "employee__name")
    )
    if not is_full_access:
        assignment_options = assignment_options.filter(
            position_id__in=scoped_positions.values_list("id", flat=True)
        )
        if user_assignment and user_assignment.position_id:
            assignment_options = assignment_options.exclude(
                position_id=user_assignment.position_id
            )

    base_customers = get_scoped_assignable_customers(request.user)

    custtype_options = CustomerType.nondeleted_objects.order_by("name")

    # Store multiselect filters in the session to avoid oversized query strings.
    FILTER_SESSION_KEY = "territory_assignment_filters"

    def posted(name):
        return [v for v in request.POST.getlist(name) if v]

    if request.method == "POST" and request.POST.get("reset"):
        # Reset posts the form as-is, so ignore what it carries and start clean.
        selected_area_ids = []
        selected_custtype_ids = []
        selected_regency_ids = []
        selected_medrep_ids = []
        selected_business_id = ""
        request.session.pop(FILTER_SESSION_KEY, None)
    elif request.method == "POST":
        selected_business_id = request.POST.get("business", "")
        selected_area_ids = posted("area")
        selected_custtype_ids = posted("custtype")
        selected_regency_ids = posted("regency")
        selected_medrep_ids = posted("medrep")
        request.session[FILTER_SESSION_KEY] = {
            "business": selected_business_id,
            "area": selected_area_ids,
            "custtype": selected_custtype_ids,
            "regency": selected_regency_ids,
            "medrep": selected_medrep_ids,
        }
    else:
        saved = request.session.get(FILTER_SESSION_KEY) or {}
        selected_business_id = saved.get("business") or ""
        selected_area_ids = list(saved.get("area") or [])
        selected_custtype_ids = list(saved.get("custtype") or [])
        selected_regency_ids = list(saved.get("regency") or [])
        selected_medrep_ids = list(saved.get("medrep") or [])

    # AreaRegency is the source of truth; no area/regency codes are hardcoded.
    customer_regency_ids = base_customers.filter(
        regency_id__isnull=False,
    ).values_list("regency_id", flat=True)
    available_areas = (
        get_user_sales_area_scope(request.user)
        .filter(
            arearegency__regency_id__in=customer_regency_ids,
            arearegency__deleted=False,
            arearegency__status=1,
        )
        .distinct()
        .order_by("initial", "shortname", "name")
    )
    business_options = Business.objects.filter(
        id__in=available_areas.values_list("region__business_id", flat=True),
        deleted=False,
        status=1,
    ).order_by("name")
    valid_business_ids = {str(business.id) for business in business_options}
    if selected_business_id not in valid_business_ids:
        selected_business_id = ""
    area_options = (
        available_areas.filter(region__business_id=selected_business_id)
        if selected_business_id else available_areas.none()
    )
    valid_area_ids = {str(area.id) for area in area_options}
    selected_area_ids = [value for value in selected_area_ids if value in valid_area_ids]
    regency_options = Regency.objects.none()
    if selected_area_ids:
        mapped_regency_ids = AreaRegency.objects.filter(
            area_id__in=selected_area_ids,
            deleted=False,
            status=1,
            regency_id__isnull=False,
        ).values_list("regency_id", flat=True)
        regency_options = (
            Regency.objects.filter(
                id__in=base_customers.filter(
                    regency_id__in=mapped_regency_ids,
                ).values_list("regency_id", flat=True)
            )
            .select_related("type")
            .distinct()
            .order_by("name")
        )
        valid_regency_ids = {str(r.id) for r in regency_options}
        selected_regency_ids = [v for v in selected_regency_ids if v in valid_regency_ids]

    filters_ready = bool(
        selected_area_ids
        and selected_regency_ids
        and selected_custtype_ids
    )
    # Load rows only after Show Matrix or tab/pager navigation.
    matrix_ready = filters_ready and (
        request.method == "POST"
        or request.GET.get("partial") == "rows"
        or "page" in request.GET
        or "regency_tab" in request.GET
    )

    # Area filters customers; Business and the login position scope filter MedReps.
    if selected_business_id:
        candidate_positions = scoped_positions
        if is_full_access:
            candidate_positions = Position.objects.filter(deleted=False, status=1)
        medrep_positions = get_business_medrep_position_scope(
            candidate_positions,
            selected_business_id,
        )
        assignment_options = assignment_options.filter(position__in=medrep_positions)
    else:
        assignment_options = assignment_options.none()

    medrep_options = list(assignment_options)
    valid_medrep_ids = {str(option.id) for option in medrep_options}
    selected_medrep_ids = [
        value for value in selected_medrep_ids if value in valid_medrep_ids
    ]
    if selected_medrep_ids:
        selected_medrep_id_set = set(selected_medrep_ids)
        assignment_options = [
            option
            for option in medrep_options
            if str(option.id) in selected_medrep_id_set
        ]
    else:
        assignment_options = medrep_options

    # Load the matrix only after all primary filters are selected.
    regency_groups = []
    regency_tabs = []
    active_regency = "all"
    total_customer_count = 0
    customer_page = None

    if matrix_ready:
        customers = base_customers
        if selected_regency_ids:
            customers = customers.filter(regency_id__in=selected_regency_ids)
        if selected_custtype_ids:
            customers = customers.filter(custtype_id__in=selected_custtype_ids)
        customers = customers.select_related(
            "province", "regency__type", "district", "custtype",
        ).order_by("regency__name", "regency_id", "name", "id")

        # Tabs count every regency in the filter result, not just the current page.
        regency_counts = dict(
            customers.order_by().values_list("regency_id").annotate(n=Count("id"))
        )
        total_customer_count = sum(regency_counts.values())
        regency_tabs = [
            {"regency": regency, "count": regency_counts[regency.id]}
            for regency in Regency.objects.filter(id__in=regency_counts)
            .select_related("type")
            .order_by("name", "id")
        ]
        requested_regency = request.GET.get("regency_tab", "")
        if requested_regency.isdecimal() and int(requested_regency) in regency_counts:
            active_regency = requested_regency
            customers = customers.filter(regency_id=int(requested_regency))

        customer_page = Paginator(customers, TERRITORY_MATRIX_PAGE_SIZE).get_page(
            request.GET.get("page")
        )
        customers = list(customer_page)

        # Territory follows the position when its MedRep changes.
        option_ids = {option.id for option in assignment_options}
        position_to_option = {}
        for option in assignment_options:
            if option.position_id and option.position_id not in position_to_option:
                position_to_option[option.position_id] = option.id

        active_by_customer = defaultdict(set)
        for ta in TerritoryAssignment.objects.select_related("assignment").filter(
            customer__in=customers,
            deleted=False,
        ).filter(
            Q(effective__isnull=True) | Q(effective__lte=now().date())
        ).filter(
            Q(terminated__isnull=True) | Q(terminated__gt=now().date())
        ).exclude(status=0, terminated__isnull=True):
            if not ta.assignment_id:
                continue
            if ta.assignment_id in option_ids:
                active_by_customer[ta.customer_id].add(ta.assignment_id)
            else:
                inherited = position_to_option.get(ta.assignment.position_id)
                if inherited:
                    active_by_customer[ta.customer_id].add(inherited)

        current_regency_id = "__unset__"
        current_group = None
        for customer in customers:
            regency_id = customer.regency_id
            if regency_id != current_regency_id:
                current_group = {"regency": customer.regency, "rows": []}
                regency_groups.append(current_group)
                current_regency_id = regency_id
            current_group["rows"].append(
                {
                    "customer": customer,
                    "active_option_ids": active_by_customer.get(customer.id, set()),
                }
            )

    context = {
        "is_admin": is_full_access,
        "can_edit_effective_date": True,
        "save_url": reverse("sales:territory_assignment_assign_save"),
        "batch_save_url": reverse("sales:territory_assignment_batch_save"),
        "regency_ajax_url": reverse("sales:ajax_filter_territory_regencies"),
        "area_ajax_url": reverse("sales:ajax_filter_territory_areas"),
        "assignment_options": assignment_options,
        "medrep_options": medrep_options,
        "regency_groups": regency_groups,
        "area_options": area_options,
        "business_options": business_options,
        "selected_business_id": selected_business_id,
        "regency_options": regency_options,
        "custtype_options": custtype_options,
        "selected_area_ids": selected_area_ids,
        "selected_regency_ids": selected_regency_ids,
        "selected_custtype_ids": selected_custtype_ids,
        "selected_medrep_ids": selected_medrep_ids,
        "filters_ready": filters_ready,
        "matrix_ready": matrix_ready,
        "total_customer_count": total_customer_count,
        "customer_page": customer_page,
        "regency_tabs": regency_tabs,
        "active_regency": active_regency,
        "today": now().date(),
        "show_sync_info": False,
    }

    # Regency tab / pager navigation only needs the matrix rows.
    if request.GET.get("partial") == "rows":
        return render(request, "sales/territory/_territory_matrix_partial.html", context)

    # One-shot value; popped only on a full render so background fetches keep it.
    context["active_assignment_tab"] = request.session.pop(
        "territory_assignment_active_tab", "customers"
    )
    context["product_group_save_url"] = reverse("sales:product_group_assignment_save")
    return render(request, "sales/territory/territory_assignment.html", context)


def _territory_assignment_history_row(user, obj, action, old=None):
    old = old or {}
    return TerritoryAssignmentHistory(
        territory_assignment=obj,
        code=obj.code or "",
        name=obj.name or "",
        action=action,
        changed_by=user,
        old_assignment_id=old.get("assignment_id"),
        new_assignment_id=obj.assignment_id,
        old_customer_id=old.get("customer_id"),
        new_customer_id=obj.customer_id,
        old_status=old.get("status"),
        new_status=obj.status,
        old_effective=old.get("effective"),
        new_effective=obj.effective,
        old_terminated=old.get("terminated"),
        new_terminated=obj.terminated,
        remark=old.get("remark") or obj.remark,
    )


def _selected_territory_matrix_scope(user, session):
    selected = session.get("territory_assignment_filters") or {}
    business_id = selected.get("business")
    if not str(business_id or "").isdecimal():
        return selected, [], set()
    valid_area_ids = list(
        get_user_sales_area_scope(user)
        .filter(id__in=selected.get("area") or [], region__business_id=business_id)
        .values_list("id", flat=True)
    )
    mapped_regency_ids = set(
        AreaRegency.objects.filter(
            area_id__in=valid_area_ids,
            deleted=False,
            status=1,
        ).values_list("regency_id", flat=True)
    )
    return selected, valid_area_ids, mapped_regency_ids


def _apply_territory_assignment_changes(request, changes, effective_date, today):
    """Apply (customer, assignment, action) changes in a fixed number of queries.

    Per-row save() would cost ~6 round trips per change (record, history and a
    SystemLog for each), so rows are bulk-written; History keeps the
    per-customer audit trail and one SystemLog summarises the batch.
    Returns the set of (customer_id, assignment_id) keys that changed.
    Must run inside transaction.atomic().
    """
    if not changes:
        return set()

    active_by_pair = defaultdict(list)
    for record in (
        TerritoryAssignment.objects.select_for_update(of=("self",))
        .filter(
            customer_id__in={customer.id for customer, _, _ in changes},
            assignment__position_id__in={a.position_id for _, a, _ in changes},
            deleted=False,
            status=1,
            terminated__isnull=True,
        )
        .annotate(position_id=F("assignment__position_id"))
        .order_by("-effective", "-id")
    ):
        active_by_pair[(record.customer_id, record.position_id)].append(record)

    user = request.user
    timestamp = now()
    to_create = []
    to_terminate = []
    changed_keys = set()
    handled_pairs = set()
    for customer, assignment, action in changes:
        pair = (customer.id, assignment.position_id)
        if pair in handled_pairs:
            continue
        handled_pairs.add(pair)
        active_records = active_by_pair.get(pair, [])

        if action == "unassign":
            if not active_records:
                continue
            for record in active_records:
                old = {
                    "assignment_id": record.assignment_id,
                    "customer_id": record.customer_id,
                    "status": record.status,
                    "effective": record.effective,
                    "terminated": record.terminated,
                    "remark": record.remark,
                }
                record.status = 0 if effective_date <= today else 1
                record.terminated = effective_date
                record.uat = timestamp
                record.uby = user
                to_terminate.append((record, old))
        else:
            if active_records:
                continue
            assignment_label = (
                assignment.name
                or assignment.shortname
                or assignment.code
                or str(assignment.id)
            )
            customer_code = customer.code or str(customer.id)
            name = f"{customer.name} - {assignment_label}"[:255]
            to_create.append(
                TerritoryAssignment(
                    code=f"{customer_code}-{assignment.id}"[:30],
                    name=name,
                    # save() would probe for a free slug row by row; a random
                    # suffix is unique without a query.
                    slug=f"{slugify(name)[:200]}-{uuid4().hex[:12]}",
                    initial=customer_code[:30],
                    shortname=assignment_label[:30],
                    assignment=assignment,
                    customer=customer,
                    effective=effective_date,
                    terminated=None,
                    status=1,
                    deleted=False,
                    cby=user,
                )
            )
        changed_keys.add((customer.id, assignment.id))

    created = TerritoryAssignment.objects.bulk_create(to_create)
    if to_terminate:
        TerritoryAssignment.objects.bulk_update(
            [record for record, _ in to_terminate],
            ["status", "terminated", "uat", "uby"],
        )
    TerritoryAssignmentHistory.objects.bulk_create(
        [
            _territory_assignment_history_row(
                user, record, TerritoryAssignmentHistory.ACTION_CREATED
            )
            for record in created
        ]
        + [
            _territory_assignment_history_row(
                user, record, TerritoryAssignmentHistory.ACTION_INACTIVE, old
            )
            for record, old in to_terminate
        ]
    )

    if changed_keys:
        SystemLogService.log(
            request=request,
            action=LogAction.UPDATE,
            module="Sales",
            feature="Territory Assignment",
            description=(
                f"Batch: {len(created)} assigned, {len(to_terminate)} unassigned "
                f"across {len({key[0] for key in changed_keys})} customers."
            ),
            metadata={
                "effective": effective_date.isoformat(),
                "created_ids": [record.id for record in created],
                "terminated_ids": [record.id for record, _ in to_terminate],
            },
            status="SUCCESS",
            log_type="SYSTEM",
        )
    return changed_keys


def _active_territory_position_pairs(customer_ids, position_ids, as_of_date):
    return set(
        TerritoryAssignment.objects.filter(
            customer_id__in=customer_ids,
            assignment__position_id__in=position_ids,
            deleted=False,
        )
        .filter(Q(effective__isnull=True) | Q(effective__lte=as_of_date))
        .filter(Q(terminated__isnull=True) | Q(terminated__gt=as_of_date))
        .exclude(status=0, terminated__isnull=True)
        .values_list("customer_id", "assignment__position_id")
        .distinct()
    )

@login_required
@require_POST
def territory_assignment_assign_save(request):
    if not can_manage_territory_assignments(request.user):
        return HttpResponseForbidden(
            "Only Area Managers, Regional Managers, and administrators may manage assignments."
        )

    action = request.POST.get("action", "assign")
    assignment_id = request.POST.get("assignment_id")
    effective_date = parse_date(request.POST.get("effective"))
    raw_customer_ids = request.POST.getlist("customer_ids[]") or request.POST.getlist(
        "customer_ids"
    )


    if not raw_customer_ids:
        return HttpResponseBadRequest("Select at least one customer.")
    if not effective_date:
        return HttpResponseBadRequest("Effective date is required.")
    if action not in {"assign", "unassign"}:
        return HttpResponseBadRequest("Invalid action.")
    if not assignment_id:
        return HttpResponseBadRequest("Select a target MedRep.")

    try:
        customer_ids = [int(cid) for cid in raw_customer_ids]
    except (TypeError, ValueError):
        return HttpResponseBadRequest("Invalid customer id.")

    customers = list(
        get_scoped_assignable_customers(request.user)
        .filter(id__in=customer_ids)
        .select_related("regency", "custtype")
    )
    if len(customers) != len(set(customer_ids)):
        return HttpResponseForbidden("One or more customers are outside your scope.")

    try:
        target_assignment = (
            Assignment.objects.select_related("employee", "position")
            .filter(
                Q(position__title__code__iexact=TITLE_MR)
                | Q(title__code__iexact=TITLE_MR)
            )
            .get(
                id=assignment_id,
                status=1,
                terminated__isnull=True,
                deleted=False,
                position__deleted=False,
                position__status=1,
            )
        )
    except Assignment.DoesNotExist:
        return HttpResponseBadRequest("Assignment (MedRep) not found or not active.")

    # Server-side guard: reject even if the picker/UI let this slip through.
    if not is_assignment_in_user_position_scope(request.user, target_assignment):
        return HttpResponseForbidden("You are not allowed to assign to this MedRep.")

    # Enforce the displayed matrix scope server-side.
    selected, valid_area_ids, mapped_regency_ids = _selected_territory_matrix_scope(
        request.user, request.session
    )
    if not valid_area_ids or not get_business_medrep_position_scope(
        Position.objects.filter(id=target_assignment.position_id), selected.get("business")
    ).exists():
        return HttpResponseForbidden("MedRep is outside the selected Business.")
    for customer in customers:
        if (
            customer.regency_id not in mapped_regency_ids
            or str(customer.regency_id) not in selected.get("regency", [])
            or str(customer.custtype_id) not in selected.get("custtype", [])
        ):
            return HttpResponseForbidden("Customer is outside the selected matrix filters.")

    today = now().date()
    with transaction.atomic():
        changed_keys = _apply_territory_assignment_changes(
            request,
            [(customer, target_assignment, action) for customer in customers],
            effective_date,
            today,
        )
    changed_customer_ids = [
        customer.id
        for customer in customers
        if (customer.id, target_assignment.id) in changed_keys
    ]
    changed = len(changed_customer_ids)
    skipped = len(customers) - changed

    active_pairs = _active_territory_position_pairs(
        changed_customer_ids, {target_assignment.position_id}, today
    )

    return JsonResponse(
        {
            "status": "updated" if changed else "no_change",
            "changed": changed,
            "skipped": skipped,
            "changed_customer_ids": changed_customer_ids,
            "active_now_customer_ids": [
                customer_id
                for customer_id in changed_customer_ids
                if (customer_id, target_assignment.position_id) in active_pairs
            ],
        }
    )


@login_required
@require_POST
def territory_assignment_batch_save(request):
    """Apply a reviewed set of mixed assign/unassign changes atomically."""
    if not can_manage_territory_assignments(request.user):
        return HttpResponseForbidden(
            "Only Area Managers, Regional Managers, and administrators may manage assignments."
        )

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return HttpResponseBadRequest("Invalid request payload.")

    effective_date = parse_date(payload.get("effective"))
    raw_changes = payload.get("changes")
    if not effective_date:
        return HttpResponseBadRequest("Effective date is required.")
    if not isinstance(raw_changes, list) or not raw_changes:
        return HttpResponseBadRequest("Select at least one assignment change.")
    if len(raw_changes) > 5000:
        return HttpResponseBadRequest("Too many changes in one request.")

    changes_by_key = {}
    try:
        for item in raw_changes:
            customer_id = int(item["customer_id"])
            assignment_id = int(item["assignment_id"])
            action = item["action"]
            if action not in {"assign", "unassign"}:
                raise ValueError
            changes_by_key[(customer_id, assignment_id)] = action
    except (KeyError, TypeError, ValueError):
        return HttpResponseBadRequest("Invalid assignment change.")

    customer_ids = {key[0] for key in changes_by_key}
    assignment_ids = {key[1] for key in changes_by_key}
    customers = {
        customer.id: customer
        for customer in get_scoped_assignable_customers(request.user)
        .filter(id__in=customer_ids)
        .select_related("regency", "custtype")
    }
    if len(customers) != len(customer_ids):
        return HttpResponseForbidden("One or more customers are outside your scope.")

    assignments = {
        assignment.id: assignment
        for assignment in Assignment.objects.select_related("employee", "position")
        .filter(
            Q(position__title__code__iexact=TITLE_MR)
            | Q(title__code__iexact=TITLE_MR),
            id__in=assignment_ids,
            status=1,
            terminated__isnull=True,
            deleted=False,
            position__deleted=False,
            position__status=1,
        )
    }
    if len(assignments) != len(assignment_ids):
        return HttpResponseBadRequest("One or more MedRep assignments are not active.")
    if any(
        not is_assignment_in_user_position_scope(request.user, assignment)
        for assignment in assignments.values()
    ):
        return HttpResponseForbidden("One or more MedReps are outside your scope.")

    selected, valid_area_ids, mapped_regency_ids = _selected_territory_matrix_scope(
        request.user, request.session
    )
    area_ids = selected.get("area") or []
    selected_regencies = set(selected.get("regency") or [])
    selected_customer_types = set(selected.get("custtype") or [])
    if not area_ids or not selected_regencies or not selected_customer_types:
        return HttpResponseForbidden("The matrix filters are no longer active.")

    if not valid_area_ids:
        return HttpResponseForbidden("The selected Sales Area is outside your scope.")

    allowed_position_ids = set(
        get_business_medrep_position_scope(
            Position.objects.filter(
                id__in={assignment.position_id for assignment in assignments.values()}
            ),
            selected.get("business"),
        ).values_list("id", flat=True)
    )
    if any(
        assignment.position_id not in allowed_position_ids
        for assignment in assignments.values()
    ):
        return HttpResponseForbidden("One or more MedReps are outside the selected Business.")

    actions_by_customer_position = {}
    for (customer_id, assignment_id), action in changes_by_key.items():
        pair = (customer_id, assignments[assignment_id].position_id)
        previous_action = actions_by_customer_position.setdefault(pair, action)
        if previous_action != action:
            return HttpResponseBadRequest(
                "Conflicting changes target the same customer and MedRep position."
            )

    for customer_id, _assignment_id in changes_by_key:
        customer = customers[customer_id]
        if (
            customer.regency_id not in mapped_regency_ids
            or str(customer.regency_id) not in selected_regencies
            or str(customer.custtype_id) not in selected_customer_types
        ):
            return HttpResponseForbidden(
                "One or more changes are outside the selected matrix filters."
            )

    today = now().date()
    with transaction.atomic():
        locked_assignments = {
            assignment.id: assignment
            for assignment in Assignment.objects.select_for_update().filter(
                id__in=assignment_ids
            )
        }
        changed = len(
            _apply_territory_assignment_changes(
                request,
                [
                    (customers[customer_id], locked_assignments[assignment_id], action)
                    for (customer_id, assignment_id), action in changes_by_key.items()
                ],
                effective_date,
                today,
            )
        )
    skipped = len(changes_by_key) - changed

    position_by_assignment = {
        assignment_id: assignment.position_id
        for assignment_id, assignment in assignments.items()
    }
    active_position_pairs = _active_territory_position_pairs(
        customer_ids, set(position_by_assignment.values()), today
    )
    states = [
        {
            "customer_id": customer_id,
            "assignment_id": assignment_id,
            "active": (
                customer_id,
                position_by_assignment[assignment_id],
            )
            in active_position_pairs,
        }
        for customer_id, assignment_id in changes_by_key
    ]
    return JsonResponse(
        {
            "status": "updated" if changed else "no_change",
            "changed": changed,
            "skipped": skipped,
            "states": states,
        }
    )
