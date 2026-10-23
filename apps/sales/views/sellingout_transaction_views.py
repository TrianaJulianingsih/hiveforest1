from collections import defaultdict
from datetime import date

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render
from django.utils import timezone

from apps.humancapital.models.structure_models import Assignment
from apps.sales.models.sales_models import SellingOut
from apps.sales.models.territory_models import ProductAssignment, TerritoryAssignment
from apps.sales.utils.business_scope_utils import apply_business_scope, business_choices, get_allowed_business_ids
from apps.supplychain.models.distributions_models import Branch


def _transaction_rows(sales, today):
    customer_ids = {
        row.customer_id or (row.outlet.customer_id if row.outlet_id and row.outlet else None)
        for row in sales
    } - {None}
    territories = defaultdict(set)
    if customer_ids:
        assignments = (
            TerritoryAssignment.objects.filter(
                customer_id__in=customer_ids, deleted=False, status=1,
                assignment__deleted=False, assignment__position__deleted=False,
            )
            .filter(Q(effective__isnull=True) | Q(effective__lte=today))
            .filter(Q(terminated__isnull=True) | Q(terminated__gt=today))
            .select_related("assignment")
        )
        for record in assignments:
            if record.assignment and record.assignment.position_id:
                territories[record.customer_id].add(record.assignment.position_id)

    position_ids = set().union(*territories.values()) if territories else set()
    holders = defaultdict(set)
    if position_ids:
        current = (
            Assignment.objects.filter(position_id__in=position_ids, deleted=False, status=1)
            .filter(Q(effective__isnull=True) | Q(effective__lte=today))
            .filter(Q(terminated__isnull=True) | Q(terminated__gt=today))
            .select_related("employee")
        )
        for assignment in current:
            if assignment.employee:
                holders[assignment.position_id].add(assignment.employee.name)

    group_ids = {
        row.item.product.subgroup.group_id
        for row in sales
        if row.item_id and row.item and row.item.product_id
        and row.item.product and row.item.product.subgroup_id
    }
    product_positions = defaultdict(set)
    if group_ids and position_ids:
        mappings = (
            ProductAssignment.objects.filter(
                product_group_id__in=group_ids, position_id__in=position_ids,
                deleted=False, status=1, effective__lte=today,
            )
            .filter(Q(terminated__isnull=True) | Q(terminated__gt=today))
            .values_list("product_group_id", "position_id")
        )
        for group_id, position_id in mappings:
            product_positions[group_id].add(position_id)

    result = []
    for sale in sales:
        customer_id = sale.customer_id or (sale.outlet.customer_id if sale.outlet_id and sale.outlet else None)
        positions = territories.get(customer_id, set()).copy()
        group_id = (
            sale.item.product.subgroup.group_id
            if sale.item_id and sale.item and sale.item.product_id
            and sale.item.product and sale.item.product.subgroup_id else None
        )
        if len(positions) > 1 and group_id:
            matched = positions & product_positions.get(group_id, set())
            if matched:
                positions = matched
        names = set().union(*(holders[position_id] for position_id in positions)) if positions else set()
        if not customer_id:
            mr = "Customer missing"
        elif not positions:
            mr = "Unassigned"
        elif len(positions) > 1 or len(names) > 1:
            mr = "Multiple assignments"
        elif not names:
            mr = "Vacant position"
        else:
            mr = next(iter(names))

        area = sale.branch or (sale.outlet.branch if sale.outlet_id and sale.outlet else None)
        issues = []
        if not sale.outlet_id:
            issues.append("Outlet missing")
        if not sale.customer_id:
            issues.append("Customer missing")
        elif sale.outlet_id and sale.outlet.customer_id and sale.customer_id != sale.outlet.customer_id:
            issues.append("Customer differs from outlet")
        if not area:
            issues.append("Area unknown")
        if mr in {"Unassigned", "Multiple assignments", "Vacant position"}:
            issues.append(mr)
        result.append({"sale": sale, "area": area, "mr": mr, "issues": issues})
    return result


@login_required
def sellingout_transactions(request):
    today = timezone.localdate()
    allowed_business_ids = get_allowed_business_ids(request.user)
    businesses = [
        (business_id, name) for business_id, name in business_choices()
        if allowed_business_ids is None or str(business_id) in allowed_business_ids
    ]
    filters = {
        key: request.GET.get(key, "").strip()[:100]
        for key in ("date_from", "date_to", "business", "area", "state", "q")
    }
    filters["date_from"] = filters["date_from"] or today.replace(day=1).isoformat()
    filters["date_to"] = filters["date_to"] or today.isoformat()
    context = {
        # "title": "Selling Out Transactions",
        "filters": filters,
        "businesses": businesses,
        "areas": Branch.objects.filter(deleted=False, status=1)
        .exclude(shortname__isnull=True).exclude(shortname="")
        .order_by("shortname").values_list("shortname", flat=True).distinct(),
        "ready": False,
    }
    if request.GET.get("display") != "1":
        return render(request, "sales/sellingout_transactions.html", context)

    try:
        date_from = date.fromisoformat(filters["date_from"])
        date_to = date.fromisoformat(filters["date_to"])
    except ValueError:
        context["error"] = "Choose valid dates."
    else:
        if date_to < date_from:
            context["error"] = "The end date must not be before the start date."
        elif filters["business"] and filters["business"] not in {str(pk) for pk, _ in businesses}:
            context["error"] = "Choose an available business."
        elif filters["area"] not in ("", "unknown") and filters["area"] not in context["areas"]:
            context["error"] = "Choose an available area."
    if context.get("error"):
        return render(request, "sales/sellingout_transactions.html", context)

    sales = SellingOut.objects.filter(
        deleted=False, status=1, invoice_date__range=(date_from, date_to)
    )
    sales = apply_business_scope(sales, allowed_business_ids, field="item__product__business_id")
    if filters["business"]:
        sales = sales.filter(item__product__business_id=int(filters["business"]))
    if filters["area"] == "unknown":
        sales = sales.filter(branch__isnull=True, outlet__branch__isnull=True)
    elif filters["area"]:
        sales = sales.filter(
            Q(branch__shortname__iexact=filters["area"])
            | Q(branch__isnull=True, outlet__branch__shortname__iexact=filters["area"])
        )
    if filters["state"] == "outlet":
        sales = sales.filter(outlet__isnull=True)
    elif filters["state"] == "customer":
        sales = sales.filter(customer__isnull=True)
    if filters["q"]:
        value = filters["q"]
        sales = sales.filter(
            Q(invoice_number__icontains=value) | Q(outlet__name__icontains=value)
            | Q(outlet__code__icontains=value) | Q(outlet__code1__icontains=value)
            | Q(customer__name__icontains=value) | Q(outlet__customer__name__icontains=value)
        )
    sales = sales.select_related(
        "branch", "outlet__branch", "outlet__customer", "customer",
        "distributor", "item__product__subgroup",
    ).order_by("-invoice_date", "-id")
    page = Paginator(sales, 50).get_page(request.GET.get("page"))
    query = request.GET.copy()
    query.pop("page", None)
    context.update({
        "ready": True,
        "page": page,
        "rows": _transaction_rows(list(page.object_list), today),
        "filter_query": query.urlencode(),
    })
    return render(request, "sales/sellingout_transactions.html", context)
