# ============================================================
#  Name: Incoterm Views
#  Type: Views (List, Create, Update, Delete)
#  Purpose: Management of Master Incoterms for Export SC
# ------------------------------------------------------------
#  Path: apps/supplychain/views/incoterm_views.py
#  Created: Oct/19-2026 by Faisal S
#  Updates: Oct/19-2026 - Initial creation with soft delete
#           Oct/20-2026 - Refactor permissions, logs & clean code
# ============================================================

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db import transaction
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _
from django.views.generic import CreateView, ListView, UpdateView, View

from apps.base.models.system_log_models import LogAction
from apps.base.services.system_log_service import SystemLogService
from apps.base.utils.translation_utils import clear_translation_cache
from apps.supplychain.forms.incoterm_forms import IncotermForm
from apps.supplychain.models.incoterm_models import Incoterm


class IncotermPermissionMixin:
    """Universal superadmin bypass and standard permission check for Incoterm."""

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


class IncotermListView(LoginRequiredMixin, IncotermPermissionMixin, PermissionRequiredMixin, ListView):
    model = Incoterm
    template_name = "incoterm/list.html"
    context_object_name = "incoterms"
    permission_required = "supplychain.view_incoterm"

    def get(self, request, *args, **kwargs):
        clear_translation_cache("incoterm")
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="SupplyChain",
            feature="Incoterm List",
            description="User accessed Master Incoterm List view.",
            status="SUCCESS",
            log_type="SYSTEM",
        )
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return Incoterm.objects.filter(deleted=False).order_by("code")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        qs = self.get_queryset()
        is_super = getattr(user, "is_superuser", False)
        context["total_incoterms"] = qs.count()
        context["active_incoterms"] = qs.filter(status=1).count()
        context["can_add"] = is_super or user.has_perm("supplychain.add_incoterm")
        context["can_change"] = is_super or user.has_perm("supplychain.change_incoterm")
        context["can_delete"] = is_super or user.has_perm("supplychain.delete_incoterm")
        return context


class IncotermCreateView(LoginRequiredMixin, IncotermPermissionMixin, PermissionRequiredMixin, CreateView):
    model = Incoterm
    form_class = IncotermForm
    template_name = "incoterm/form.html"
    success_url = reverse_lazy("supplychain:incoterm_list")
    permission_required = "supplychain.add_incoterm"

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
                module="SupplyChain",
                feature="Incoterm Create",
                description=f"User created Incoterm: {obj.code} ({obj.name}).",
                obj=obj,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                self.request,
                _("Incoterm %(code)s successfully created!") % {"code": obj.code},
            )
            return HttpResponseRedirect(self.success_url)
        except Exception as e:
            SystemLogService.log(
                request=self.request,
                action=LogAction.CREATE,
                module="SupplyChain",
                feature="Incoterm Create",
                description=f"Failed to create Incoterm: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(self.request, _("Gagal menyimpan Incoterm: %(error)s") % {"error": str(e)})
            return self.form_invalid(form)


class IncotermUpdateView(LoginRequiredMixin, IncotermPermissionMixin, PermissionRequiredMixin, UpdateView):
    model = Incoterm
    form_class = IncotermForm
    template_name = "incoterm/form.html"
    success_url = reverse_lazy("supplychain:incoterm_list")
    permission_required = "supplychain.change_incoterm"

    def get_queryset(self):
        return Incoterm.objects.filter(deleted=False)

    def form_valid(self, form):
        try:
            with transaction.atomic():
                obj = form.save(commit=False)
                obj.uby = self.request.user
                obj._request_user = self.request.user
                obj.save()

            SystemLogService.log(
                request=self.request,
                action=LogAction.UPDATE,
                module="SupplyChain",
                feature="Incoterm Update",
                description=f"User updated Incoterm: {obj.code}.",
                obj=obj,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                self.request,
                _("Incoterm %(code)s successfully updated!") % {"code": obj.code},
            )
            return HttpResponseRedirect(self.success_url)
        except Exception as e:
            SystemLogService.log(
                request=self.request,
                action=LogAction.UPDATE,
                module="SupplyChain",
                feature="Incoterm Update",
                description=f"Failed to update Incoterm: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(self.request, _("Gagal memperbarui Incoterm: %(error)s") % {"error": str(e)})
            return self.form_invalid(form)


class IncotermDeleteView(LoginRequiredMixin, IncotermPermissionMixin, PermissionRequiredMixin, View):
    permission_required = "supplychain.delete_incoterm"

    def post(self, request, pk, *args, **kwargs):
        obj = get_object_or_404(Incoterm, pk=pk, deleted=False)
        inco_code = obj.code
        try:
            with transaction.atomic():
                obj.dby = request.user
                obj._request_user = request.user
                obj.delete()  # GenericAbstract triggers soft delete (deleted=True)

            SystemLogService.log(
                request=request,
                action=LogAction.DELETE,
                module="SupplyChain",
                feature="Incoterm Delete",
                description=f"User soft-deleted Incoterm: {inco_code}.",
                obj=obj,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                request,
                _("Incoterm %(code)s successfully deleted!") % {"code": inco_code},
            )
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"status": "success", "message": f"Incoterm {inco_code} deleted."})

            return HttpResponseRedirect(reverse_lazy("supplychain:incoterm_list"))
        except Exception as e:
            SystemLogService.log(
                request=request,
                action=LogAction.DELETE,
                module="SupplyChain",
                feature="Incoterm Delete",
                description=f"Failed to soft delete Incoterm {inco_code}: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(request, _("Gagal menghapus Incoterm: %(error)s") % {"error": str(e)})
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"status": "error", "message": str(e)}, status=400)
            return HttpResponseRedirect(reverse_lazy("supplychain:incoterm_list"))
