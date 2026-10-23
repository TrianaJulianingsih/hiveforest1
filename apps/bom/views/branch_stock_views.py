# ╔════════════════════════════════════════════════════════════╗
# ║  Name: BranchStock Views & Datatable                       ║
# ║  Type: View & Controller                                   ║
# ║  Purpose: Management & AJAX Datatable for Branch Stock     ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/bom/views/branch_stock_views.py                ║
# ║  Created: Oct/15-2026 by Antigravity                       ║
# ║  Updates: Oct/15-2026 - Initial creation                   ║
# ╚════════════════════════════════════════════════════════════╝

import datetime
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.base.datatable.views_datatable import AjaxDatatable
from apps.base.models.system_log_models import LogAction
from apps.base.services.system_log_service import SystemLogService
from apps.bom.forms.branch_stock_forms import BranchStockForm
from apps.supplychain.models.distributions_models import BranchStock, Branch

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side


def check_branch_stock_permission(user, perm_name):
    """
    Superadmin universal bypass:
    Users with is_superuser=True automatically bypass all permission checks.
    """
    if getattr(user, "is_superuser", False):
        return True
    return user.has_perm(perm_name)


# ── AJAX Datatable View ─────────────────────────────────────────────
class BranchStockAjaxDatatable(LoginRequiredMixin, AjaxDatatable):
    """
    Fast Server-Side AjaxDatatable for Branch Stock with lazy loading,
    optimized foreign key preloading (Zero N+1), and database-level search/sorting.
    """
    model = BranchStock
    select = ["branch", "product", "team", "group"]
    default_order_column = 2  # trx_date
    columns = [
        {"field": "branch__code"},
        {"field": "branch__name"},
        {"field": "trx_date"},
        {"field": "product_name"},
        {"field": "team__name"},
        {"field": "group__name"},
        {"field": "total_reg"},
        {"field": "status"},
    ]

    def dispatch(self, request, *args, **kwargs):
        if not check_branch_stock_permission(request.user, "supplychain.view_branchstock"):
            return JsonResponse({"error": "Permission denied"}, status=403)
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        qs = super().get_queryset()

        # Custom Segmented Status Toggle (All / Active / Inactive)
        status_val = self.request.GET.get("custom_status", "").strip()
        if status_val == "Active":
            qs = qs.filter(status=1)
        elif status_val == "Inactive":
            qs = qs.filter(status=0)

        # Branch Filter Chip / Dropdown
        branch_id = self.request.GET.get("branch_id", "").strip()
        if branch_id and branch_id.isdigit():
            qs = qs.filter(branch_id=int(branch_id))

        # Date Range Filter
        date_from = self.request.GET.get("date_from", "").strip()
        if date_from:
            qs = qs.filter(trx_date__gte=date_from)
        date_to = self.request.GET.get("date_to", "").strip()
        if date_to:
            qs = qs.filter(trx_date__lte=date_to)

        return qs

    def get_search_filter(self, search_value):
        search_q = Q()
        search_q |= Q(branch__code__icontains=search_value)
        search_q |= Q(branch__name__icontains=search_value)
        search_q |= Q(product__code__icontains=search_value)
        search_q |= Q(product_name__icontains=search_value)
        search_q |= Q(team__name__icontains=search_value)
        search_q |= Q(group__name__icontains=search_value)
        return search_q

    def format_row(self, obj):
        # Branch
        if obj.branch:
            branch_display = f'<span class="font-semibold text-slate-800">{obj.branch.code}</span><br><small class="text-slate-500">{obj.branch.name}</small>'
        else:
            branch_display = '<span class="text-slate-400">-</span>'

        # Transaction Date
        date_display = obj.trx_date.strftime("%Y-%m-%d") if obj.trx_date else "-"

        # Product
        p_code = obj.product.code if obj.product else ""
        if p_code:
            product_display = f'<span class="font-semibold text-slate-800">{p_code}</span><br><small class="text-slate-600">{obj.product_name}</small>'
        else:
            product_display = f'<span class="font-medium text-slate-700">{obj.product_name}</span>'

        # Team & Group
        team_display = obj.team.name if obj.team else '<span class="text-slate-400">-</span>'
        group_display = obj.group.name if obj.group else '<span class="text-slate-400">-</span>'

        # Total Reg
        total_reg_val = f"{obj.total_reg:,}" if obj.total_reg is not None else "0"
        total_reg_display = f'<span class="font-mono font-bold text-blue-700 bg-blue-50/80 px-2.5 py-0.5 rounded border border-blue-100">{total_reg_val}</span>'

        # Status Pill with i18n
        if obj.status == 1:
            active_label = _("Active")
            status_html = f'<span class="status-pill active"><span class="status-dot active"></span> {active_label}</span>'
        else:
            inactive_label = _("Inactive")
            status_html = f'<span class="status-pill inactive"><span class="status-dot inactive"></span> {inactive_label}</span>'

        # Action Buttons
        detail_url = reverse("bom:branch_stock:branch_stock_detail", args=[obj.pk])
        edit_url = reverse("bom:branch_stock:branch_stock_edit", args=[obj.pk])
        delete_url = reverse("bom:branch_stock:branch_stock_delete", args=[obj.pk])

        actions_html = f"""
        <div class="hf-action-group" style="display:inline-flex; gap:6px;">
            <a href="{detail_url}" class="hf-action-btn view" title="{_('Detail')}">
                <i class="fas fa-eye"></i>
            </a>
            <a href="{edit_url}" class="hf-action-btn edit" title="{_('Edit')}">
                <i class="fas fa-edit"></i>
            </a>
            <button type="button" class="hf-action-btn delete btn-delete-stock" 
                data-url="{delete_url}" 
                data-name="{obj.branch.code if obj.branch else ''} - {obj.product_name}" 
                title="{_('Delete')}">
                <i class="fas fa-trash-alt"></i>
            </button>
        </div>
        """

        return {
            "branch": branch_display,
            "trx_date": date_display,
            "product": product_display,
            "team": team_display,
            "group": group_display,
            "total_reg": total_reg_display,
            "status": status_html,
            "actions": actions_html,
        }


# ── List View ───────────────────────────────────────────────────────
@login_required
def branch_stock_list(request):
    if not check_branch_stock_permission(request.user, "supplychain.view_branchstock"):
        raise PermissionDenied(_("You do not have permission to view Branch Stock."))

    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="BOM",
        feature="Branch Stock",
        description="User accessed the Branch Stock list view.",
        status="SUCCESS",
        log_type="SYSTEM",
    )

    branches = Branch.objects.filter(deleted=False).order_by("code")

    context = {
        "page_title": _("Branch Stock Directory"),
        "branches": branches,
    }
    return render(request, "bom/branch_stock/list.html", context)


# ── Create View ─────────────────────────────────────────────────────
@login_required
def branch_stock_create(request):
    if not check_branch_stock_permission(request.user, "supplychain.add_branchstock"):
        raise PermissionDenied(_("You do not have permission to add Branch Stock."))

    if request.method == "POST":
        form = BranchStockForm(request.POST)
        if form.is_valid():
            stock = form.save(commit=False)
            stock.save()

            SystemLogService.log(
                request=request,
                action=LogAction.CREATE,
                module="BOM",
                feature="Branch Stock",
                obj=stock,
                description=f"Created Branch Stock: {stock}",
                status="SUCCESS",
                log_type="SYSTEM",
            )

            messages.success(request, _("Branch Stock successfully created."))
            return redirect("bom:branch_stock:branch_stock_list")
        else:
            messages.error(request, _("Please correct the errors in the form."))
    else:
        form = BranchStockForm()

    context = {
        "form": form,
        "page_title": _("Add Branch Stock"),
        "is_create": True,
    }
    return render(request, "bom/branch_stock/form.html", context)


# ── Update View ─────────────────────────────────────────────────────
@login_required
def branch_stock_update(request, pk):
    if not check_branch_stock_permission(request.user, "supplychain.change_branchstock"):
        raise PermissionDenied(_("You do not have permission to edit Branch Stock."))

    stock = get_object_or_404(BranchStock, pk=pk, deleted=False)

    if request.method == "POST":
        form = BranchStockForm(request.POST, instance=stock)
        if form.is_valid():
            stock = form.save()

            SystemLogService.log(
                request=request,
                action=LogAction.UPDATE,
                module="BOM",
                feature="Branch Stock",
                obj=stock,
                description=f"Updated Branch Stock: {stock}",
                status="SUCCESS",
                log_type="SYSTEM",
            )

            messages.success(request, _("Branch Stock successfully updated."))
            return redirect("bom:branch_stock:branch_stock_list")
        else:
            messages.error(request, _("Please correct the errors in the form."))
    else:
        form = BranchStockForm(instance=stock)

    context = {
        "form": form,
        "stock": stock,
        "page_title": _("Edit Branch Stock"),
        "is_create": False,
    }
    return render(request, "bom/branch_stock/form.html", context)


# ── Detail View ─────────────────────────────────────────────────────
@login_required
def branch_stock_detail(request, pk):
    if not check_branch_stock_permission(request.user, "supplychain.view_branchstock"):
        raise PermissionDenied(_("You do not have permission to view Branch Stock."))

    stock = get_object_or_404(
        BranchStock.objects.select_related("branch", "product", "team", "group"),
        pk=pk,
        deleted=False,
    )

    SystemLogService.log(
        request=request,
        action=LogAction.READ,
        module="BOM",
        feature="Branch Stock",
        obj=stock,
        description=f"Viewed Branch Stock detail: {stock}",
        status="SUCCESS",
        log_type="SYSTEM",
    )

    context = {
        "stock": stock,
        "page_title": _("Branch Stock Detail"),
    }
    return render(request, "bom/branch_stock/detail.html", context)


# ── Soft Delete View ────────────────────────────────────────────────
@login_required
@require_POST
def branch_stock_delete(request, pk):
    if not check_branch_stock_permission(request.user, "supplychain.delete_branchstock"):
        return JsonResponse({"status": "error", "message": _("Permission denied.")}, status=403)

    stock = get_object_or_404(BranchStock, pk=pk, deleted=False)

    # Soft Delete only (data preservation via GenericAbstract)
    stock.delete()

    SystemLogService.log(
        request=request,
        action=LogAction.DELETE,
        module="BOM",
        feature="Branch Stock",
        obj=stock,
        description=f"Soft deleted Branch Stock: {stock}",
        status="SUCCESS",
        log_type="SYSTEM",
    )

    return JsonResponse({
        "status": "success",
        "message": _("Branch Stock successfully deleted."),
    })


# ── Export to Excel View ────────────────────────────────────────────
@login_required
def branch_stock_export(request):
    if not check_branch_stock_permission(request.user, "supplychain.view_branchstock"):
        raise PermissionDenied(_("You do not have permission to export Branch Stock."))

    qs = BranchStock.objects.filter(deleted=False).select_related(
        "branch", "product", "team", "group"
    )

    # Apply filters matching datatable
    status_val = request.GET.get("custom_status", "").strip()
    if status_val == "Active":
        qs = qs.filter(status=1)
    elif status_val == "Inactive":
        qs = qs.filter(status=0)

    branch_id = request.GET.get("branch_id", "").strip()
    if branch_id and branch_id.isdigit():
        qs = qs.filter(branch_id=int(branch_id))

    date_from = request.GET.get("date_from", "").strip()
    if date_from:
        qs = qs.filter(trx_date__gte=date_from)
    date_to = request.GET.get("date_to", "").strip()
    if date_to:
        qs = qs.filter(trx_date__lte=date_to)

    search_val = request.GET.get("search", "").strip()
    if search_val:
        qs = qs.filter(
            Q(branch__code__icontains=search_val)
            | Q(branch__name__icontains=search_val)
            | Q(product__code__icontains=search_val)
            | Q(product_name__icontains=search_val)
            | Q(team__name__icontains=search_val)
            | Q(group__name__icontains=search_val)
        )

    qs = qs.order_by("-trx_date", "branch__code")

    wb = Workbook()
    ws = wb.active
    ws.title = "Branch Stock"

    headers = [
        "No",
        "Branch Code",
        "Branch Name",
        "Trx Date",
        "Product Code",
        "Product Name",
        "Team",
        "Group",
        "Total Reg (Stock)",
        "Status",
    ]

    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="1B449C", end_color="1B449C", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin", color="D1D5DB"),
        right=Side(style="thin", color="D1D5DB"),
        top=Side(style="thin", color="D1D5DB"),
        bottom=Side(style="thin", color="D1D5DB"),
    )

    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for idx, item in enumerate(qs, start=1):
        ws.append([
            idx,
            item.branch.code if item.branch else "-",
            item.branch.name if item.branch else "-",
            item.trx_date.strftime("%Y-%m-%d") if item.trx_date else "-",
            item.product.code if item.product else "-",
            item.product_name or "-",
            item.team.name if item.team else "-",
            item.group.name if item.group else "-",
            item.total_reg or 0,
            "Active" if item.status == 1 else "Inactive",
        ])

    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=1, max_col=len(headers)):
        for cell in row:
            cell.border = thin_border

    # Adjust column widths
    for col in ws.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        col_letter = col[0].column_letter
        ws.column_dimensions[col_letter].width = max(max_len + 3, 12)

    SystemLogService.log(
        request=request,
        action=LogAction.EXPORT,
        module="BOM",
        feature="Branch Stock",
        description=f"Exported {qs.count()} Branch Stock records to Excel.",
        status="SUCCESS",
        log_type="SYSTEM",
    )

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    filename = f"branch_stock_{timezone.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    wb.save(response)
    return response
