from collections import defaultdict
from datetime import date, datetime

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q, Sum
from django.db.models.functions import TruncMonth
from django.http import HttpResponseBadRequest, HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.timezone import now
from django.views.decorators.http import require_POST

from apps.humancapital.models import Business
from apps.humancapital.models.structure_models import Assignment, Position
from apps.humancapital.utils import get_user_assignment
from apps.sales.models import (
    ProductAssignment,
    ProductGroup,
    SalesRegion,
    SellingOut,
    TerritoryAssignment,
)
from apps.sales.territory_access import (
    TITLE_MR,
    can_manage_territory_assignments,
    can_view_territory_overview,
    get_user_assignment_position_scope,
    get_user_title_code,
    has_full_territory_access,
)


def _parse_date(value):
    try:
        return datetime.strptime(value or "", "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _scoped_mr_positions(user, personal=False):
    user_assignment = get_user_assignment(user)
    if personal:
        if not user_assignment or not user_assignment.position_id:
            return Position.objects.none()
        return Position.objects.filter(
            id=user_assignment.position_id,
            deleted=False,
            status=1,
        )

    positions = Position.objects.filter(
        Q(title__code__iexact=TITLE_MR)
        | Q(assignment__title__code__iexact=TITLE_MR),
        deleted=False,
        status=1,
    ).distinct()

    if not has_full_territory_access(user):
        positions = positions.filter(
            id__in=get_user_assignment_position_scope(user).values_list("id", flat=True)
        )
        if user_assignment and user_assignment.position_id:
            positions = positions.exclude(id=user_assignment.position_id)

    return positions.order_by("name", "id")


def _current_holders(position_ids, as_of_date=None):
    as_of_date = as_of_date or now().date()
    holders = defaultdict(list)
    assignments = (
        Assignment.objects.filter(
            position_id__in=position_ids,
            deleted=False,
            status=1,
        )
        .filter(Q(effective__isnull=True) | Q(effective__lte=as_of_date))
        .filter(Q(terminated__isnull=True) | Q(terminated__gt=as_of_date))
        .select_related("employee", "position")
        .order_by("position_id", "-effective", "-id")
    )
    for assignment in assignments:
        holders[assignment.position_id].append(assignment)
    return holders


def _position_sellingout_history(position_id, holder_history):
    """Monthly Sellingout credited to a position, with who held the position then.

    A transaction counts only if, on its invoice date, its customer was
    assigned to the position AND its product's group was assigned to the
    position. History therefore starts when the assignments start (past
    assignments are not backfilled).
    """
    assignments = TerritoryAssignment.objects.filter(
        assignment__position_id=position_id,
        deleted=False,
    ).exclude(status=0, terminated__isnull=True)
    records = list(assignments.values_list("customer_id", "effective"))
    customer_ids = sorted({customer_id for customer_id, _ in records if customer_id})
    if not customer_ids:
        return []

    # SellingOut has millions of rows: a concrete id list plus an invoice_date
    # floor let Postgres use its indexes (a subquery here took ~15 s).
    sales = SellingOut.objects.filter(customer_id__in=customer_ids, deleted=False, status=1)
    starts = [effective for _, effective in records]
    if None not in starts:
        sales = sales.filter(invoice_date__gte=min(starts))

    assigned_on_invoice_date = (
        assignments.filter(customer_id=OuterRef("customer_id"))
        .filter(Q(effective__isnull=True) | Q(effective__lte=OuterRef("invoice_date")))
        .filter(Q(terminated__isnull=True) | Q(terminated__gt=OuterRef("invoice_date")))
    )
    product_group_on_invoice_date = (
        ProductAssignment.objects.filter(
            position_id=position_id,
            deleted=False,
            product_group_id=OuterRef("item__product__subgroup__group_id"),
            effective__lte=OuterRef("invoice_date"),
        )
        .filter(Q(terminated__isnull=True) | Q(terminated__gt=OuterRef("invoice_date")))
        .exclude(status=0, terminated__isnull=True)
    )
    rows = []
    for month in (
        sales.filter(Exists(assigned_on_invoice_date), Exists(product_group_on_invoice_date))
        .annotate(month=TruncMonth("invoice_date"))
        .values("month")
        .annotate(value=Sum("hjpvalue"), transactions=Count("id"))
        .order_by("-month")
    ):
        start = month["month"]
        next_month = date(start.year + start.month // 12, start.month % 12 + 1, 1)
        holders = [
            holder.employee.name if holder.employee else holder.name
            for holder in holder_history
            if (holder.effective is None or holder.effective < next_month)
            and (holder.terminated is None or holder.terminated >= start)
        ]
        rows.append({**month, "holders": holders})
    return rows


def _position_business_map(position_ids):
    parent_by_position = dict(
        Position.objects.filter(deleted=False).values_list("id", "parent_id")
    )
    region_businesses = defaultdict(set)
    for position_id, business_id in SalesRegion.objects.filter(
        deleted=False,
        status=1,
        position_id__isnull=False,
        business_id__isnull=False,
        business__deleted=False,
        business__status=1,
    ).values_list("position_id", "business_id"):
        region_businesses[position_id].add(business_id)

    result = {}
    business_ids = set()
    for position_id in position_ids:
        current_id = position_id
        visited = set()
        mapping = {"status": "missing", "business_id": None}
        while current_id and current_id not in visited:
            visited.add(current_id)
            candidates = region_businesses.get(current_id, set())
            if len(candidates) == 1:
                business_id = next(iter(candidates))
                mapping = {"status": "ok", "business_id": business_id}
                business_ids.add(business_id)
                break
            if len(candidates) > 1:
                mapping = {"status": "ambiguous", "business_id": None}
                break
            current_id = parent_by_position.get(current_id)
        result[position_id] = mapping

    businesses = Business.objects.in_bulk(business_ids)
    for mapping in result.values():
        mapping["business"] = businesses.get(mapping["business_id"])
    return result


def _position_options(user):
    positions = list(_scoped_mr_positions(user))
    position_ids = [position.id for position in positions]
    holders = _current_holders(position_ids)
    business_map = _position_business_map(position_ids)
    options = []
    for position in positions:
        current = holders.get(position.id, [])
        holder_names = [
            holder.employee.name or holder.name
            for holder in current
            if holder.employee or holder.name
        ]
        mapping = business_map.get(position.id, {"status": "missing"})
        options.append(
            {
                "position": position,
                "holder_names": holder_names,
                "holder_label": ", ".join(holder_names) or "Vacant",
                "business": mapping.get("business"),
                "mapping_status": mapping.get("status"),
            }
        )
    return options, business_map


@login_required
def product_assignment_view(request):
    # Keep old bookmarks working.
    request.session["territory_assignment_active_tab"] = "product-groups"
    return redirect("sales:territory_assignment")


def build_product_group_assignment_context(user):
    """Build the compact Product Group x MedRep matrix for the shared page."""
    today = now().date()
    options, business_map = _position_options(user)
    column_options = [
        option
        for option in options
        if option["holder_names"] and option["mapping_status"] == "ok"
    ]
    position_ids = [option["position"].id for option in column_options]
    business_ids = {
        option["business"].id for option in column_options if option["business"]
    }
    groups = list(
        ProductGroup.objects.filter(
            business_id__in=business_ids,
            business_id__isnull=False,
            deleted=False,
            status=1,
        )
        .select_related("business")
        .order_by("business__name", "name", "id")
    )
    active_by_group = defaultdict(set)
    for group_id, position_id in ProductAssignment.objects.filter(
        position_id__in=position_ids,
        product_group_id__in=[group.id for group in groups],
        deleted=False,
        status=1,
        effective__lte=today,
    ).filter(
        Q(terminated__isnull=True) | Q(terminated__gt=today)
    ).values_list("product_group_id", "position_id"):
        active_by_group[group_id].add(position_id)

    rows = []
    for group in groups:
        compatible_position_ids = {
            option["position"].id
            for option in column_options
            if option["business"] and option["business"].id == group.business_id
        }
        rows.append(
            {
                "group": group,
                "active_position_ids": active_by_group.get(group.id, set()),
                "compatible_position_ids": compatible_position_ids,
            }
        )
    return {
        "product_group_rows": rows,
        "product_group_columns": column_options,
        "product_group_save_url": reverse("sales:product_group_assignment_save"),
        "product_group_mapping_issue_count": sum(
            1 for mapping in business_map.values() if mapping["status"] != "ok"
        ),
    }


@login_required
@require_POST
def product_group_assignment_save(request):
    if not can_manage_territory_assignments(request.user):
        return HttpResponseForbidden("Permission denied.")

    action = request.POST.get("action", "")
    effective_date = _parse_date(request.POST.get("effective"))
    try:
        position_id = int(request.POST.get("position_id") or 0)
        group_ids = list({int(value) for value in request.POST.getlist("group_ids[]")})
    except (TypeError, ValueError):
        return HttpResponseBadRequest("Invalid position or product group id.")

    if action == "terminate":
        action = "unassign"
    if action not in {"assign", "unassign"}:
        return HttpResponseBadRequest("Invalid action.")
    if not effective_date:
        return HttpResponseBadRequest("Effective date is required.")
    if not group_ids:
        return HttpResponseBadRequest("Select at least one product group.")

    valid_position_ids = {
        option["position"].id
        for option in _position_options(request.user)[0]
        if option["holder_names"] and option["mapping_status"] == "ok"
    }
    if position_id not in valid_position_ids:
        return HttpResponseForbidden("This position is outside your scope.")

    business_mapping = _position_business_map([position_id])[position_id]
    if business_mapping["status"] != "ok":
        return HttpResponseBadRequest(
            "The position must have exactly one Business mapping before product groups can be assigned."
        )

    groups_query = ProductGroup.objects.filter(
        id__in=group_ids,
        business_id=business_mapping["business_id"],
        business_id__isnull=False,
    )
    if action == "assign":
        groups_query = groups_query.filter(
            deleted=False, status=1, business_id__isnull=False
        )
    groups = list(groups_query.select_related("business"))
    if len(groups) != len(group_ids):
        return HttpResponseBadRequest("One or more product groups were not found.")
    changed = 0
    skipped = 0
    changed_group_ids = []
    with transaction.atomic():
        position = Position.objects.select_for_update().get(id=position_id)
        for group in groups:
            records = ProductAssignment.objects.select_for_update().filter(
                position=position,
                product_group=group,
                deleted=False,
            )
            if action == "assign":
                overlapping = records.filter(
                    Q(terminated__isnull=True) | Q(terminated__gt=effective_date)
                ).order_by("effective", "id")
                if overlapping.exists():
                    if (
                        overlapping.filter(status=1, effective__lte=effective_date)
                        .filter(
                            Q(terminated__isnull=True)
                            | Q(terminated__gt=effective_date)
                        )
                        .exists()
                    ):
                        skipped += 1
                    continue

                group_code = group.code or str(group.id)
                position_code = position.code or str(position.id)
                ProductAssignment.objects.create(
                    code=f"{position_code}-{group_code}-{effective_date:%Y%m%d}"[:50],
                    name=f"{position.name} - {group.name}"[:100],
                    initial=group_code[:30],
                    shortname=(group.shortname or group.name)[:50],
                    position=position,
                    product_group=group,
                    effective=effective_date,
                    status=1,
                    deleted=False,
                )
                changed += 1
                changed_group_ids.append(group.id)
                continue

            active_records = list(
                records.filter(
                    status=1,
                    effective__lte=effective_date,
                )
                .filter(Q(terminated__isnull=True) | Q(terminated__gt=effective_date))
                .order_by("-effective", "-id")
            )
            if not active_records:
                skipped += 1
                continue
            for record in active_records:
                record.terminated = effective_date
                record.status = 0
                record.save()
            changed += 1
            changed_group_ids.append(group.id)

    return JsonResponse(
        {
            "status": "updated" if changed else "no_change",
            "changed": changed,
            "skipped": skipped,
            "changed_group_ids": changed_group_ids,
        }
    )


@login_required
def coverage_overview_view(request):
    today = now().date()
    can_view_team = can_view_territory_overview(request.user)
    user_assignment = get_user_assignment(request.user)
    user_title_code = get_user_title_code(request.user)
    if not can_view_team and user_title_code != TITLE_MR:
        return HttpResponseForbidden("Permission denied.")
    personal = not can_view_team
    positions = list(_scoped_mr_positions(request.user, personal=personal))
    allowed_ids = {position.id for position in positions}
    session_key = "coverage_overview_state"
    state = request.session.get(session_key) or {}

    if request.method == "POST":
        if request.POST.get("back"):
            state.pop("position_id", None)
        elif request.POST.get("position_id"):
            try:
                requested_position_id = int(request.POST.get("position_id"))
            except (TypeError, ValueError):
                requested_position_id = 0
            if requested_position_id in allowed_ids:
                state["position_id"] = requested_position_id
        request.session[session_key] = state

    if personal:
        state["position_id"] = positions[0].id if positions else None

    selected_position_id = state.get("position_id")
    if selected_position_id not in allowed_ids:
        selected_position_id = None
        state.pop("position_id", None)

    position_ids = [position.id for position in positions]
    holders = _current_holders(position_ids, today)
    context = {
        "personal": personal,
        "selected_position_id": selected_position_id,
        "today": today,
        "position_options": [
            {
                "position": position,
                "holder_label": ", ".join(
                    assignment.employee.name or assignment.name
                    for assignment in holders.get(position.id, [])
                    if assignment.employee or assignment.name
                )
                or "Vacant",
            }
            for position in positions
            if holders.get(position.id)
        ],
    }

    if not selected_position_id:
        customer_counts = {
            row["assignment__position_id"]: row["total"]
            for row in TerritoryAssignment.objects.filter(
                assignment__position_id__in=position_ids,
                deleted=False,
            ).filter(
                Q(effective__isnull=True) | Q(effective__lte=today)
            ).filter(
                Q(status=1, terminated__isnull=True) | Q(terminated__gt=today)
            )
            .values("assignment__position_id")
            .annotate(total=Count("customer_id", distinct=True))
        }
        product_counts = {
            row["position_id"]: row["total"]
            for row in ProductAssignment.objects.filter(
                position_id__in=position_ids,
                deleted=False,
                effective__lte=today,
            ).filter(
                Q(status=1, terminated__isnull=True) | Q(terminated__gt=today)
            )
            .values("position_id")
            .annotate(total=Count("product_group_id", distinct=True))
        }
        summary_rows = []
        for position in positions:
            current = holders.get(position.id, [])
            holder_names = [
                holder.employee.name or holder.name
                for holder in current
                if holder.employee or holder.name
            ]
            row = {
                "position": position,
                "holder_label": ", ".join(holder_names) or "Vacant",
                "holder_overlap": len(current) > 1,
                "customer_count": customer_counts.get(position.id, 0),
                "product_count": product_counts.get(position.id, 0),
            }
            summary_rows.append(row)

        paginator = Paginator(summary_rows, 20)
        try:
            page_number = int(request.GET.get("page", 1))
        except (TypeError, ValueError):
            page_number = 1
        page_number = max(1, min(page_number, paginator.num_pages))
        context["page_obj"] = paginator.page(page_number)
        return render(request, "sales/territory/coverage_overview.html", context)

    position = next(item for item in positions if item.id == selected_position_id)
    context["selected_position"] = position
    context["current_holders"] = holders.get(position.id, [])
    context["holder_overlap"] = len(context["current_holders"]) > 1

    customer_records = TerritoryAssignment.objects.filter(
        assignment__position_id=position.id,
        deleted=False,
        customer__deleted=False,
    ).filter(
        Q(effective__isnull=True) | Q(effective__lte=today)
    ).filter(
        Q(status=1, terminated__isnull=True) | Q(terminated__gt=today)
    ).select_related(
        "customer",
        "customer__custtype",
        "customer__province",
        "customer__regency",
        "assignment",
    )
    product_records = ProductAssignment.objects.filter(
        position=position,
        deleted=False,
        status=1,
        effective__lte=today,
    ).filter(
        Q(terminated__isnull=True) | Q(terminated__gt=today)
    ).select_related("product_group", "product_group__business")

    customer_paginator = Paginator(
        customer_records.order_by("customer__name", "-effective", "-id"),
        20,
    )
    product_paginator = Paginator(
        product_records.order_by("product_group__name", "-effective", "-id"),
        20,
    )
    try:
        customer_page = int(request.GET.get("customer_page", 1))
    except (TypeError, ValueError):
        customer_page = 1
    try:
        product_page = int(request.GET.get("product_page", 1))
    except (TypeError, ValueError):
        product_page = 1
    customer_page = max(1, min(customer_page, customer_paginator.num_pages))
    product_page = max(1, min(product_page, product_paginator.num_pages))

    customer_page_obj = customer_paginator.page(customer_page)
    product_page_obj = product_paginator.page(product_page)
    customer_page_obj.object_list = [
        {"record": record, "status": "active"}
        for record in customer_page_obj.object_list
    ]
    product_page_obj.object_list = [
        {"record": record, "status": "active"}
        for record in product_page_obj.object_list
    ]

    holder_history = list(
        Assignment.objects.filter(position=position, deleted=False)
        .select_related("employee")
        .order_by("-effective", "-id")
    )

    context.update(
        {
            "customer_page_obj": customer_page_obj,
            "product_page_obj": product_page_obj,
            "holder_history": holder_history,
            "sellingout_history": _position_sellingout_history(position.id, holder_history),
        }
    )
    return render(request, "sales/territory/coverage_overview.html", context)


@login_required
def legacy_assignment_summary_redirect(request):
    return redirect("sales:coverage_overview")
