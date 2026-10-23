# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Warehouse Palette Views & Datatable                 ║
# ║  Type: View & Controller                                   ║
# ║  Purpose: Management & AJAX Datatable for Warehouse Palette║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/bom/views/warehouse_palettes_views.py          ║
# ║  Created: Oct/15-2026 by Antigravity                       ║
# ║  Updates: Oct/15-2026 - Modernized to Console Table std    ║
# ╚════════════════════════════════════════════════════════════╝

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db.models import Q
from django.http import HttpResponseRedirect, JsonResponse
from django.urls import reverse, reverse_lazy
from django.utils.translation import gettext as _
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from apps.base.datatable.views_datatable import AjaxDatatable
from apps.base.models.system_log_models import LogAction
from apps.base.models.warehouse_models import WarehousePalette
from apps.base.services.system_log_service import SystemLogService
from apps.bom.forms.warehouse_palette_forms import WarehousePaletteForm
from apps.supplychain.models.distributions_models import Branch


def check_warehouse_palette_perm(user, perm_name):
    """Superadmin universal bypass."""
    if getattr(user, "is_superuser", False):
        return True
    return user.has_perm(perm_name)


# ── Server-Side AJAX Datatable ──────────────────────────────────────
class WarehousePaletteAjaxDatatable(LoginRequiredMixin, AjaxDatatable):
    """
    Fast Server-Side AjaxDatatable for Warehouse Palettes with lazy loading,
    optimized foreign key preloading (Zero N+1), and database-level search/sorting.
    """
    model = WarehousePalette
    select = ["company", "branch"]
    default_order_column = 0  # code
    columns = [
        {"field": "code"},
        {"field": "name"},
        {"field": "branch__name"},
        {"field": "company__name"},
        {"field": "ambient_capacity"},
        {"field": "ac_room_capacity"},
        {"field": "capacity"},
        {"field": "status"},
    ]

    def dispatch(self, request, *args, **kwargs):
        if not check_warehouse_palette_perm(request.user, "base.view_warehousepalette"):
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

        # Branch Filter
        branch_id = self.request.GET.get("branch_id", "").strip()
        if branch_id and branch_id.isdigit():
            qs = qs.filter(branch_id=int(branch_id))

        return qs

    def get_search_filter(self, search_value):
        search_q = Q()
        search_q |= Q(code__icontains=search_value)
        search_q |= Q(name__icontains=search_value)
        search_q |= Q(initial__icontains=search_value)
        search_q |= Q(shortname__icontains=search_value)
        search_q |= Q(branch__code__icontains=search_value)
        search_q |= Q(branch__name__icontains=search_value)
        search_q |= Q(company__name__icontains=search_value)
        return search_q

    def format_row(self, obj):
        # Code & Initial
        initial_sub = f'<br><small class="palette-initial text-slate-500 font-semibold">{obj.initial}</small>' if obj.initial else ""
        code_html = f'<span class="palette-code font-mono font-bold text-slate-900">{obj.code}</span>{initial_sub}'

        # Name & Shortname
        short_sub = f'<br><small class="text-slate-400 font-normal">{obj.shortname}</small>' if obj.shortname else ""
        name_html = f'<span class="font-semibold text-slate-800">{obj.name}</span>{short_sub}'

        # Branch & Company
        branch_html = f'<span class="font-medium text-slate-700">{obj.branch.name}</span>' if obj.branch else '<span class="text-slate-400">—</span>'
        company_html = f'<span class="text-slate-600">{obj.company.name}</span>' if obj.company else '<span class="text-slate-400">—</span>'

        # Capacities
        ambient_str = f"{obj.ambient_capacity:,}" if obj.ambient_capacity is not None else "0"
        ac_room_str = f"{obj.ac_room_capacity:,}" if obj.ac_room_capacity is not None else "0"
        capacity_str = f"{obj.capacity:,}" if obj.capacity is not None else "0"

        # Status Pill with i18n
        if obj.status == 1:
            active_label = _("Active")
            status_html = f'<span class="status-pill active"><span class="status-dot active"></span> {active_label}</span>'
        else:
            inactive_label = _("Inactive")
            status_html = f'<span class="status-pill inactive"><span class="status-dot inactive"></span> {inactive_label}</span>'

        # Action Buttons with tooltips
        edit_url = reverse("bom:warehouse_palettes:warehouse_palette_edit", args=[obj.pk])
        delete_url = reverse("bom:warehouse_palettes:warehouse_palette_delete", args=[obj.pk])
        edit_title = _("Edit")
        delete_title = _("Delete")

        actions_html = f"""
        <div class="hf-action-group" style="display:inline-flex; gap:6px;">
            <a href="{edit_url}" class="hf-action-btn edit" title="{edit_title}">
                <i class="fas fa-edit"></i>
            </a>
            <button type="button" class="hf-action-btn delete btn-delete-palette"
                data-url="{delete_url}"
                data-name="{obj.code} - {obj.name}"
                title="{delete_title}">
                <i class="fas fa-trash-alt"></i>
            </button>
        </div>
        """

        return {
            "code": code_html,
            "name": name_html,
            "branch": branch_html,
            "company": company_html,
            "ambient_capacity": f'<span class="font-mono text-slate-700 font-medium">{ambient_str}</span>',
            "ac_room_capacity": f'<span class="font-mono text-slate-700 font-medium">{ac_room_str}</span>',
            "capacity": f'<span class="font-mono font-bold text-blue-700 bg-blue-50/80 px-2 py-0.5 rounded border border-blue-100">{capacity_str}</span>',
            "status": status_html,
            "actions": actions_html,
        }


# ── List View ───────────────────────────────────────────────────────
class WarehousePaletteListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    model = WarehousePalette
    template_name = "warehouse_palettes/list.html"
    context_object_name = "palettes"
    permission_required = "base.view_warehousepalette"

    def has_permission(self):
        return check_warehouse_palette_perm(self.request.user, self.permission_required)

    def get(self, request, *args, **kwargs):
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="BOM",
            feature="Warehouse Palettes",
            description="User accessed the Warehouse Palettes list view.",
            status="SUCCESS",
            log_type="SYSTEM",
        )
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return WarehousePalette.objects.filter(deleted=False).select_related("company", "branch")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["branches"] = Branch.objects.filter(deleted=False).order_by("name")
        return context


# ── Create View ─────────────────────────────────────────────────────
class WarehousePaletteCreateView(
    LoginRequiredMixin, PermissionRequiredMixin, CreateView
):
    model = WarehousePalette
    form_class = WarehousePaletteForm
    template_name = "warehouse_palettes/form.html"
    success_url = reverse_lazy("bom:warehouse_palettes:warehouse_palette_list")
    permission_required = "base.add_warehousepalette"

    def has_permission(self):
        return check_warehouse_palette_perm(self.request.user, self.permission_required)

    def form_valid(self, form):
        obj = form.save(commit=False)
        obj._request_user = self.request.user
        obj.save()

        SystemLogService.log(
            request=self.request,
            action=LogAction.CREATE,
            module="BOM",
            feature="Warehouse Palettes",
            obj=obj,
            description=f"Created Warehouse Palette: {obj.code} - {obj.name}",
            status="SUCCESS",
            log_type="SYSTEM",
        )

        messages.success(self.request, _("Warehouse Palette successfully created."))
        return super().form_valid(form)


# ── Update View ─────────────────────────────────────────────────────
class WarehousePaletteUpdateView(
    LoginRequiredMixin, PermissionRequiredMixin, UpdateView
):
    model = WarehousePalette
    form_class = WarehousePaletteForm
    template_name = "warehouse_palettes/form.html"
    success_url = reverse_lazy("bom:warehouse_palettes:warehouse_palette_list")
    permission_required = "base.change_warehousepalette"

    def has_permission(self):
        return check_warehouse_palette_perm(self.request.user, self.permission_required)

    def form_valid(self, form):
        obj = form.save(commit=False)
        obj._request_user = self.request.user
        obj.save()

        SystemLogService.log(
            request=self.request,
            action=LogAction.UPDATE,
            module="BOM",
            feature="Warehouse Palettes",
            obj=obj,
            description=f"Updated Warehouse Palette: {obj.code} - {obj.name}",
            status="SUCCESS",
            log_type="SYSTEM",
        )

        messages.success(self.request, _("Warehouse Palette successfully updated."))
        return super().form_valid(form)


# ── Soft Delete View ────────────────────────────────────────────────
class WarehousePaletteDeleteView(
    LoginRequiredMixin, PermissionRequiredMixin, DeleteView
):
    model = WarehousePalette
    success_url = reverse_lazy("bom:warehouse_palettes:warehouse_palette_list")
    permission_required = "base.delete_warehousepalette"

    def has_permission(self):
        return check_warehouse_palette_perm(self.request.user, self.permission_required)

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        self.object._request_user = request.user

        # 100% Data Preservation: Soft delete only via GenericAbstract.delete()
        self.object.delete()

        SystemLogService.log(
            request=request,
            action=LogAction.DELETE,
            module="BOM",
            feature="Warehouse Palettes",
            obj=self.object,
            description=f"Soft deleted Warehouse Palette: {self.object.code} - {self.object.name}",
            status="SUCCESS",
            log_type="SYSTEM",
        )

        is_ajax = request.headers.get("x-requested-with") == "XMLHttpRequest" or request.content_type == "application/json"
        if is_ajax:
            return JsonResponse({"status": "success", "message": _("Warehouse Palette successfully deleted.")})

        messages.success(request, _("Warehouse Palette successfully deleted."))
        return HttpResponseRedirect(self.get_success_url())
