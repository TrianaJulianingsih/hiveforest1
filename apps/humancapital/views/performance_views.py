# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Performance Views                                    ║
# ║  Type: View                                                 ║
# ║  Purpose: Views for KPI Sheet, Team, Settings, Templates    ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/views/performance_views.py         ║
# ║  Created: 2026-10-14 by Antigravity                        ║
# ║  Updates: Consolidated into apps.humancapital              ║
# ╚════════════════════════════════════════════════════════════╝
from datetime import date
from decimal import Decimal
from itertools import groupby
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count, Q
from django.http import FileResponse, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.humancapital.models import Employee
from apps.humancapital.models.employee_models import EmployeeLevel
from apps.humancapital.models.structure_models import Position
from apps.humancapital.models.performance_kpi_models import (
    CoreValue,
    CoreValueBehavior,
    EmployeeKPILine,
    EmployeeKPIPeriod,
    KpiItem,
    KpiPeriod,
    KpiPerspective,
    KpiSheet,
    KpiTemplate,
    LevelWeight,
)
from apps.humancapital.forms.performance_forms import (
    EmployeeKPIPeriodManualForm,
    get_kpi_line_formset,
)
from apps.base.services.system_log_service import SystemLogService
from apps.base.models.system_log_models import LogAction
from apps.humancapital.services import performance_sheets_services as svc
from apps.humancapital.services.performance_scoring_services import (
    DISCIPLINARY_CHOICES,
    PROFICIENCY_BANDS,
    RATING_CSS,
    RATINGS,
    RATING_BELOW,
    SCORES,
)
from apps.humancapital.performance_utils import resolve_owner_employee
from apps.humancapital.services.performance_excel_import_services import import_workbook
from apps.humancapital.services.performance_excel_export_services import build_workbook

Status = KpiSheet.Status


# ── Helpers ──────────────────────────────────────────────────────────────────

def _int(value, default=None):
    return int(value) if value is not None and str(value).isdigit() else default


def _sheet_url(year, employee=None):
    params = {"year": year}
    if employee is not None:
        params["employee"] = employee.pk
    return f"{reverse('performance:my_kpi')}?{urlencode(params)}"


def _year_choices(extra=()):
    this_year = date.today().year
    years = set(KpiSheet.objects.filter(deleted=False).values_list("year", flat=True))
    years |= set(KpiPeriod.objects.filter(deleted=False).values_list("year", flat=True))
    return sorted(years | {this_year, this_year + 1} | set(extra), reverse=True)


def _hr_required(request):
    if svc.is_hr(request.user):
        return None
    messages.error(request, _("Only HCD Application Admin can open this page."))
    return redirect("performance:my_kpi")


def _kpi_sections(items):
    """KPI rows grouped by perspective, with weight / score sums and objective rowspans."""
    sections = []
    kpis = [it for it in items if it.item_type == KpiItem.ItemType.KPI]
    for perspective, group in groupby(kpis, key=lambda it: it.perspective):
        rows = list(group)
        for i, row in enumerate(rows):
            same_as_prev = i > 0 and row.objective.strip() == rows[i - 1].objective.strip()
            row.obj_rowspan = 0
            if not same_as_prev:
                span = 1
                while i + span < len(rows) and rows[i + span].objective.strip() == row.objective.strip():
                    span += 1
                row.obj_rowspan = span
        finals = [it.final_score for it in rows if it.final_score is not None]
        sections.append({
            "perspective": perspective,
            "rows": rows,
            "weight_sum": sum((it.weight or 0 for it in rows), Decimal("0")),
            "score_sum": sum(finals, Decimal("0")) if finals else None,
        })
    return sections


def _edit_sections(items):
    """Every active perspective (even empty ones) so rows can be added under each."""
    by_perspective = {}
    for it in items:
        if it.item_type == KpiItem.ItemType.KPI:
            by_perspective.setdefault(it.perspective_id, []).append(it)
    sections = [
        {"perspective": p, "rows": by_perspective.pop(p.pk, [])}
        for p in svc.active_perspectives()
    ]
    # Rows whose perspective was deactivated / removed stay editable at the end.
    for rows in by_perspective.values():
        sections.append({"perspective": rows[0].perspective, "rows": rows})
    # Show a shared objective once; blank rows below inherit it on save.
    for section in sections:
        previous = None
        for row in section["rows"]:
            row.edit_objective = "" if row.objective == previous else row.objective
            previous = row.objective
    return sections


# ── My KPI / employee sheet ──────────────────────────────────────────────────

@login_required
def my_kpi(request):
    """One page for the whole flow: create → targets → approval → scores → submitted."""
    hr = svc.is_hr(request.user)
    owner = resolve_owner_employee(request.user)
    data = request.POST if request.method == "POST" else request.GET
    year = _int(data.get("year"), date.today().year)

    employee, picked, superior = owner, False, False
    employee_id = _int(data.get("employee"))
    if employee_id and (owner is None or employee_id != owner.pk):
        target = get_object_or_404(Employee.objects.filter(deleted=False), pk=employee_id)
        superior = svc.is_superior_of(owner, target)
        if hr or superior:
            employee, picked = target, True
        else:
            messages.error(request, _("You can only open your own KPI or your team's."))
    if employee is not None:
        employee = Employee.objects.select_related("employee_level", "person").get(pk=employee.pk)

    sheet = None
    if employee is not None:
        sheet = KpiSheet.objects.filter(employee=employee, year=year, deleted=False).first()

    ctx = {
        "employee": employee,
        "picked": picked,
        "year": year,
        "years": _year_choices({year}),
        "hr": hr,
        "superior": superior,
        "today": date.today(),
        "sheet": sheet,
        "header": svc.employee_header(employee) if employee is not None else {},
        "back_url": _sheet_url(year, employee if picked else None),
    }

    if owner is not None and not picked:
        ctx["team"] = _team_rows(owner, year)

    if employee is None:
        if not hr:
            messages.error(
                request,
                _("Your user account is not linked to an employee. Contact HR to link your profile."),
            )
        return render(request, "performance/sheet.html", ctx)

    if sheet is None:
        return _no_sheet(request, ctx, employee, owner, year)
    return _sheet_page(request, ctx, sheet, owner)


def _team_rows(owner, year):
    """Direct reports of ``owner`` with their sheet for ``year`` (waiting ones first)."""
    reports = svc.direct_reports(owner)
    if not reports:
        return None
    sheets = {
        s.employee_id: s
        for s in KpiSheet.objects.filter(employee__in=reports, year=year, deleted=False)
    }
    rows = [{"employee": emp, "sheet": sheets.get(emp.pk)} for emp in reports]
    rows.sort(key=lambda r: (not (r["sheet"] and r["sheet"].sheet_status == Status.WAITING), r["employee"].name))
    return {
        "rows": rows,
        "waiting": sum(1 for r in rows if r["sheet"] and r["sheet"].sheet_status == Status.WAITING),
    }


def _no_sheet(request, ctx, employee, owner, year):
    hr = ctx["hr"]
    allowed = hr or ctx["superior"] or (owner is not None and owner.pk == employee.pk)
    win = svc.windows(year)
    can_create = allowed and (hr or win["plan_open"])
    previous = svc.previous_sheet(employee, year)
    colleagues = svc.colleague_sheets(employee, year)
    suggested, other_templates = svc.templates_for(employee)

    if request.method == "POST" and request.POST.get("action") == "create":
        if not can_create:
            messages.error(request, _("You cannot create this KPI now."))
            return redirect(ctx["back_url"])
        source = request.POST.get("source") or ""
        kind, _sep, ref = source.partition(":")
        copy_from = template = None
        if kind == "previous":
            copy_from = previous
        elif kind == "colleague":
            copy_from = next((sh for sh in colleagues if str(sh.pk) == ref), None)
        elif kind == "template":
            template = next((t for t in suggested + other_templates if str(t.pk) == ref), None)
        if kind not in ("", "blank") and copy_from is None and template is None:
            messages.error(request, _("Choose what to copy from."))
            return redirect(ctx["back_url"])
        svc.create_sheet(employee, year, copy_from=copy_from, template=template)
        if copy_from is not None or template is not None:
            label = template.name if template else f"{copy_from.employee.name} {copy_from.year}"
            messages.success(
                request,
                _("KPI %(year)s created from %(src)s. Review the targets, then submit them for approval.")
                % {"year": year, "src": label},
            )
        else:
            messages.success(request, _("KPI %(year)s created. Add the KPI targets.") % {"year": year})
        return redirect(ctx["back_url"])

    ctx.update({
        "can_create": can_create,
        "create_blocked": allowed and not can_create,
        "period": win["period"],
        "previous": previous,
        "colleagues": colleagues,
        "suggested_templates": suggested,
        "other_templates": other_templates,
    })
    return render(request, "performance/sheet.html", ctx)


def _sheet_page(request, ctx, sheet, owner):
    perms = svc.sheet_permissions(request.user, sheet, owner, superior=ctx["superior"])
    if not perms["can_view"]:
        messages.error(request, _("You cannot open this KPI."))
        return redirect("performance:my_kpi")
    if request.method == "POST":
        return _sheet_action(request, sheet, perms, ctx["back_url"])

    items = svc.sheet_items(sheet)
    summary = svc.summarize(sheet, items)
    value_items = [it for it in items if it.item_type == KpiItem.ItemType.VALUE]
    edit_plan = perms["can_edit_plan"]
    ctx.update({
        "can": perms,
        "items": items,
        "summary": summary,
        "edit_plan": edit_plan,
        "score_mode": perms["can_score"],
        "sections": _edit_sections(items) if edit_plan else _kpi_sections(items),
        "value_items": value_items,
        "value_score_sum": summary["subtotal_value"],
        "plan_errors": svc.plan_errors(sheet, items) if edit_plan else [],
        "scores": SCORES,
        "disciplinary_choices": DISCIPLINARY_CHOICES,
        "steps": _steps(sheet),
        "approvers": svc.superiors_of(sheet.employee),
        "cascade_team": svc.direct_reports(sheet.employee) if perms["can_cascade"] else [],
        "kpi_items": [it for it in items if it.item_type == KpiItem.ItemType.KPI],
        "header": {**ctx["header"], **{k: v for k, v in (sheet.header or {}).items() if v}},
    })
    return render(request, "performance/sheet.html", ctx)


def _steps(sheet):
    order = [Status.DRAFT, Status.WAITING, Status.ACTIVE, Status.SUBMITTED]
    labels = [_("Set targets"), _("Target approval"), _("Fill scores"), _("Submitted")]
    current = order.index(sheet.sheet_status)
    steps = list(enumerate(labels))
    if sheet.source == KpiSheet.Source.IMPORT and current >= 2:
        steps = [(1, _("Targets imported by HR"))] + steps[2:]
    done_all = current == len(order) - 1
    return [
        {"label": label, "done": i < current or done_all, "current": i == current and not done_all}
        for i, label in steps
    ]


def _sheet_action(request, sheet, perms, back):
    action = request.POST.get("action") or ""
    post = request.POST

    def deny():
        plan_actions = ("save_plan", "submit_plan", "cascade")
        if action in plan_actions and not (perms["hr"] or perms["plan_open"]):
            messages.error(request, _("Target setting for %(year)s is closed. Contact HR.") % {"year": sheet.year})
        elif action in ("save_scores", "submit_scores") and not (perms["hr"] or perms["score_open"]):
            messages.error(request, _("Score filling for %(year)s is closed. Contact HR.") % {"year": sheet.year})
        else:
            messages.error(request, _("This action is not allowed for the current status."))
        return redirect(back)

    if action == "cascade":
        if not perms["can_cascade"]:
            return deny()
        team = {str(e.pk): e for e in svc.direct_reports(sheet.employee)}
        targets = [team[k] for k in post.getlist("cascade_to") if k in team]
        wanted = set(post.getlist("cascade_item"))
        items = [it for it in svc.sheet_items(sheet) if it.item_type == KpiItem.ItemType.KPI and str(it.pk) in wanted]
        if not targets or not items:
            messages.error(request, _("Choose at least one KPI and one team member."))
            return redirect(back)
        result = svc.cascade_items(items, targets, sheet.year)
        messages.success(
            request,
            _("%(added)s KPI row(s) cascaded to %(sheets)s team member(s). They set the weight and submit.")
            % {"added": result["added"], "sheets": result["sheets"]},
        )
        if result["skipped"]:
            messages.warning(
                request,
                _("Skipped (targets already submitted or approved): %(names)s") % {"names": ", ".join(result["skipped"])},
            )
        return redirect(back)

    if action == "save_template":
        if not perms["can_save_template"]:
            return deny()
        template = svc.template_from_sheet(sheet)
        messages.success(request, _("Template created. Check its name and positions, then save."))
        return redirect("performance:template_edit", pk=template.pk)

    if action in ("save_plan", "submit_plan", "approve"):
        if action == "approve" and not perms["can_approve"]:
            return deny()
        if action == "submit_plan" and not perms["can_submit_plan"]:
            return deny()
        from_editor = post.get("plan_editor") == "1"
        if perms["can_edit_plan"] and from_editor:
            svc.save_plan(sheet, post, hr=perms["hr"])
        elif action == "save_plan":
            return deny()
        if action == "save_plan":
            messages.success(request, _("Targets saved."))
            return redirect(back)
        errors = svc.plan_errors(sheet, svc.sheet_items(sheet))
        if errors:
            messages.error(request, _("Targets saved, but not complete yet:"))
            for err in errors[:10]:
                messages.warning(request, err)
            return redirect(back)
        if action == "submit_plan":
            svc.change_status(sheet, Status.WAITING, note="")
            approvers = ", ".join(e.name for e in svc.superiors_of(sheet.employee))
            if approvers:
                messages.success(request, _("Targets submitted to %(names)s for approval.") % {"names": approvers})
            else:
                messages.success(request, _("Targets submitted. HR will review them."))
        else:
            svc.change_status(sheet, Status.ACTIVE, note="")
            messages.success(request, _("Targets approved. The employee can now fill the scores."))
        return redirect(back)

    if action == "return":
        if not perms["can_return"]:
            return deny()
        svc.change_status(sheet, Status.DRAFT, note=post.get("note") or "")
        messages.success(request, _("Targets returned to the employee for revision."))
        return redirect(back)

    if action in ("save_scores", "submit_scores"):
        if not perms["can_score"]:
            return deny()
        items = svc.sheet_items(sheet)
        svc.save_scores(sheet, post, items)
        if action == "save_scores":
            messages.success(request, _("Scores saved."))
            return redirect(back)
        summary = svc.summarize(sheet, items)
        if not summary["is_complete"]:
            messages.error(
                request,
                _("Fill every score before submitting (%(done)s of %(total)s filled).")
                % {"done": summary["filled_count"], "total": summary["scorable_count"]},
            )
            return redirect(back)
        svc.change_status(sheet, Status.SUBMITTED)
        messages.success(request, _("Performance appraisal submitted."))
        return redirect(back)

    if action == "reopen":
        if not perms["can_reopen"]:
            return deny()
        svc.change_status(sheet, Status.ACTIVE, note=post.get("note") or "")
        messages.success(request, _("Sheet reopened; the scores can be edited again."))
        return redirect(back)

    if action == "unlock_targets":
        if not perms["can_unlock_targets"]:
            return deny()
        svc.change_status(sheet, Status.DRAFT, note=post.get("note") or "")
        messages.success(request, _("Targets unlocked for editing. Approve them again when done."))
        return redirect(back)

    if action == "set_disciplinary":
        if not perms["can_set_disciplinary"]:
            return deny()
        if svc.set_disciplinary(sheet, post.get("disciplinary_score")):
            messages.success(request, _("Disciplinary penalty saved."))
        return redirect(back)

    if action == "delete":
        if not perms["can_delete"]:
            return deny()
        sheet.delete()
        messages.success(request, _("KPI %(year)s of %(name)s deleted.") % {"year": sheet.year, "name": sheet.employee.name})
        return redirect(f"{reverse('performance:team')}?year={sheet.year}")

    return deny()


# ── HR: all employees ────────────────────────────────────────────────────────

@login_required
def team(request):
    """HR home: every employee's KPI for a year, progress and the import / copy tools."""
    if not svc.is_hr(request.user):
        return redirect("performance:my_kpi")

    years = _year_choices()
    year = _int(request.GET.get("year"), date.today().year)
    status = request.GET.get("status") or ""
    q = (request.GET.get("q") or "").strip()

    sheets_qs = KpiSheet.objects.filter(deleted=False, year=year)
    counts = dict(sheets_qs.order_by().values_list("sheet_status").annotate(n=Count("id")))
    employees_qs = Employee.objects.filter(deleted=False, status=1)
    without_sheet = employees_qs.exclude(
        pk__in=sheets_qs.values_list("employee_id", flat=True)
    )

    overdue_q = svc.overdue_filter(year)
    rows, missing = [], []
    if status == "none":
        missing = without_sheet.select_related("employee_level").order_by("name")
        if q:
            missing = missing.filter(Q(name__icontains=q) | Q(code__icontains=q))
        missing = list(missing[:500])
    else:
        rows = (
            sheets_qs.select_related("employee", "employee__employee_level")
            .annotate(
                item_total=Count("items", filter=Q(items__deleted=False)),
                item_filled=Count("items", filter=Q(items__deleted=False, items__score__isnull=False)),
            )
            .order_by("employee__name")
        )
        if status == "overdue":
            rows = rows.filter(overdue_q) if overdue_q is not None else rows.none()
        elif status:
            rows = rows.filter(sheet_status=status)
        if q:
            rows = rows.filter(Q(employee__name__icontains=q) | Q(employee__code__icontains=q))
        rows = list(rows)
        for row in rows:
            row.rating_css = RATING_CSS.get(row.rating, "")
            if row.sheet_status == Status.WAITING:
                row.approvers = svc.superiors_of(row.employee)

    submitted = sheets_qs.filter(sheet_status=Status.SUBMITTED)
    rating_counts = dict(submitted.order_by().values_list("rating").annotate(n=Count("id")))
    ratings = [
        {"label": label, "css": css, "count": rating_counts.get(label, 0)}
        for _b, label, css in RATINGS
    ] + [{"label": RATING_BELOW[0], "css": RATING_BELOW[1], "count": rating_counts.get(RATING_BELOW[0], 0)}]

    stats = [
        {"key": "", "label": _("All sheets"), "count": sum(counts.values()), "icon": "fa-users"},
        {"key": Status.DRAFT, "label": _("Setting targets"), "count": counts.get(Status.DRAFT, 0), "icon": "fa-pen"},
        {"key": Status.WAITING, "label": _("Waiting approval"), "count": counts.get(Status.WAITING, 0), "icon": "fa-hourglass-half"},
        {"key": Status.ACTIVE, "label": _("Filling scores"), "count": counts.get(Status.ACTIVE, 0), "icon": "fa-tasks"},
        {"key": Status.SUBMITTED, "label": _("Submitted"), "count": counts.get(Status.SUBMITTED, 0), "icon": "fa-lock"},
        {"key": "none", "label": _("No KPI yet"), "count": without_sheet.count(), "icon": "fa-user-slash"},
    ]
    if overdue_q is not None:
        stats.append({
            "key": "overdue", "label": _("Overdue"), "count": sheets_qs.filter(overdue_q).count(),
            "icon": "fa-exclamation-triangle",
        })
    overdue_ids = set(sheets_qs.filter(overdue_q).values_list("pk", flat=True)) if overdue_q is not None else set()
    for row in rows:
        row.is_overdue = row.pk in overdue_ids

    return render(request, "performance/team.html", {
        "year": year,
        "years": years,
        "status": status,
        "q": q,
        "rows": rows,
        "missing": missing,
        "stats": stats,
        "ratings": ratings,
        "avg_final": submitted.aggregate(avg=Avg("final_score"))["avg"],
        "prev_year_count": KpiSheet.objects.filter(deleted=False, year=year - 1).count(),
        "period": svc.period_for(year),
        "statuses": Status,
    })


# Alias for backwards compatibility
kpi_dashboard = team


@login_required
def import_excel(request):
    if (denied := _hr_required(request)) is not None:
        return denied

    if request.method != "POST":
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="HumanCapital",
            feature="KPI Import",
            description="User accessed KPI import page.",
            status="SUCCESS",
            log_type="SYSTEM",
        )
        return render(
            request,
            "performance/import_kpi.html",
            {
                "year": date.today().year,
                "employees": Employee.objects.filter(deleted=False, status=1).order_by("name"),
            },
        )

    year = _int(request.POST.get("year"), date.today().year)
    back = f"{reverse('performance:team')}?year={year}"
    uploaded = request.FILES.get("file")
    if not uploaded or not uploaded.name.lower().endswith((".xlsx", ".xlsm")):
        messages.error(request, _("Choose an Excel file (.xlsx)."))
        return redirect(back)

    employee = None
    if _int(request.POST.get("employee")):
        employee = Employee.objects.filter(pk=request.POST["employee"], deleted=False).first()
    result = import_workbook(uploaded, overwrite=request.POST.get("overwrite") == "on", employee=employee)
    for msg in result.messages[:30]:
        messages.info(request, msg)
    for err in result.errors[:30]:
        messages.error(request, err)
    if result.sheet_ids:
        messages.success(
            request,
            _("%(count)s KPI sheet(s) imported. Employees can now fill their scores.")
            % {"count": len(result.sheet_ids)},
        )
    if len(result.sheet_ids) == 1:
        sheet = KpiSheet.objects.get(pk=result.sheet_ids[0])
        return redirect(_sheet_url(sheet.year, sheet.employee))
    return redirect(back)


@login_required
def period_list(request):
    """Catalog of employee KPI periods and line counts."""
    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="HumanCapital",
        feature="KPI Periods",
        description="User accessed KPI periods catalog.",
        status="SUCCESS",
        log_type="SYSTEM",
    )
    can_manual = (
        request.user.is_superuser
        or svc.is_hr(request.user)
        or request.user.has_perm("humancapital.change_employeekpiperiod")
    )
    periods = (
        EmployeeKPIPeriod.objects.filter(deleted=False)
        .select_related("employee", "employee__person")
        .prefetch_related("lines")
        .order_by("-year", "employee__name")
    )
    return render(
        request,
        "performance/period_list.html",
        {
            "periods": periods,
            "can_manual": can_manual,
        },
    )


@login_required
def period_manual_create(request):
    """Manually create an EmployeeKPIPeriod with lines."""
    can_manual = (
        request.user.is_superuser
        or svc.is_hr(request.user)
        or request.user.has_perm("humancapital.add_employeekpiperiod")
    )
    if not can_manual:
        messages.error(request, _("You do not have permission to add KPI periods."))
        return redirect("performance:period_list")

    KpiLineFormSet = get_kpi_line_formset(extra=3)

    if request.method == "POST":
        period_form = EmployeeKPIPeriodManualForm(request.POST)
        formset = KpiLineFormSet(request.POST)
        if period_form.is_valid() and formset.is_valid():
            period = period_form.save(commit=False)
            period.save()
            formset.instance = period
            formset.save()
            SystemLogService.log(
                request=request,
                action=LogAction.CREATE,
                module="HumanCapital",
                feature="KPI Period Manual",
                description=f"Created KPI period for {period.employee.name} ({period.year}).",
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                request,
                _("KPI Period for %(employee)s (%(year)s) saved successfully.")
                % {"employee": period.employee.name, "year": period.year},
            )
            return redirect("performance:period_list")
        else:
            messages.error(request, _("Please correct the errors below."))
    else:
        initial = {}
        if _int(request.GET.get("employee")):
            initial["employee"] = _int(request.GET.get("employee"))
        if _int(request.GET.get("year")):
            initial["year"] = _int(request.GET.get("year"))
        else:
            initial["year"] = date.today().year

        period_form = EmployeeKPIPeriodManualForm(initial=initial)
        formset = KpiLineFormSet()

    return render(
        request,
        "performance/manual_period_form.html",
        {
            "is_create": True,
            "period_form": period_form,
            "formset": formset,
        },
    )


@login_required
def period_manual_edit(request, pk):
    """Manually edit an existing EmployeeKPIPeriod and its lines."""
    can_manual = (
        request.user.is_superuser
        or svc.is_hr(request.user)
        or request.user.has_perm("humancapital.change_employeekpiperiod")
    )
    if not can_manual:
        messages.error(request, _("You do not have permission to edit KPI periods."))
        return redirect("performance:period_list")

    period = get_object_or_404(
        EmployeeKPIPeriod.objects.filter(deleted=False).select_related("employee"), pk=pk
    )
    KpiLineFormSet = get_kpi_line_formset(extra=1)

    if request.method == "POST":
        period_form = EmployeeKPIPeriodManualForm(request.POST, instance=period)
        formset = KpiLineFormSet(request.POST, instance=period)
        if period_form.is_valid() and formset.is_valid():
            period = period_form.save()
            formset.save()
            SystemLogService.log(
                request=request,
                action=LogAction.UPDATE,
                module="HumanCapital",
                feature="KPI Period Manual",
                description=f"Updated KPI period for {period.employee.name} ({period.year}).",
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                request,
                _("KPI Period for %(employee)s (%(year)s) updated successfully.")
                % {"employee": period.employee.name, "year": period.year},
            )
            return redirect("performance:period_list")
        else:
            messages.error(request, _("Please correct the errors below."))
    else:
        period_form = EmployeeKPIPeriodManualForm(instance=period)
        formset = KpiLineFormSet(instance=period)

    return render(
        request,
        "performance/manual_period_form.html",
        {
            "is_create": False,
            "period": period,
            "period_form": period_form,
            "formset": formset,
        },
    )


@login_required
def individual_view(request):
    """Individual KPI Review page displaying employee scorecard."""
    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="HumanCapital",
        feature="Individual KPI Review",
        description="User accessed individual KPI scorecard review.",
        status="SUCCESS",
        log_type="SYSTEM",
    )
    can_manual = (
        request.user.is_superuser
        or svc.is_hr(request.user)
        or request.user.has_perm("humancapital.change_employeekpiperiod")
    )
    owner = resolve_owner_employee(request.user)
    year = _int(request.GET.get("year"), date.today().year)
    selected_emp_id = _int(request.GET.get("employee"))

    if not selected_emp_id and owner:
        selected_emp_id = owner.pk

    employees = Employee.objects.filter(deleted=False, status=1).select_related("person").order_by("name")

    header = None
    lines = []
    period_pk = None
    company_name = ""

    if selected_emp_id:
        emp = Employee.objects.filter(pk=selected_emp_id, deleted=False).select_related(
            "employee_level", "person", "organization", "position"
        ).first()
        if emp:
            period = EmployeeKPIPeriod.objects.filter(
                employee=emp, year=year, deleted=False
            ).prefetch_related("lines").first()
            if period:
                period_pk = period.pk
                company_name = period.company_name or ""
                lines = list(period.lines.filter(deleted=False).order_by("line_no"))
            header = {
                "employee_name": emp.name,
                "position_name": emp.position.name if hasattr(emp, "position") and emp.position else "—",
                "organization_name": emp.organization.name if hasattr(emp, "organization") and emp.organization else "—",
                "level_name": emp.employee_level.name if emp.employee_level else "—",
                "site_label": getattr(emp, "work_location", "—"),
            }

    return render(
        request,
        "performance/individual_view.html",
        {
            "employees": employees,
            "selected_employee_id": selected_emp_id,
            "year": year,
            "default_year": date.today().year,
            "header": header,
            "lines": lines,
            "period_pk": period_pk,
            "company_name": company_name,
            "can_manual": can_manual,
        },
    )


@login_required
@require_POST
def copy_all(request):
    if (denied := _hr_required(request)) is not None:
        return denied
    year = _int(request.POST.get("year"), date.today().year)
    created, skipped = svc.copy_all_from_previous_year(year)
    messages.success(
        request,
        _("%(created)s KPI sheet(s) for %(year)s created from %(prev)s (%(skipped)s already existed). "
          "Employees can now review and submit their targets.")
        % {"created": created, "year": year, "prev": year - 1, "skipped": skipped},
    )
    return redirect(f"{reverse('performance:team')}?year={year}")


def _sheet_for_download(request, pk):
    sheet = get_object_or_404(
        KpiSheet.objects.filter(deleted=False).select_related("employee"), pk=pk
    )
    owner = resolve_owner_employee(request.user)
    if not svc.sheet_permissions(request.user, sheet, owner)["can_view"]:
        return None
    return sheet


@login_required
def export_sheet(request, pk):
    sheet = _sheet_for_download(request, pk)
    if sheet is None:
        messages.error(request, _("You cannot download this KPI."))
        return redirect("performance:my_kpi")

    response = HttpResponse(
        build_workbook(sheet),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    filename = f"{sheet.year}_KPI_{sheet.employee.name}.xlsx".replace(" ", "_")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@login_required
def source_file(request, pk):
    sheet = _sheet_for_download(request, pk)
    if sheet is None or not sheet.source_file:
        messages.error(request, _("No imported Excel for this KPI."))
        return redirect("performance:my_kpi")
    return FileResponse(
        sheet.source_file.open("rb"),
        as_attachment=True,
        filename=sheet.source_file.name.rsplit("/", 1)[-1],
    )


# ── Settings ─────────────────────────────────────────────────────────────────

@login_required
def kpi_settings(request):
    """Perspectives and the KPI / core value weight per employee level."""
    if (denied := _hr_required(request)) is not None:
        return denied
    levels = list(EmployeeLevel.objects.filter(deleted=False).order_by("sort_rank", "name"))

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "save_perspectives":
            _save_perspectives(request)
        elif action == "save_periods":
            _save_periods(request)
        elif action == "save_weights":
            _save_weights(request, levels)
        return redirect("performance:settings")

    weights = {w.employee_level_id: w for w in LevelWeight.objects.filter(deleted=False)}
    level_rows = []
    for level in levels:
        w = weights.get(level.pk)
        level_rows.append({
            "level": level,
            "kpi_pct": w.kpi_pct if w else Decimal("80"),
            "value_pct": w.value_pct if w else Decimal("20"),
            "is_default": w is None,
        })
    perspectives = KpiPerspective.objects.filter(deleted=False).annotate(
        used=Count("items", filter=Q(items__deleted=False))
    ).order_by("sort_order", "code")
    return render(request, "performance/settings.html", {
        "perspectives": perspectives,
        "level_rows": level_rows,
        "periods": KpiPeriod.objects.filter(deleted=False),
        "next_year": max(
            [date.today().year + 1]
            + [y + 1 for y in KpiPeriod.objects.filter(deleted=False).values_list("year", flat=True)]
        ),
    })


def _parse_date(raw):
    try:
        return date.fromisoformat(str(raw or "").strip()) if raw else None
    except ValueError:
        return None


def _save_periods(request):
    post = request.POST
    saved = 0
    for key in post.getlist("row"):
        obj = KpiPeriod.objects.filter(pk=int(key), deleted=False).first() if key.isdigit() else None
        year = _int(post.get(f"{key}-year"))
        if obj is not None and post.get(f"{key}-remove") == "on":
            KpiPeriod.objects.filter(pk=obj.pk).delete()
            continue
        if year is None:
            continue
        if KpiPeriod.objects.filter(year=year, deleted=False).exclude(pk=getattr(obj, "pk", None)).exists():
            messages.error(request, _("Year %(year)s already has a period.") % {"year": year})
            continue
        obj = obj or KpiPeriod()
        obj.year = year
        obj.name = str(year)
        for field in ("plan_start", "plan_end", "score_start", "score_end"):
            setattr(obj, field, _parse_date(post.get(f"{key}-{field}")))
        if (obj.plan_start and obj.plan_end and obj.plan_start > obj.plan_end) or (
            obj.score_start and obj.score_end and obj.score_start > obj.score_end
        ):
            messages.error(request, _("%(year)s: a start date is after its end date.") % {"year": year})
            continue
        obj.status = 1
        obj.save()
        saved += 1
    messages.success(request, _("%(count)s period(s) saved.") % {"count": saved})


def _remove_coded(obj):
    """Soft delete and free the unique code so it can be used again."""
    obj.code = f"~{obj.pk}"[:10]
    obj.delete()


def _save_perspectives(request):
    post = request.POST
    saved = 0
    for key in post.getlist("row"):
        code = (post.get(f"{key}-code") or "").strip().upper()[:10]
        name = (post.get(f"{key}-name") or "").strip()[:100]
        obj = None
        if key.isdigit():
            obj = KpiPerspective.objects.filter(pk=int(key), deleted=False).first()
        if obj is None and not (code and name):
            continue
        if obj is None:
            obj = KpiPerspective()
        if post.get(f"{key}-remove") == "on" and obj.pk:
            if obj.items.filter(deleted=False).exists():
                obj.status = 0
                obj.save()
                messages.warning(
                    request,
                    _("'%(name)s' is used by KPI sheets, so it was deactivated instead of removed.")
                    % {"name": obj.name},
                )
            else:
                _remove_coded(obj)
            continue
        if not (code and name):
            messages.error(request, _("Perspective code and name are required."))
            continue
        if KpiPerspective.objects.filter(code=code).exclude(pk=obj.pk).exists():
            messages.error(request, _("Code %(code)s is already used.") % {"code": code})
            continue
        obj.code = code
        obj.name = name
        obj.kpi_prefix = (post.get(f"{key}-kpi_prefix") or "").strip().upper()[:10]
        obj.sort_order = _int(post.get(f"{key}-sort_order"), 0)
        obj.status = 1 if post.get(f"{key}-active") == "on" else 0
        obj.save()
        saved += 1
    messages.success(request, _("%(count)s perspective(s) saved.") % {"count": saved})


def _save_weights(request, levels):
    post = request.POST
    errors = []
    for level in levels:
        kpi = svc.parse_decimal(post.get(f"kpi_{level.pk}"))
        value = svc.parse_decimal(post.get(f"value_{level.pk}"))
        if kpi is None or value is None:
            continue
        if kpi + value != 100:
            errors.append(level.name)
            continue
        LevelWeight.objects.update_or_create(
            employee_level=level,
            defaults={"kpi_pct": kpi, "value_pct": value, "deleted": False, "status": 1},
        )
    if errors:
        messages.error(
            request,
            _("KPI + core value must be 100%% for: %(levels)s") % {"levels": ", ".join(errors)},
        )
    else:
        messages.success(request, _("Weights saved. New KPI sheets use them; existing sheets keep their weights."))


@login_required
def core_values(request):
    """SPICA core values and their behavior statement per employee level."""
    if (denied := _hr_required(request)) is not None:
        return denied
    levels = list(EmployeeLevel.objects.filter(deleted=False).order_by("sort_rank", "name"))
    values = list(CoreValue.objects.filter(deleted=False, status=1))
    level = next((lv for lv in levels if lv.pk == _int(request.GET.get("level") or request.POST.get("level"))), None)
    level = level or (levels[0] if levels else None)

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "save_values":
            _save_core_values(request)
        elif action == "save_behaviors" and level is not None:
            for value in values:
                text = (request.POST.get(f"behavior_{value.pk}") or "").strip()
                CoreValueBehavior.objects.update_or_create(
                    core_value=value,
                    employee_level=level,
                    defaults={"behavior": text, "deleted": False, "status": 1},
                )
            messages.success(request, _("Behaviors for %(level)s saved.") % {"level": level.name})
        return redirect(f"{reverse('performance:core_values')}?level={level.pk if level else ''}")

    filled = {}
    for row in CoreValueBehavior.objects.filter(deleted=False, core_value__in=values).exclude(behavior=""):
        filled[row.employee_level_id] = filled.get(row.employee_level_id, 0) + 1
    copy_from = _int(request.GET.get("copy_from"))
    source_level = copy_from or (level.pk if level else None)
    behaviors = dict(
        CoreValueBehavior.objects.filter(employee_level_id=source_level, deleted=False).values_list(
            "core_value_id", "behavior"
        )
    )
    return render(request, "performance/core_values.html", {
        "levels": [{"level": lv, "count": filled.get(lv.pk, 0), "active": level and lv.pk == level.pk} for lv in levels],
        "level": level,
        "all_values": CoreValue.objects.filter(deleted=False).annotate(
            used=Count("items", filter=Q(items__deleted=False))
        ).order_by("sort_order", "code"),
        "rows": [{"value": v, "behavior": behaviors.get(v.pk, "")} for v in values],
        "value_total": len(values),
        "copied_from": next((lv for lv in levels if lv.pk == copy_from), None) if copy_from else None,
        "bands": [PROFICIENCY_BANDS[n] for n in SCORES],
    })


def _save_core_values(request):
    post = request.POST
    for key in post.getlist("row"):
        code = (post.get(f"{key}-code") or "").strip().upper()[:10]
        name = (post.get(f"{key}-name") or "").strip()[:100]
        obj = CoreValue.objects.filter(pk=int(key), deleted=False).first() if key.isdigit() else None
        if obj is None and not (code and name):
            continue
        obj = obj or CoreValue()
        if post.get(f"{key}-remove") == "on" and obj.pk:
            if obj.items.filter(deleted=False).exists():
                obj.status = 0
                obj.save()
            else:
                _remove_coded(obj)
            continue
        if not (code and name):
            continue
        if CoreValue.objects.filter(code=code).exclude(pk=obj.pk).exists():
            messages.error(request, _("Code %(code)s is already used.") % {"code": code})
            continue
        obj.code, obj.name = code, name
        obj.sort_order = _int(post.get(f"{key}-sort_order"), 0)
        obj.status = 1 if post.get(f"{key}-active") == "on" else 0
        obj.save()
    messages.success(request, _("Core values saved."))


# ── KPI templates (HR) ───────────────────────────────────────────────────────

@login_required
def template_list(request):
    if (denied := _hr_required(request)) is not None:
        return denied
    templates = (
        KpiTemplate.objects.filter(deleted=False)
        .prefetch_related("positions", "employee_levels")
        .annotate(kpi_count=Count("items", filter=Q(items__deleted=False)))
        .order_by("name")
    )
    return render(request, "performance/template_list.html", {"templates": templates})


@login_required
def template_edit(request, pk=None):
    if (denied := _hr_required(request)) is not None:
        return denied
    template = get_object_or_404(KpiTemplate.objects.filter(deleted=False), pk=pk) if pk else KpiTemplate(status=1)

    if request.method == "POST":
        if request.POST.get("action") == "delete" and template.pk:
            template.delete()
            messages.success(request, _("Template deleted."))
            return redirect("performance:template_list")
        svc.save_template(template, request.POST)
        messages.success(request, _("Template saved."))
        return redirect("performance:template_edit", pk=template.pk)

    items = []
    if template.pk:
        items = list(
            template.items.filter(deleted=False)
            .select_related("perspective")
            .order_by("perspective__sort_order", "perspective_id", "sort_order", "pk")
        )
    return render(request, "performance/template_edit.html", {
        "template": template,
        "sections": _edit_sections(items),
        "perspectives": svc.active_perspectives(),
        "positions": Position.objects.filter(deleted=False).order_by("name"),
        "employee_levels": EmployeeLevel.objects.filter(deleted=False).order_by("sort_rank", "name"),
        "selected_position_ids": set(template.positions.values_list("pk", flat=True)) if template.pk else set(),
        "selected_level_ids": set(template.employee_levels.values_list("pk", flat=True)) if template.pk else set(),
        "scores": SCORES,
    })
