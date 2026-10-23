# ╔════════════════════════════════════════════════════════════╗
# ║  Name: EmployeeTitleViews                                  ║
# ║  Type: Views (List, Create, Update, Delete)                ║
# ║  Purpose: Management of Employee Title / Level for HC Core ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/views/employeetitle_views.py      ║
# ║  Created: Oct/20-2026 by HiveForest                        ║
# ║  Updates: Oct/20-2026 - Standard CRUD with soft delete     ║
# ╚════════════════════════════════════════════════════════════╝

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db import transaction
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.translation import gettext as _, gettext_lazy as _lazy
from django.views.generic import CreateView, ListView, UpdateView, View

from apps.base.models.system_log_models import LogAction
from apps.base.services.system_log_service import SystemLogService
from apps.base.utils.translation_utils import clear_translation_cache
from apps.humancapital.forms.employeetitle_forms import EmployeeTitleForm
from apps.humancapital.models.employee_models import EmployeeTitle


class EmployeeTitlePermissionMixin:
    """Universal superadmin bypass and standard permission check for EmployeeTitle."""

    def has_permission(self):
        user = self.request.user
        if getattr(user, "is_superuser", False):
            return True
        perm = getattr(self, "permission_required", None)
        if not perm:
            return True
        if isinstance(perm, (list, tuple)):
            return any(user.has_perm(p) for p in perm)
        return user.has_perm(perm)


class EmployeeTitleListView(LoginRequiredMixin, EmployeeTitlePermissionMixin, PermissionRequiredMixin, ListView):
    model = EmployeeTitle
    template_name = "employeetitle/list.html"
    context_object_name = "employee_titles"
    permission_required = "humancapital.view_employeetitle"

    def get(self, request, *args, **kwargs):
        clear_translation_cache("employeetitle")
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="Human Capital",
            feature="Employee Level List",
            description="User accessed Employee Level list view.",
            status="SUCCESS",
            log_type="SYSTEM",
        )
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return EmployeeTitle.objects.filter(deleted=False).order_by("code")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        qs = self.get_queryset()
        is_super = getattr(user, "is_superuser", False)
        context["total_titles"] = qs.count()
        context["active_titles"] = qs.filter(status=1).count()
        context["can_add"] = is_super or user.has_perm("humancapital.add_employeetitle")
        context["can_change"] = is_super or user.has_perm("humancapital.change_employeetitle")
        context["can_delete"] = is_super or user.has_perm("humancapital.delete_employeetitle")
        return context


class EmployeeTitleCreateView(LoginRequiredMixin, EmployeeTitlePermissionMixin, PermissionRequiredMixin, CreateView):
    model = EmployeeTitle
    form_class = EmployeeTitleForm
    template_name = "employeetitle/form.html"
    success_url = reverse_lazy("humancapital:employeetitle_list")
    permission_required = "humancapital.add_employeetitle"

    def form_valid(self, form):
        try:
            with transaction.atomic():
                obj = form.save(commit=False)
                obj.cby = self.request.user
                obj._request_user = self.request.user
                obj.save()

            SystemLogService.log(
                request=self.request,
                action=LogAction.CREATE,
                module="Human Capital",
                feature="Employee Level Create",
                description=f"User created Employee Level: {obj.code} ({obj.name}).",
                obj=obj,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                self.request,
                _("Employee Level %(code)s successfully created!") % {"code": obj.code},
            )
            return HttpResponseRedirect(self.success_url)
        except Exception as e:
            SystemLogService.log(
                request=self.request,
                action=LogAction.CREATE,
                module="Human Capital",
                feature="Employee Level Create",
                description=f"Failed to create Employee Level: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(self.request, _("Gagal menyimpan Employee Level: %(error)s") % {"error": str(e)})
            return self.form_invalid(form)


class EmployeeTitleUpdateView(LoginRequiredMixin, EmployeeTitlePermissionMixin, PermissionRequiredMixin, UpdateView):
    model = EmployeeTitle
    form_class = EmployeeTitleForm
    template_name = "employeetitle/form.html"
    success_url = reverse_lazy("humancapital:employeetitle_list")
    permission_required = "humancapital.change_employeetitle"

    def get_queryset(self):
        return EmployeeTitle.objects.filter(deleted=False)

    def form_valid(self, form):
        try:
            with transaction.atomic():
                obj = form.save(commit=False)
                obj.uby = self.request.user
                obj.uat = timezone.now()
                obj._request_user = self.request.user
                obj.save()

            SystemLogService.log(
                request=self.request,
                action=LogAction.UPDATE,
                module="Human Capital",
                feature="Employee Level Update",
                description=f"User updated Employee Level: {obj.code}.",
                obj=obj,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                self.request,
                _("Employee Level %(code)s successfully updated!") % {"code": obj.code},
            )
            return HttpResponseRedirect(self.success_url)
        except Exception as e:
            SystemLogService.log(
                request=self.request,
                action=LogAction.UPDATE,
                module="Human Capital",
                feature="Employee Level Update",
                description=f"Failed to update Employee Level: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(self.request, _("Gagal memperbarui Employee Level: %(error)s") % {"error": str(e)})
            return self.form_invalid(form)


class EmployeeTitleDeleteView(LoginRequiredMixin, EmployeeTitlePermissionMixin, PermissionRequiredMixin, View):
    permission_required = "humancapital.delete_employeetitle"

    def post(self, request, pk, *args, **kwargs):
        obj = get_object_or_404(EmployeeTitle, pk=pk, deleted=False)
        code = obj.code
        try:
            with transaction.atomic():
                obj.dby = request.user
                obj.dat = timezone.now()
                obj.deleted = True
                obj._request_user = request.user
                obj.save(update_fields=["deleted", "dat", "dby"])

            SystemLogService.log(
                request=request,
                action=LogAction.DELETE,
                module="Human Capital",
                feature="Employee Level Delete",
                description=f"User soft-deleted Employee Level: {code}.",
                obj=obj,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                request,
                _("Employee Level %(code)s successfully deleted!") % {"code": code},
            )
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"status": "success", "success": True, "message": f"Employee Level {code} deleted."})

            return HttpResponseRedirect(reverse_lazy("humancapital:employeetitle_list"))
        except Exception as e:
            SystemLogService.log(
                request=request,
                action=LogAction.DELETE,
                module="Human Capital",
                feature="Employee Level Delete",
                description=f"Failed to soft delete Employee Level {code}: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(request, _("Gagal menghapus Employee Level: %(error)s") % {"error": str(e)})
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"status": "error", "message": str(e)}, status=400)
            return HttpResponseRedirect(reverse_lazy("humancapital:employeetitle_list"))
