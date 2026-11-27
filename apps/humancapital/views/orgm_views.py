"""Organization Management: one console (Organization / Position / Employee / Assignment / Organogram) over the
existing Human Capital models, forms and views. Nothing here replaces the original pages; forms, soft delete,
status toggles and the organogram data are reused from them."""
import hashlib
from datetime import date, timedelta
from urllib.parse import urlsplit

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import transaction
from django.db.models import Count, Exists, IntegerField, Max, OuterRef, Prefetch, Q, Subquery
from django.db.models.functions import Coalesce, Lower
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone, translation
from django.utils.dateparse import parse_date
from django.utils.http import url_has_allowed_host_and_scheme, urlencode
from django.views import View
from django.views.generic import TemplateView

from apps.base.context_processors import has_access
from apps.base.datatable.views_datatable import AjaxDatatable, ordered_by_column
from apps.base.mixins import ConsoleStaffRequiredMixin
from apps.base.models.people_models import Person
from apps.base.models.site_models import Sites
from apps.base.utils.console_i18n_utils import ct, ct_lazy as _
from apps.base.utils.console_nav_utils import safe_next
from apps.base.views.console_transfer_views import ConsoleExport
from apps.humancapital.forms.assignment_forms import EmployeeAssignmentForm
from apps.humancapital.forms.employee_forms import EmployeePersonForm
from apps.humancapital.models.employee_models import Employee, EmployeeLevel, log_related_update
from apps.humancapital.models.structure_models import Assignment, Organization, OrganizationType, Position
from apps.humancapital.views import assignment_views, employee_views, organization_views, position_views
from apps.humancapital.views.humancapital_views import (
    _assignments_for_organogram, _occupied_position_ids, build_organogram_context,
)
from apps.humancapital.views.mixins_views import HumanCapitalViewLogMixin

LOG_MODULE = "Human Capital"
MENU_CODE = "CMS-MENU-HCD-ORGM"  # sidebar link (cms 0032)
MENU_CODES = {MENU_CODE, "HC-ORG-ORGM"}
VERSION_CACHE_KEY = "orgm:structure_version"
VERSION_CACHE_SECONDS = 10  # many open organograms poll; the DB is asked at most every 10s


# ---------------------------------------------------------------- helpers

def _d(value):
    return value.strftime("%b %d, %Y") if value else ""


def current_assignments():
    """Assignments holding a position today (same rule as the organogram)."""
    return _assignments_for_organogram()


def employee_name(emp):
    if emp is None:
        return ""
    person = getattr(emp, "person", None)
    return ((person.name if person else "") or emp.name or "").strip()


def holder_rows(assignments):
    return [{"assignment_id": a.pk, "employee_id": a.employee_id, "name": employee_name(a.employee) or a.name or "",
             "code": a.employee.code if a.employee else "", "title": a.title.name if a.title_id else ""}
            for a in assignments]


def console_choices(choices):
    """Model choices relabelled with console (ID/EN) translations of their English text."""
    with translation.override("en"):
        return tuple((value, _(str(label))) for value, label in choices)


MOVEMENT_CHOICES = console_choices(Assignment.MOVEMENT_CHOICES)
EMPLOYMENT_STATUS_CHOICES = console_choices(Assignment.EMPLOYMENT_STATUS_CHOICES)
TERMINATION_CHOICES = console_choices(Assignment.TERMINATION_CHOICES)
MOVEMENT_LABELS, STATUS_LABELS, TERMINATION_LABELS = (dict(c) for c in (MOVEMENT_CHOICES, EMPLOYMENT_STATUS_CHOICES, TERMINATION_CHOICES))


def track_record(assignments):
    """Employee history as events, newest first: each assignment's movement with what changed versus the previous
    one, then a termination event when the employee left the company."""
    events, prev = [], None
    for a in sorted((x for x in assignments if x.position_id), key=lambda x: (x.effective or date.min, x.pk)):  # blank rows aren't moves
        pos, org = a.position, a.position.organization if a.position_id else None
        changes = []
        if prev:
            p_pos = prev.position
            p_org = p_pos.organization if p_pos else None
            for label, before, after in (
                    (ct("Position"), getattr(p_pos, "name", ""), getattr(pos, "name", "")),
                    (ct("Level"), f"L{p_pos.level}" if p_pos and p_pos.level is not None else "", f"L{pos.level}" if pos and pos.level is not None else ""),
                    (ct("Organization"), getattr(p_org, "name", ""), getattr(org, "name", "")),
                    (ct("Location"), getattr(prev.site, "name", ""), getattr(a.site, "name", "")),
                    (ct("Employment status"), str(STATUS_LABELS.get(prev.employment_status, "")), str(STATUS_LABELS.get(a.employment_status, "")))):
                if before != after:
                    changes.append({"label": label, "before": before or "—", "after": after or "—"})
        events.append({"date": a.effective, "kind": a.movement_type or "change", "a": a, "changes": changes,
                       "label": MOVEMENT_LABELS.get(a.movement_type) or ct("Change"),
                       "status": STATUS_LABELS.get(a.employment_status, ""), "org": org})
        if a.termination_reason:
            events.append({"date": a.terminated, "kind": "termination", "a": a, "changes": [], "label": ct("Terminated"),
                           "reason": TERMINATION_LABELS.get(a.termination_reason, ""), "org": org})
        prev = a
    for i, e in enumerate(events):
        e["seq"] = i
    return sorted(events, key=lambda e: (e["date"] or date.min, e["seq"]), reverse=True)


def organization_options(request):
    """Active organizations for the filter dropdown, plus the one a link pre-selected (?organization=)."""
    picked = request.GET.get("organization", "")
    extra = Q(pk=int(picked)) if picked.isdigit() else Q()
    return Organization.objects.filter(Q(status=1) | extra, deleted=False).order_by("name")


def service_length(hired, today):
    """Completed years and months since hire, as (number, unit) parts: [(20, "years"), (1, "month")]."""
    if not hired or hired > today:
        return []
    months = (today.year - hired.year) * 12 + today.month - hired.month - (today.day < hired.day)
    years, months = divmod(months, 12)
    parts = [(years, ct("year" if years == 1 else "years"))] if years else []
    if months or not years:
        parts.append((months, ct("month" if months == 1 else "months")))
    return parts


def ancestry(node):
    """An organization or position and its parents, from the top down, guarding against parent loops."""
    chain, seen = [], set()
    while node is not None and node.pk not in seen:
        seen.add(node.pk)
        chain.append(node)
        node = node.parent
    return list(reversed(chain))


def ended_q(today):
    """Assignments assignment_state() calls ended: started, and past their end date or inactive."""
    return (Q(terminated__lt=today) | ~Q(status=1)) & ~Q(effective__gt=today)


def assignment_state(a, today=None):
    today = today or timezone.localdate()
    if a.effective and a.effective > today:
        return "upcoming"
    if (a.terminated and a.terminated < today) or a.status != 1:
        return "ended"
    return "current"


def structure_version():
    """Changes whenever an organization, position, employee or assignment is added, edited or deleted."""
    def compute():
        parts = []
        for model in (Organization, Position, Employee, Assignment):
            agg = model._base_manager.aggregate(n=Count("pk"), c=Max("cat"), u=Max("uat"), d=Max("dat"))
            parts.append("|".join(str(agg[k]) for k in ("n", "c", "u", "d")))
        return hashlib.md5("#".join(parts).encode()).hexdigest()[:16]
    return cache.get_or_set(VERSION_CACHE_KEY, compute, VERSION_CACHE_SECONDS)


# The company (top-level organization) is drawn in Otsuka blue; other organizations get a stable hue.
COMPANY_ORG_STYLE = "--org-c:#0067B1;--org-bg:#E3EEF8;--org-fg:#0067B1"


def company_org_ids():
    return list(Organization.objects.filter(parent__isnull=True, deleted=False).values_list("pk", flat=True))


def can_use_orgm(request):
    """Superusers, and users whose sidebar shows the Organization Management link (same cached access)."""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return False
    if getattr(user, "is_superuser", False):
        return True
    return any(
        getattr(m, "code", "") in MENU_CODES or getattr(m, "url", "").rstrip("/") == "/humancapital/orgm"
        for menus in has_access(request)["menu_access"].values()
        for m in menus
    )


class OrgmAccessMixin(ConsoleStaffRequiredMixin):
    """Signed in and allowed the Organization Management menu."""
    refreshes_access = False

    def has_console_access(self):
        return can_use_orgm(self.request)


def in_use_reason(obj, active_only=False):
    """Why this can't be deleted (or, active_only, deactivated) yet; None if it can. Neither cascades, so it would
    leave sub-organizations, positions, holders or seats under something gone or inactive."""
    live = {"deleted": False} | ({"status": 1} if active_only else {})
    if isinstance(obj, Organization) and (Organization.objects.filter(parent=obj, **live).exists()
                                          or Position.objects.filter(organization=obj, **live).exists()):
        return ct("This organization still has sub-organizations or positions in use. Move, deactivate or delete them first.")
    if isinstance(obj, Position) and (current_assignments().filter(position=obj).exists()
                                      or Position.objects.filter(parent=obj, **live).exists()):
        return ct("This position still has a holder or positions reporting to it. End the assignment or move those positions first.")
    if isinstance(obj, Employee) and not active_only and current_assignments().filter(employee=obj, position__isnull=False).exists():
        return ct("This employee still holds a position. End the assignment first.")
    return None


class OrgmPage(OrgmAccessMixin, HumanCapitalViewLogMixin, TemplateView):
    login_url = reverse_lazy("login")
    tab = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["active_orgm_tab"] = self.tab
        context["orgm_palette"] = {"company": company_org_ids(), "style": COMPANY_ORG_STYLE}
        return context


class OrgmAjax(OrgmAccessMixin, AjaxDatatable):
    login_url = reverse_lazy("login")
    order_columns = []
    default_order = "pk"

    def get_order_field(self, request):
        return ordered_by_column(request, self.order_columns, self.default_order)

    @staticmethod
    def status_filter(qs, request, column):
        value = request.GET.get(f"columns[{column}][search][value]", "").strip()
        if value == "Active":
            return qs.filter(status=1)
        if value == "Inactive":
            return qs.exclude(status=1)
        return qs

    @staticmethod
    def int_param(request, name):
        value = request.GET.get(name, "")
        return int(value) if value.isdigit() else None


# ---------------------------------------------------------------- Organization

class OrganizationList(OrgmPage):
    template_name = "orgm/organization_list.html"
    tab, log_view, model = "organization", "List", Organization

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        has_positions = Exists(Position.objects.filter(organization=OuterRef("pk"), deleted=False))
        context.update(Organization.objects.filter(deleted=False).aggregate(
            total=Count("pk"), active=Count("pk", filter=Q(status=1)), top_level=Count("pk", filter=Q(parent__isnull=True)),
            empty=Count("pk", filter=~Q(has_positions))))
        context.update({
            "page_title": "HiveForest | " + ct("Organizations"),
            "types": OrganizationType.objects.filter(deleted=False, status=1).order_by("name"),
        })
        return context


class OrganizationAjax(OrgmAjax):
    model = Organization
    # Name | Type | Parent | Positions | Headcount | Status | Actions
    order_columns = ["name_lower", "type__name", "parent__name", "position_count", "headcount", "status", None]
    default_order = "name_lower"

    def get_queryset(self):
        # Sub-queries, not a JOIN + GROUP BY: they then run once per listed row instead of once per joined position.
        headcount = (current_assignments().filter(position__organization=OuterRef("pk")).order_by()
                     .values("position__organization").annotate(n=Count("pk")).values("n"))
        positions = (Position.objects.filter(organization=OuterRef("pk"), deleted=False).order_by()
                     .values("organization").annotate(n=Count("pk")).values("n"))
        return (Organization.objects.filter(deleted=False).select_related("type", "parent")
                .annotate(name_lower=Lower("name"),
                          position_count=Coalesce(Subquery(positions, output_field=IntegerField()), 0),
                          headcount=Coalesce(Subquery(headcount, output_field=IntegerField()), 0)))

    def get_search_filter(self, value):
        return (Q(name__icontains=value) | Q(code__icontains=value) | Q(shortname__icontains=value)
                | Q(type__name__icontains=value) | Q(parent__name__icontains=value))

    def apply_column_filters(self, qs, request):
        qs = self.status_filter(qs, request, 5)
        type_id = self.int_param(request, "type")
        return qs.filter(type_id=type_id) if type_id else qs

    def format_row(self, o):
        return {"id": o.pk, "name": o.name, "code": o.code, "shortname": o.shortname or "",
                "type": o.type.name if o.type_id else "",
                "parent": {"id": o.parent_id, "name": o.parent.name} if o.parent_id else None,
                "position_count": o.position_count, "headcount": o.headcount,
                "status": "Active" if o.status == 1 else "Inactive"}


class OrganizationDetail(OrgmPage):
    template_name = "orgm/organization_detail.html"
    tab, log_view, model = "organization", "Detail", Organization

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        org = get_object_or_404(Organization.objects.select_related("type", "parent"), pk=self.kwargs["pk"], deleted=False)
        positions = list(Position.objects.filter(organization=org, deleted=False).select_related("parent", "title")
                         .prefetch_related(Prefetch("assignment_set", queryset=current_assignments(), to_attr="holders"))
                         .order_by("level", "name"))
        for p in positions:
            p.holder_rows = holder_rows(p.holders)
        people = [row | {"position": p} for p in positions for row in p.holder_rows]
        children = (Organization.objects.filter(parent=org, deleted=False).select_related("type")
                    .annotate(position_count=Count("position", filter=Q(position__deleted=False))).order_by("name"))
        context.update({
            "org": org, "chain": ancestry(org)[:-1], "positions": positions, "people": people,
            "children": children, "filled": sum(1 for p in positions if p.holders),
            "vacant": sum(1 for p in positions if not p.holders and p.status == 1),
        })
        return context


# ---------------------------------------------------------------- Position

class PositionList(OrgmPage):
    template_name = "orgm/position_list.html"
    tab, log_view, model = "position", "List", Position

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        occupied = _occupied_position_ids()
        context.update(Position.objects.filter(deleted=False).aggregate(
            total=Count("pk"), filled=Count("pk", filter=Q(status=1, pk__in=occupied)),
            vacant=Count("pk", filter=Q(status=1) & ~Q(pk__in=occupied))))
        context.update({
            "page_title": "HiveForest | " + ct("Positions"),
            "multi": current_assignments().values("position").annotate(n=Count("pk")).filter(n__gt=1).count(),
            "organizations": organization_options(self.request),
        })
        return context


class PositionAjax(OrgmAjax):
    model = Position
    # Position | Organization | Reports to | Level | Holder | Status | Actions
    order_columns = ["name_lower", "organization__name", "parent__name", "level", "holder_count", "status", None]
    default_order = "name_lower"

    def get_queryset(self):
        holders = (current_assignments().filter(position=OuterRef("pk")).order_by()
                   .values("position").annotate(n=Count("pk")).values("n"))
        return (Position.objects.filter(deleted=False).select_related("organization", "parent", "title")
                .annotate(name_lower=Lower("name"), holder_count=Coalesce(Subquery(holders, output_field=IntegerField()), 0))
                .prefetch_related(Prefetch("assignment_set", queryset=current_assignments(), to_attr="holders")))

    def get_search_filter(self, value):
        return (Q(name__icontains=value) | Q(code__icontains=value) | Q(organization__name__icontains=value)
                | Q(parent__name__icontains=value)
                | Q(pk__in=current_assignments().filter(Q(employee__name__icontains=value) | Q(employee__code__icontains=value))
                    .values("position")))

    def apply_column_filters(self, qs, request):
        qs = self.status_filter(qs, request, 5)
        org_id = self.int_param(request, "organization")
        if org_id:
            qs = qs.filter(organization_id=org_id)
        if request.GET.get("vacant") == "1":
            qs = qs.filter(status=1, holder_count=0)
        return qs

    def format_row(self, p):
        return {"id": p.pk, "name": p.name, "code": p.code, "level": p.level,
                "title": p.title.name if p.title_id else "",
                "organization": {"id": p.organization_id, "name": p.organization.name} if p.organization_id else None,
                "parent": {"id": p.parent_id, "name": p.parent.name} if p.parent_id else None,
                "holders": holder_rows(p.holders), "status": "Active" if p.status == 1 else "Inactive"}


class PositionDetail(OrgmPage):
    template_name = "orgm/position_detail.html"
    tab, log_view, model = "position", "Detail", Position

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        position = get_object_or_404(Position.objects.select_related("organization", "parent", "title"),
                                     pk=self.kwargs["pk"], deleted=False)
        holders = list(current_assignments().filter(position=position))
        history = list(Assignment.objects.filter(position=position, deleted=False)
                       .select_related("employee", "employee__person", "title").order_by("-effective", "-pk"))
        today = timezone.localdate()
        past_started = False
        for a in history:
            a.state, a.person_name = assignment_state(a, today), employee_name(a.employee) or a.name
            if a.state == "ended" and not past_started:
                a.first_past = past_started = True  # "Previous holders" divider goes above this one
        reports = list(Position.objects.filter(parent=position, deleted=False).select_related("organization")
                       .prefetch_related(Prefetch("assignment_set", queryset=current_assignments(), to_attr="holders"))
                       .order_by("level", "name"))
        for r in reports:
            r.holder_rows = holder_rows(r.holders)
        context.update({
            "position": position, "chain": ancestry(position)[:-1], "holders": holder_rows(holders),
            "history": history, "reports": reports,
        })
        return context


# ---------------------------------------------------------------- Employee

class EmployeeList(OrgmPage):
    template_name = "orgm/employee_list.html"
    tab, log_view, model = "employee", "List", Employee

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        seated = Exists(current_assignments().filter(employee=OuterRef("pk")))
        context.update(Employee.objects.filter(deleted=False).aggregate(
            total=Count("pk"), active=Count("pk", filter=Q(status=1)),
            probation=Count("pk", filter=Q(status=1, employment_status=Employee.EMPLOYMENT_PROBATION)),
            unassigned=Count("pk", filter=Q(status=1) & ~Q(seated))))
        context.update({
            "page_title": "HiveForest | " + ct("Employees"),
            "levels": EmployeeLevel.objects.filter(deleted=False, status=1).order_by("sort_rank", "name"),
            "organizations": organization_options(self.request),
        })
        return context


class EmployeeAjax(OrgmAjax):
    model = Employee
    # Employee | Level | Current position | Hired | Status | Actions
    order_columns = ["name_lower", "employee_level__name", None, "hired", "status", None]
    default_order = "name_lower"

    def get_queryset(self):
        # Only the columns the rows show; person is prefetched for the listed rows (joining it scans the large table).
        positions = (current_assignments().select_related(None).select_related("position__organization")
                     .only("employee_id", "position__name", "position__organization__name"))
        people = Person.objects.only("name")
        return (Employee.objects.filter(deleted=False).select_related("employee_level")
                .annotate(name_lower=Lower("name"))
                .prefetch_related(Prefetch("person", queryset=people), Prefetch("assignment_set", queryset=positions, to_attr="current")))

    def get_search_filter(self, value):
        return (Q(name__icontains=value) | Q(code__icontains=value) | Q(email__icontains=value)
                | Q(person__first_name__icontains=value) | Q(person__last_name__icontains=value))

    def apply_column_filters(self, qs, request):
        qs = self.status_filter(qs, request, 4)
        level_id = self.int_param(request, "level")
        if level_id:
            qs = qs.filter(employee_level_id=level_id)
        if request.GET.get("probation") == "1":
            qs = qs.filter(employment_status=Employee.EMPLOYMENT_PROBATION)
        if request.GET.get("unassigned") == "1":
            qs = qs.exclude(pk__in=current_assignments().values("employee"))
        org_id = self.int_param(request, "organization")  # people holding a seat there today (= the org's headcount)
        if org_id:
            qs = qs.filter(pk__in=current_assignments().filter(position__organization_id=org_id).values("employee"))
        return qs

    def format_row(self, e):
        return {"id": e.pk, "name": employee_name(e), "code": e.code, "email": e.email or "",
                "level": e.employee_level.name if e.employee_level_id else "",
                "probation": e.employment_status == Employee.EMPLOYMENT_PROBATION,
                "positions": [{"id": a.position_id, "name": a.position.name,
                               "organization": a.position.organization.name if a.position.organization_id else ""}
                              for a in e.current if a.position_id],
                "hired": _d(e.hired), "status": "Active" if e.status == 1 else "Inactive"}


class EmployeeDetail(OrgmPage):
    template_name = "orgm/employee_detail.html"
    tab, log_view, model = "employee", "Detail", Employee

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        emp = get_object_or_404(Employee.objects.select_related("person", "person__gender", "employee_level"),
                                pk=self.kwargs["pk"], deleted=False)
        today = timezone.localdate()
        timeline = list(Assignment.objects.filter(employee=emp, deleted=False)
                        .select_related("position", "position__organization", "position__parent", "title", "site")
                        .order_by("-effective", "-pk"))
        for a in timeline:
            a.state = assignment_state(a, today)
        current = [a for a in timeline if a.state == "current" and a.position_id]
        children = list(Position.objects.filter(parent__in=[a.position_id for a in current], deleted=False, status=1))
        holders = {}  # position id -> current assignments, one query for managers and reports
        for h in current_assignments().filter(position__in=[a.position.parent_id for a in current if a.position.parent_id]
                                                          + [c.pk for c in children]):
            holders.setdefault(h.position_id, []).append(h)
        managers = [row | {"position": a.position.parent} for a in current if a.position.parent_id
                    for row in holder_rows(holders.get(a.position.parent_id, []))]
        reports = [row for c in children
                   for row in ([r | {"position": c} for r in holder_rows(holders.get(c.pk, []))] or [{"position": c}])]
        context.update({
            "emp": emp, "name": employee_name(emp), "timeline": timeline, "current": current, "events": track_record(timeline),
            "managers": managers, "reports": reports,
            "service": service_length(emp.hired, today),
        })
        return context


# ---------------------------------------------------------------- Assignment

class AssignmentList(OrgmPage):
    template_name = "orgm/assignment_list.html"
    tab, log_view, model = "assignment", "List", Assignment

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.localdate()
        context.update(current_assignments().aggregate(
            current=Count("pk"), ending=Count("pk", filter=Q(terminated__isnull=False, terminated__lte=today + timedelta(days=30)))))
        context.update(Assignment.objects.filter(deleted=False).aggregate(
            started=Count("pk", filter=Q(effective__year=today.year, effective__month=today.month)),
            ended=Count("pk", filter=ended_q(today))))
        context.update({
            "page_title": "HiveForest | " + ct("Assignments"),
            "organizations": Organization.objects.filter(deleted=False, status=1).order_by("name"),
            "movement_choices": MOVEMENT_CHOICES, "employment_choices": EMPLOYMENT_STATUS_CHOICES,
        })
        return context


class AssignmentAjax(OrgmAjax):
    model = Assignment
    # Employee | Position | Movement | Employment | Period | State | Status | Actions
    order_columns = ["employee_lower", "position__name", "movement_type", "employment_status", "effective", None, "status", None]
    default_order = "employee_lower"

    def get_queryset(self):
        return (Assignment.objects.filter(deleted=False)
                .select_related("employee", "employee__person", "position", "position__organization", "title", "site")
                .annotate(employee_lower=Lower(Coalesce("employee__name", "name"))))

    def get_search_filter(self, value):
        return (Q(employee__name__icontains=value) | Q(employee__code__icontains=value) | Q(position__name__icontains=value)
                | Q(position__organization__name__icontains=value) | Q(title__name__icontains=value) | Q(name__icontains=value))

    def apply_column_filters(self, qs, request):
        qs = self.status_filter(qs, request, 6)
        today = timezone.localdate()
        movement = request.GET.get("movement", "")
        if movement == "termination":
            qs = qs.exclude(termination_reason="")
        elif movement in MOVEMENT_LABELS:
            qs = qs.filter(movement_type=movement)
        if request.GET.get("employment", "") in STATUS_LABELS:
            qs = qs.filter(employment_status=request.GET["employment"])
        state = request.GET.get("state", "")
        if state == "current":
            qs = qs.filter(pk__in=current_assignments().values("pk"))
        elif state == "upcoming":
            qs = qs.filter(effective__gt=today)
        elif state == "ended":
            qs = qs.filter(ended_q(today))
        org_id = self.int_param(request, "organization")
        return qs.filter(position__organization_id=org_id) if org_id else qs

    def format_row(self, a):
        return {"id": a.pk, "employee": {"id": a.employee_id, "name": employee_name(a.employee) or a.name or "",
                                         "code": a.employee.code if a.employee else ""},
                "position": {"id": a.position_id, "name": a.position.name,
                             "organization": a.position.organization.name if a.position.organization_id else ""}
                if a.position_id else None,
                "title": a.title.name if a.title_id else "", "effective": _d(a.effective), "terminated": _d(a.terminated),
                "movement": {"value": a.movement_type, "label": str(MOVEMENT_LABELS.get(a.movement_type, ""))},
                "termination": str(TERMINATION_LABELS.get(a.termination_reason, "")),
                "employment": str(STATUS_LABELS.get(a.employment_status, "")),
                "state": assignment_state(a), "status": "Active" if a.status == 1 else "Inactive"}


class AssignmentDetail(OrgmPage):
    template_name = "orgm/assignment_detail.html"
    tab, log_view, model = "assignment", "Detail", Assignment

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        a = get_object_or_404(Assignment.objects.select_related("employee", "employee__person", "position", "site",
                                                                "position__organization", "position__parent", "title"),
                              pk=self.kwargs["pk"], deleted=False)
        today = timezone.localdate()
        seat = list(Assignment.objects.filter(position=a.position_id, deleted=False).exclude(position__isnull=True)
                    .select_related("employee", "employee__person", "title").order_by("-effective", "-pk"))
        other = list(Assignment.objects.filter(employee=a.employee_id, deleted=False).exclude(pk=a.pk)
                     .exclude(employee__isnull=True).select_related("position", "position__organization", "title")
                     .order_by("-effective", "-pk"))
        for row in seat + other:
            row.state, row.person_name = assignment_state(row, today), employee_name(row.employee) or row.name
        context.update({"movement": MOVEMENT_LABELS.get(a.movement_type, ""), "employment": STATUS_LABELS.get(a.employment_status, ""),
                        "termination": TERMINATION_LABELS.get(a.termination_reason, "")})
        context.update({"a": a, "state": assignment_state(a, today), "person": employee_name(a.employee) or a.name,
                        "seat": seat, "other": other})
        return context


# ---------------------------------------------------------------- Forms (reuse the existing Create/Update views)

class OrgmFormMixin(OrgmAccessMixin):
    """Existing Human Capital create/edit views, shown in the console layout. Save returns to the console,
    Apply stays on the form."""
    template_name = "orgm/form.html"
    login_url = reverse_lazy("login")
    tab = entity = ""
    sections = ()  # (title, icon, (field names,))
    list_url = detail_url = edit_url = ""

    def get_initial(self):
        initial = super().get_initial()
        for name in self.prefill:
            if self.request.GET.get(name, "").isdigit():
                initial[name] = self.request.GET[name]
        return initial

    prefill = ()

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        # Console dropdowns list options on open instead of waiting for 2 typed characters.
        for field in form.fields.values():
            if "data-minimum-input-length" in field.widget.attrs:
                field.widget.attrs["data-minimum-input-length"] = 0
        return form

    def origin_url(self):
        """Page the form was opened from: ?next= / posted next, else the referring page on this site, else the list."""
        fallback = reverse(self.list_url)
        referer = self.request.META.get("HTTP_REFERER", "")
        if self.request.method == "GET" and url_has_allowed_host_and_scheme(
                referer, allowed_hosts={self.request.get_host()}, require_https=self.request.is_secure()):
            parts = urlsplit(referer)
            if parts.path != self.request.path:
                fallback = parts.path + (f"?{parts.query}" if parts.query else "")
        return safe_next(self.request, fallback)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form = context["form"]
        context.update({
            "active_orgm_tab": self.tab, "entity": self.entity, "mode": "edit" if self.object else "add",
            "back_url": self.origin_url(),
            "list_url": reverse(self.list_url),
            "sections": [{"title": ct(title), "icon": icon, "fields": [form[n] for n in names if n in form.fields]}
                         for title, icon, names in self.sections],
        })
        return context

    def structure_errors(self, form):
        """Edits that would break the structure: a parent loop, or deactivating something still in use."""
        obj, data = form.instance, form.cleaned_data
        if not obj.pk:
            return
        if data.get("parent") is not None and obj.pk in {n.pk for n in ancestry(data["parent"])}:  # under itself
            form.add_error("parent", ct("This would place it under itself. Choose a parent outside its own branch."))
        if "status" in form.changed_data and str(data.get("status")) != "1":
            if reason := in_use_reason(type(obj).objects.get(pk=obj.pk), active_only=True):
                form.add_error("status", reason)

    def form_valid(self, form):
        self.structure_errors(form)
        if form.errors:
            return self.form_invalid(form)
        self.object = form.save()
        back = self.origin_url()
        if self.request.POST.get("action") == "apply":
            messages.success(self.request, ct("Changes applied."))
            return redirect(f"{reverse(self.edit_url, args=[self.object.pk])}?{urlencode({'next': back})}")
        messages.success(self.request, ct("Saved."))
        # Back to where the user started; from the plain list, open the saved record instead.
        if urlsplit(back).path != reverse(self.list_url):
            return redirect(back)
        return redirect(reverse(self.detail_url, args=[self.object.pk]))


ORG_SECTIONS = (
    ("Identity", "far fa-building", ("name", "code", "initial", "shortname")),
    ("Structure", "fas fa-sitemap", ("type", "parent")),
    ("Period & status", "far fa-calendar-alt", ("effective", "terminated", "status")),
    ("Notes", "far fa-sticky-note", ("description", "remark")),
)


class OrganizationCreate(OrgmFormMixin, organization_views.Create):
    tab, entity, sections, log_view = "organization", "organization", ORG_SECTIONS, "Create"
    list_url, detail_url, edit_url = "humancapital:orgm-organization-list", "humancapital:orgm-organization-detail", "humancapital:orgm-organization-edit"
    prefill = ("parent", "type")
    object = None


class OrganizationUpdate(OrgmFormMixin, organization_views.Update):
    tab, entity, sections, log_view = "organization", "organization", ORG_SECTIONS, "Update"
    list_url, detail_url, edit_url = OrganizationCreate.list_url, OrganizationCreate.detail_url, OrganizationCreate.edit_url

    def get_queryset(self):
        return Organization.objects.filter(deleted=False)


POSITION_SECTIONS = (
    ("Identity", "far fa-id-badge", ("name", "code", "initial", "shortname")),
    ("Place in the structure", "fas fa-sitemap", ("organization", "parent", "level", "title")),
    ("Period & status", "far fa-calendar-alt", ("effective", "terminated", "status")),
    ("Notes", "far fa-sticky-note", ("description", "remark")),
)


class PositionCreate(OrgmFormMixin, position_views.Create):
    tab, entity, sections, log_view = "position", "position", POSITION_SECTIONS, "Create"
    list_url, detail_url, edit_url = "humancapital:orgm-position-list", "humancapital:orgm-position-detail", "humancapital:orgm-position-edit"
    prefill = ("organization", "parent", "title")
    object = None


class PositionUpdate(OrgmFormMixin, position_views.Update):
    tab, entity, sections, log_view = "position", "position", POSITION_SECTIONS, "Update"
    list_url, detail_url, edit_url = PositionCreate.list_url, PositionCreate.detail_url, PositionCreate.edit_url

    def get_queryset(self):
        return Position.objects.filter(deleted=False)


class OrgmEmployeeForm(EmployeePersonForm):
    """Employee form plus Email: the model needs one to create the employee and their login."""
    email = forms.EmailField(label="Email", required=False, widget=forms.EmailInput(attrs={"class": "form-control form-control-sm"}))

    class Meta(EmployeePersonForm.Meta):
        fields = EmployeePersonForm.Meta.fields + ["email"]

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip()
        if not email and not self.instance.pk:
            raise forms.ValidationError(ct("Email is required for a new employee (it creates their login)."))
        if email and Employee.objects.filter(email__iexact=email, deleted=False).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(ct("Another employee already uses this email."))
        logins = get_user_model().objects.filter(Q(username__iexact=email) | Q(email__iexact=email)) if email else None
        if logins is not None and self.instance.user_id:
            logins = logins.exclude(pk=self.instance.user_id)
        if logins is not None and (email.lower() != (self.instance.email or "").lower()) and logins.exists():
            raise forms.ValidationError(ct("A login with this email already exists."))  # the login follows the email
        return email or self.instance.email

    def save(self, commit=True):
        """A rename also refreshes the display names copied from it (person, employee, login) unless the
        person's display name was set by hand."""
        person = self.instance.person
        old_auto = " ".join(filter(None, [person.first_name, person.middle_name, person.last_name])) if person else None
        old_display = person.name if person else None
        person_fields = ("name", "first_name", "middle_name", "last_name", "nickname", "initial", "gender_id", "dob", "national_id", "tax_id")
        old_person = {f: getattr(person, f) for f in person_fields} if person else None
        employee = super().save(commit=False)
        person = employee.person
        if old_display is None or old_display == old_auto:
            person.name = " ".join(filter(None, [person.first_name, person.middle_name, person.last_name]))
            person.save(update_fields=["name"])
            employee.name = person.name
        if commit:
            employee.save()
            new_person = {f: getattr(person, f) for f in person_fields}
            if old_person and new_person != old_person:  # Person has no automatic log
                log_related_update(employee, "Employee Person", f"Updated personal details of employee '{employee.name}'.",
                                   old_person, new_person)
            names = {"first_name": (person.first_name or "")[:150], "last_name": (person.last_name or "")[:150]}
            if employee.user_id and get_user_model().objects.filter(pk=employee.user_id).exclude(**names).update(**names):
                log_related_update(employee, "Employee Login", f"Login name follows employee '{employee.name}'.", {}, names)
        return employee


EMPLOYEE_SECTIONS = (
    ("Person", "far fa-user", ("first_name", "middle_name", "last_name", "nickname", "initial", "gender", "dob")),
    ("Identity numbers", "far fa-id-card", ("national_id", "tax_id")),
    ("Employment", "fas fa-briefcase", ("code", "email", "employee_level", "employment_status", "hired", "terminated", "status")),
    ("Notes", "far fa-sticky-note", ("description", "remark")),
)


class EmployeeCreate(OrgmFormMixin, employee_views.Create):
    tab, entity, sections, log_view = "employee", "employee", EMPLOYEE_SECTIONS, "Create"
    form_class = OrgmEmployeeForm
    list_url, detail_url, edit_url = "humancapital:orgm-employee-list", "humancapital:orgm-employee-detail", "humancapital:orgm-employee-edit"
    object = None


class EmployeeUpdate(OrgmFormMixin, employee_views.Update):
    tab, entity, sections, log_view = "employee", "employee", EMPLOYEE_SECTIONS, "Update"
    form_class = OrgmEmployeeForm
    list_url, detail_url, edit_url = EmployeeCreate.list_url, EmployeeCreate.detail_url, EmployeeCreate.edit_url

    def get_queryset(self):
        return Employee.objects.filter(deleted=False)


ASSIGNMENT_SECTIONS = (
    ("Who and where", "fas fa-user-tag", ("employee", "position", "holder_action", "title", "site")),
    ("Movement", "fas fa-route", ("movement_type", "employment_status")),
    ("Period & status", "far fa-calendar-alt", ("effective", "terminated", "termination_reason", "status")),
    ("Reference", "fas fa-hashtag", ("code", "name", "initial", "shortname")),
    ("Notes", "far fa-sticky-note", ("description", "remark")),
)


def other_holders(position, exclude_pk=None):
    """Assignments holding this position today, other than the one being saved."""
    return current_assignments().filter(position=position).exclude(pk=exclude_pk)


class HolderReplaceMixin:
    """Assigning someone to a position that already has a holder replaces them by default (their assignment ends the
    day before the new one starts); "keep" adds another holder instead."""

    def form_valid(self, form):
        position = form.cleaned_data.get("position")
        is_new_seat = not (self.object and self.object.pk) or "position" in form.changed_data
        replaced = []
        if position and is_new_seat and form.cleaned_data.get("holder_action") != "keep":
            replaced = list(other_holders(position, self.object.pk if self.object else None))
        with transaction.atomic():
            response = super().form_valid(form)
            start = self.object.effective or timezone.localdate()
            for holder in replaced:
                assignment_views._close_assignment_row(holder, assignment_views._replacement_close_date(holder, start), self.request.user)
        if replaced:
            messages.info(self.request, ct("Replaced {names}: their assignment ends on {date}.")
                          .replace("{names}", ", ".join(employee_name(h.employee) or h.name or "" for h in replaced))
                          .replace("{date}", _d(assignment_views._replacement_close_date(replaced[0], start))))
        return response


class OrgmAssignmentForm(EmployeeAssignmentForm):
    """Assignment form with Name optional (left blank it becomes "Employee - Position") plus the track record:
    location, movement type (blank = suggested on save), employment status and, when leaving, the reason."""
    site = forms.ModelChoiceField(label=_("Location"), queryset=Sites.objects.filter(deleted=False, status=1).order_by("name"),
                                  required=False, empty_label=_("Same as before"))
    movement_type = forms.ChoiceField(label=_("Movement type"), required=False,
                                      choices=(("", _("Detect automatically")),) + MOVEMENT_CHOICES)
    employment_status = forms.ChoiceField(label=_("Employment status"), choices=EMPLOYMENT_STATUS_CHOICES,
                                          initial=Assignment.STATUS_PERMANENT)
    termination_reason = forms.ChoiceField(label=_("Leaving the company?"), required=False,
                                           choices=(("", _("No, still employed")),) + TERMINATION_CHOICES)
    holder_action = forms.ChoiceField(label=_("Current holder"), required=False, initial="replace",
                                      choices=(("replace", _("Replace current holder")), ("keep", _("Keep and add another holder"))))

    class Meta(EmployeeAssignmentForm.Meta):
        fields = EmployeeAssignmentForm.Meta.fields + ["site", "movement_type", "employment_status", "termination_reason"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["name"].required = False
        self.fields["name"].widget.attrs.pop("required", None)
        for name in ("code", "name"):  # Assignment.save() rebuilds both from employee, position and start date
            self.fields[name].disabled = True
            self.fields[name].help_text = _("Filled in automatically.")

    def clean(self):
        cleaned = super().clean()
        if not (cleaned.get("name") or "").strip():
            parts = [employee_name(cleaned.get("employee")), getattr(cleaned.get("position"), "name", "")]
            cleaned["name"] = " - ".join(p for p in parts if p)[:100] or ct("Assignment")
        if cleaned.get("termination_reason") and not cleaned.get("terminated"):
            self.add_error("terminated", ct("Enter the last working day when the employee is leaving."))
        return cleaned


class AssignmentCreate(HolderReplaceMixin, OrgmFormMixin, assignment_views.Create):
    tab, entity, sections, log_view = "assignment", "assignment", ASSIGNMENT_SECTIONS, "Create"
    form_class = OrgmAssignmentForm
    list_url, detail_url, edit_url = "humancapital:orgm-assignment-list", "humancapital:orgm-assignment-detail", "humancapital:orgm-assignment-edit"
    prefill = ("employee", "position", "title")
    object = None

    def get_initial(self):
        initial = super().get_initial()
        initial.setdefault("effective", timezone.localdate())
        return initial


class AssignmentUpdate(HolderReplaceMixin, OrgmFormMixin, assignment_views.Update):
    tab, entity, sections, log_view = "assignment", "assignment", ASSIGNMENT_SECTIONS, "Update"
    form_class = OrgmAssignmentForm
    list_url, detail_url, edit_url = AssignmentCreate.list_url, AssignmentCreate.detail_url, AssignmentCreate.edit_url

    def get_queryset(self):
        return Assignment.objects.filter(deleted=False)


class AssignmentSuggest(OrgmAccessMixin, View):
    """Suggested movement type / employment status / location for the form, from the employee's previous assignment."""
    login_url = reverse_lazy("login")

    def get(self, request):
        ids = {k: request.GET.get(k, "") for k in ("employee", "position", "site", "exclude")}
        effective = parse_date(request.GET.get("effective", "") or "") or timezone.localdate()
        holders = list(other_holders(ids["position"], int(ids["exclude"]) if ids["exclude"].isdigit() else None)) if ids["position"].isdigit() else []
        seat = {"holders": [employee_name(h.employee) or h.name or "" for h in holders],
                "ends": _d(assignment_views._replacement_close_date(holders[0], effective)) if holders else ""}
        employee = Employee.objects.filter(pk=ids["employee"], deleted=False).first() if ids["employee"].isdigit() else None
        if not employee:
            return JsonResponse({"movement_type": "", "employment_status": "", "previous": None} | seat)
        draft = Assignment(employee=employee, effective=effective,
                           position=Position.objects.filter(pk=ids["position"]).first() if ids["position"].isdigit() else None,
                           site_id=int(ids["site"]) if ids["site"].isdigit() else None)
        draft.pk = int(ids["exclude"]) if ids["exclude"].isdigit() else None
        prev = draft.previous_assignment()
        draft._fill_track_record()
        return JsonResponse({
            "movement_type": draft.movement_type, "employment_status": draft.employment_status,
            "previous": {"position": prev.position.name if prev.position_id else "", "level": prev.position.level if prev.position_id else None,
                         "site": prev.site.name if prev.site_id else ""} if prev else None,
        } | seat)


# ---------------------------------------------------------------- Soft delete (existing views, back to the console)

class DeleteGuardMixin:
    """Soft delete doesn't cascade: refuse while live records still depend on this one (they'd be orphaned)."""
    detail_url = ""

    def dispatch(self, request, *args, **kwargs):
        obj = get_object_or_404(self.model, pk=kwargs["pk"], deleted=False)
        if request.method == "POST" and (reason := in_use_reason(obj)):
            messages.error(request, reason)
            return redirect(reverse(self.detail_url, args=[obj.pk]))
        return super().dispatch(request, *args, **kwargs)


class OrganizationDelete(OrgmAccessMixin, DeleteGuardMixin, organization_views.SoftDel):
    url_list, detail_url, log_view = "humancapital:orgm-organization-list", "humancapital:orgm-organization-detail", "SoftDel"


class PositionDelete(OrgmAccessMixin, DeleteGuardMixin, position_views.SoftDel):
    url_list, detail_url, log_view = "humancapital:orgm-position-list", "humancapital:orgm-position-detail", "SoftDel"


class EmployeeDelete(OrgmAccessMixin, DeleteGuardMixin, employee_views.SoftDel):
    url_list, detail_url, log_view = "humancapital:orgm-employee-list", "humancapital:orgm-employee-detail", "SoftDel"


class AssignmentDelete(OrgmAccessMixin, assignment_views.SoftDel):
    url_list, log_view = "humancapital:orgm-assignment-list", "SoftDel"


class StatusToggle(OrgmAccessMixin, View):
    """Activate/deactivate through the existing change_status views, refusing to deactivate something still in use
    (an employee's seats and login follow in Employee.save)."""
    model = change_status = None

    def post(self, request, pk):
        obj = get_object_or_404(self.model, pk=pk, deleted=False)
        back = safe_next(request, reverse(f"humancapital:orgm-{self.model.__name__.lower()}-list"))
        if request.POST.get("next") and back != request.POST["next"]:
            return redirect(back)  # never follow a foreign next=
        if obj.status == 1 and (reason := in_use_reason(obj, active_only=True)):
            messages.error(request, reason)
            return redirect(back)
        return type(self).change_status(request, pk)


class OrganizationToggle(StatusToggle):
    model, change_status = Organization, organization_views.change_status


class PositionToggle(StatusToggle):
    model, change_status = Position, position_views.change_status


class EmployeeToggle(StatusToggle):
    model, change_status = Employee, employee_views.change_status


class AssignmentToggle(StatusToggle):
    model, change_status = Assignment, assignment_views.change_status


# ---------------------------------------------------------------- Export (Access Console export, Human Capital log)

class OrgmExport(ConsoleExport):
    log_module = LOG_MODULE

    def has_console_access(self):
        return can_use_orgm(self.request)


class OrganizationExport(OrgmExport):
    ajax_class, name = OrganizationAjax, "organizations"
    headers = ("Code", "Name", "Shortname", "Type", "Parent", "Positions", "Headcount", "Status")

    def row(self, o):
        return [o.code, o.name, o.shortname or "", o.type.name if o.type_id else "", o.parent.name if o.parent_id else "",
                o.position_count, o.headcount, "Active" if o.status == 1 else "Inactive"]


class PositionExport(OrgmExport):
    ajax_class, name = PositionAjax, "positions"
    headers = ("Code", "Position", "Organization", "Reports to", "Level", "Title", "Holders", "Status")

    def row(self, p):
        return [p.code, p.name, p.organization.name if p.organization_id else "", p.parent.name if p.parent_id else "",
                p.level if p.level is not None else "", p.title.name if p.title_id else "",
                ", ".join(h["name"] for h in holder_rows(p.holders)), "Active" if p.status == 1 else "Inactive"]


class EmployeeExport(OrgmExport):
    ajax_class, name = EmployeeAjax, "employees"
    headers = ("Code", "Name", "Email", "Level", "Employment", "Current positions", "Hired", "Status")

    def row(self, e):
        return [e.code, employee_name(e), e.email or "", e.employee_level.name if e.employee_level_id else "",
                e.get_employment_status_display(), ", ".join(a.position.name for a in e.current if a.position_id),
                e.hired.isoformat() if e.hired else "", "Active" if e.status == 1 else "Inactive"]


class AssignmentExport(OrgmExport):
    ajax_class, name = AssignmentAjax, "assignments"
    headers = ("Employee", "Employee code", "Position", "Organization", "Title", "Location", "Movement type", "Employment status",
               "Effective", "Terminated", "Termination reason", "State", "Status")

    def row(self, a):
        return [employee_name(a.employee) or a.name or "", a.employee.code if a.employee else "",
                a.position.name if a.position_id else "",
                a.position.organization.name if a.position_id and a.position.organization_id else "",
                a.title.name if a.title_id else "", a.site.name if a.site_id else "",
                str(MOVEMENT_LABELS.get(a.movement_type, "")), str(STATUS_LABELS.get(a.employment_status, "")),
                a.effective.isoformat() if a.effective else "", a.terminated.isoformat() if a.terminated else "",
                str(TERMINATION_LABELS.get(a.termination_reason, "")), assignment_state(a).title(),
                "Active" if a.status == 1 else "Inactive"]


# ---------------------------------------------------------------- Organogram

class Organogram(OrgmPage):
    template_name = "orgm/organogram.html"
    tab, log_view, model = "organogram", "Organogram", Position

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(build_organogram_context(self.request.GET))
        context.update({"page_title": "HiveForest | " + ct("Organogram"), "structure_version": structure_version(),
                        "termination_choices": [[v, str(t)] for v, t in TERMINATION_CHOICES]})
        return context


class OrganogramData(OrgmAccessMixin, View):
    """Chart data for the current filters; the page re-fetches it when structure_version changes."""
    login_url = reverse_lazy("login")

    def get(self, request):
        ctx = build_organogram_context(request.GET)
        return JsonResponse({
            "version": structure_version(),
            "chart": ctx["organogram_orgchart_data"],
            "history": ctx["organogram_history_data"],
            "as_of": ctx["as_of_date_iso"], "historical": ctx["is_historical_view"],
            "detached": ctx["detached_parent_root_count"],
        })


class OrganogramVersion(OrgmAccessMixin, View):
    login_url = reverse_lazy("login")

    def get(self, request):
        return JsonResponse({"version": structure_version()})


class ConsoleHome(OrgmAccessMixin, View):
    def get(self, request):
        return redirect("humancapital:orgm-organization-list")
