# ============================================================
#  Name: Customer Views
#  Type: View
#  Purpose: Full CRUD views for Master Customer in Export SC
# ------------------------------------------------------------
#  Path: apps/supplychain/views/customer_views.py
#  Created: Oct/19-2026 by Faisal S
#  Updates: Oct/19-2026 - Initial implementation with
#           Soft Delete, System Logging, Permissions & Cache
#           Oct/20-2026 - Refactor permissions, logs & clean code
# ============================================================

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db import transaction
from django.http import HttpResponseRedirect, JsonResponse
from django.urls import reverse_lazy
from django.utils.translation import gettext_lazy as _
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from apps.base.models.system_log_models import LogAction
from apps.base.services.system_log_service import SystemLogService
from apps.base.utils.translation_utils import clear_translation_cache
from apps.supplychain.forms.customer_forms import (
    CustomerForm,
    CustomerAddressForm,
    CustomerContactForm,
)
from apps.supplychain.models.customer_models import (
    Customer,
    CustomerAddress,
    CustomerContact,
)


class CustomerPermissionMixin:
    """Universal superadmin bypass and standard permission check."""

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


class CustomerListView(LoginRequiredMixin, CustomerPermissionMixin, PermissionRequiredMixin, ListView):
    model = Customer
    template_name = "customer/list.html"
    context_object_name = "customers"
    permission_required = "supplychain.view_customer"

    def get(self, request, *args, **kwargs):
        clear_translation_cache("customer")
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="SupplyChain",
            feature="Customer List",
            description="User accessed Master Customer List view.",
            status="SUCCESS",
            log_type="SYSTEM",
        )
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return (
            Customer.objects.filter(deleted=False)
            .select_related("company", "country", "currency")
            .order_by("name", "code")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        qs = self.get_queryset()
        user = self.request.user
        is_super = getattr(user, "is_superuser", False)

        context["total_customers"] = qs.count()
        context["active_customers"] = qs.filter(status=1).count()
        context["country_count"] = (
            qs.filter(country__isnull=False)
            .values("country")
            .distinct()
            .count()
        )
        context["can_add"] = is_super or user.has_perm("supplychain.add_customer")
        context["can_change"] = is_super or user.has_perm("supplychain.change_customer")
        context["can_delete"] = is_super or user.has_perm("supplychain.delete_customer")
        return context


class CustomerDetailView(LoginRequiredMixin, CustomerPermissionMixin, PermissionRequiredMixin, DetailView):
    model = Customer
    template_name = "customer/detail.html"
    context_object_name = "customer"
    permission_required = "supplychain.view_customer"

    def get(self, request, *args, **kwargs):
        self.object = self.get_object()
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="SupplyChain",
            feature="Customer Detail",
            description=f"User viewed Customer Detail: {self.object.name} ({self.object.code}).",
            obj=self.object,
            status="SUCCESS",
            log_type="SYSTEM",
        )
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return (
            Customer.objects.filter(deleted=False)
            .select_related("company", "country", "currency", "cby", "uby")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        is_super = getattr(user, "is_superuser", False)
        context["can_change"] = is_super or user.has_perm("supplychain.change_customer")
        context["addresses"] = self.object.addresses.filter(deleted=False).order_by("type", "addressee")
        context["contacts"] = self.object.contacts.filter(deleted=False).order_by("last_name", "first_name")
        context["recent_pos"] = (
            self.object.po_export_headers.filter(deleted=False)
            .select_related("country", "currency")
            .order_by("-purchase_date")[:10]
        )
        return context


class CustomerCreateView(LoginRequiredMixin, CustomerPermissionMixin, PermissionRequiredMixin, CreateView):
    model = Customer
    form_class = CustomerForm
    template_name = "customer/form.html"
    success_url = reverse_lazy("supplychain:customer_list")
    permission_required = "supplychain.add_customer"

    def form_valid(self, form):
        try:
            with transaction.atomic():
                self.object = form.save(commit=False)
                self.object.cby = self.request.user
                self.object._request_user = self.request.user
                self.object.save()

            SystemLogService.log(
                request=self.request,
                action=LogAction.CREATE,
                module="SupplyChain",
                feature="Customer Create",
                description=f"User created Customer: {self.object.name} ({self.object.code}).",
                obj=self.object,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                self.request,
                _("Customer '%(name)s' berhasil ditambahkan.") % {"name": self.object.name},
            )
            return HttpResponseRedirect(self.get_success_url())
        except Exception as e:
            SystemLogService.log(
                request=self.request,
                action=LogAction.CREATE,
                module="SupplyChain",
                feature="Customer Create",
                description=f"Failed to create Customer: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(self.request, _("Gagal menambahkan customer: %(error)s") % {"error": str(e)})
            return self.form_invalid(form)


class CustomerUpdateView(LoginRequiredMixin, CustomerPermissionMixin, PermissionRequiredMixin, UpdateView):
    model = Customer
    form_class = CustomerForm
    template_name = "customer/form.html"
    success_url = reverse_lazy("supplychain:customer_list")
    permission_required = "supplychain.change_customer"

    def form_valid(self, form):
        try:
            with transaction.atomic():
                self.object = form.save(commit=False)
                self.object.uby = self.request.user
                self.object._request_user = self.request.user
                self.object.save()

            SystemLogService.log(
                request=self.request,
                action=LogAction.UPDATE,
                module="SupplyChain",
                feature="Customer Update",
                description=f"User updated Customer: {self.object.name} ({self.object.code}).",
                obj=self.object,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                self.request,
                _("Customer '%(name)s' berhasil diperbarui.") % {"name": self.object.name},
            )
            return HttpResponseRedirect(self.get_success_url())
        except Exception as e:
            SystemLogService.log(
                request=self.request,
                action=LogAction.UPDATE,
                module="SupplyChain",
                feature="Customer Update",
                description=f"Failed to update Customer: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(self.request, _("Gagal memperbarui customer: %(error)s") % {"error": str(e)})
            return self.form_invalid(form)


class CustomerDeleteView(LoginRequiredMixin, CustomerPermissionMixin, PermissionRequiredMixin, DeleteView):
    model = Customer
    success_url = reverse_lazy("supplychain:customer_list")
    permission_required = "supplychain.delete_customer"

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        cust_name = self.object.name
        cust_code = self.object.code
        try:
            with transaction.atomic():
                self.object.dby = request.user
                self.object._request_user = request.user
                # Soft delete via GenericAbstract
                self.object.delete()

            SystemLogService.log(
                request=request,
                action=LogAction.DELETE,
                module="SupplyChain",
                feature="Customer Delete",
                description=f"User soft deleted Customer: {cust_name} ({cust_code}).",
                obj=self.object,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                request,
                _("Customer '%(name)s' berhasil dihapus.") % {"name": cust_name},
            )

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"status": "success", "message": f"Customer {cust_name} deleted."})

            return HttpResponseRedirect(self.get_success_url())
        except Exception as e:
            SystemLogService.log(
                request=request,
                action=LogAction.DELETE,
                module="SupplyChain",
                feature="Customer Delete",
                description=f"Failed to soft delete Customer {cust_name}: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(request, _("Gagal menghapus customer: %(error)s") % {"error": str(e)})
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"status": "error", "message": str(e)}, status=400)
            return HttpResponseRedirect(self.get_success_url())


# ============================================================
# CUSTOMER ADDRESS VIEWS
# ============================================================

class CustomerAddressListView(LoginRequiredMixin, CustomerPermissionMixin, PermissionRequiredMixin, ListView):
    model = CustomerAddress
    template_name = "customer/address_list.html"
    context_object_name = "addresses"
    permission_required = "supplychain.view_customeraddress"

    def get(self, request, *args, **kwargs):
        clear_translation_cache("customer")
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="SupplyChain",
            feature="Customer Address List",
            description="User accessed Customer Address List view.",
            status="SUCCESS",
            log_type="SYSTEM",
        )
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return (
            CustomerAddress.objects.filter(deleted=False)
            .select_related("customer", "customer__company", "customer__country")
            .order_by("customer__name", "type", "addressee")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        qs = self.get_queryset()
        user = self.request.user
        is_super = getattr(user, "is_superuser", False)
        context["total_addresses"] = qs.count()
        context["total_customers"] = qs.values("customer").distinct().count()
        context["can_add"] = is_super or user.has_perm("supplychain.add_customeraddress")
        context["can_change"] = is_super or user.has_perm("supplychain.change_customeraddress")
        context["can_delete"] = is_super or user.has_perm("supplychain.delete_customeraddress")
        return context


class CustomerAddressCreateView(LoginRequiredMixin, CustomerPermissionMixin, PermissionRequiredMixin, CreateView):
    model = CustomerAddress
    form_class = CustomerAddressForm
    template_name = "customer/address_form.html"
    success_url = reverse_lazy("supplychain:customer_address_list")
    permission_required = "supplychain.add_customeraddress"

    def form_valid(self, form):
        try:
            with transaction.atomic():
                self.object = form.save(commit=False)
                self.object.cby = self.request.user
                self.object._request_user = self.request.user
                self.object.save()

            SystemLogService.log(
                request=self.request,
                action=LogAction.CREATE,
                module="SupplyChain",
                feature="Customer Address Create",
                description=f"User created Customer Address: {self.object.type} - {self.object.addressee} ({self.object.customer.name}).",
                obj=self.object,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                self.request,
                _("Alamat customer '%(name)s' berhasil ditambahkan.") % {"name": self.object.addressee or self.object.customer.name},
            )
            return HttpResponseRedirect(self.get_success_url())
        except Exception as e:
            SystemLogService.log(
                request=self.request,
                action=LogAction.CREATE,
                module="SupplyChain",
                feature="Customer Address Create",
                description=f"Failed to create Customer Address: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(self.request, _("Gagal menambahkan alamat customer: %(error)s") % {"error": str(e)})
            return self.form_invalid(form)


class CustomerAddressUpdateView(LoginRequiredMixin, CustomerPermissionMixin, PermissionRequiredMixin, UpdateView):
    model = CustomerAddress
    form_class = CustomerAddressForm
    template_name = "customer/address_form.html"
    success_url = reverse_lazy("supplychain:customer_address_list")
    permission_required = "supplychain.change_customeraddress"

    def form_valid(self, form):
        try:
            with transaction.atomic():
                self.object = form.save(commit=False)
                self.object.uby = self.request.user
                self.object._request_user = self.request.user
                self.object.save()

            SystemLogService.log(
                request=self.request,
                action=LogAction.UPDATE,
                module="SupplyChain",
                feature="Customer Address Update",
                description=f"User updated Customer Address: {self.object.type} - {self.object.addressee} ({self.object.customer.name}).",
                obj=self.object,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                self.request,
                _("Alamat customer '%(name)s' berhasil diperbarui.") % {"name": self.object.addressee or self.object.customer.name},
            )
            return HttpResponseRedirect(self.get_success_url())
        except Exception as e:
            SystemLogService.log(
                request=self.request,
                action=LogAction.UPDATE,
                module="SupplyChain",
                feature="Customer Address Update",
                description=f"Failed to update Customer Address: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(self.request, _("Gagal memperbarui alamat customer: %(error)s") % {"error": str(e)})
            return self.form_invalid(form)


class CustomerAddressDeleteView(LoginRequiredMixin, CustomerPermissionMixin, PermissionRequiredMixin, DeleteView):
    model = CustomerAddress
    success_url = reverse_lazy("supplychain:customer_address_list")
    permission_required = "supplychain.delete_customeraddress"

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        addr_name = self.object.addressee or self.object.name
        cust_name = self.object.customer.name
        try:
            with transaction.atomic():
                self.object.dby = request.user
                self.object._request_user = request.user
                self.object.delete()

            SystemLogService.log(
                request=request,
                action=LogAction.DELETE,
                module="SupplyChain",
                feature="Customer Address Delete",
                description=f"User soft deleted Customer Address: {addr_name} ({cust_name}).",
                obj=self.object,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                request,
                _("Alamat customer '%(name)s' berhasil dihapus.") % {"name": addr_name},
            )

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"status": "success", "message": f"Address {addr_name} deleted."})

            return HttpResponseRedirect(self.get_success_url())
        except Exception as e:
            SystemLogService.log(
                request=request,
                action=LogAction.DELETE,
                module="SupplyChain",
                feature="Customer Address Delete",
                description=f"Failed to delete Customer Address {addr_name}: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(request, _("Gagal menghapus alamat customer: %(error)s") % {"error": str(e)})
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"status": "error", "message": str(e)}, status=400)
            return HttpResponseRedirect(self.get_success_url())


# ============================================================
# CUSTOMER CONTACT VIEWS
# ============================================================

class CustomerContactListView(LoginRequiredMixin, CustomerPermissionMixin, PermissionRequiredMixin, ListView):
    model = CustomerContact
    template_name = "customer/contact_list.html"
    context_object_name = "contacts"
    permission_required = "supplychain.view_customercontact"

    def get(self, request, *args, **kwargs):
        clear_translation_cache("customer")
        SystemLogService.log(
            request=request,
            action=LogAction.READ,
            module="SupplyChain",
            feature="Customer Contact List",
            description="User accessed Customer Contact List view.",
            status="SUCCESS",
            log_type="SYSTEM",
        )
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return (
            CustomerContact.objects.filter(deleted=False)
            .select_related("customer", "customer__company")
            .order_by("customer__name", "last_name", "first_name")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        qs = self.get_queryset()
        user = self.request.user
        is_super = getattr(user, "is_superuser", False)
        context["total_contacts"] = qs.count()
        context["total_customers"] = qs.values("customer").distinct().count()
        context["can_add"] = is_super or user.has_perm("supplychain.add_customercontact")
        context["can_change"] = is_super or user.has_perm("supplychain.change_customercontact")
        context["can_delete"] = is_super or user.has_perm("supplychain.delete_customercontact")
        return context


class CustomerContactCreateView(LoginRequiredMixin, CustomerPermissionMixin, PermissionRequiredMixin, CreateView):
    model = CustomerContact
    form_class = CustomerContactForm
    template_name = "customer/contact_form.html"
    success_url = reverse_lazy("supplychain:customer_contact_list")
    permission_required = "supplychain.add_customercontact"

    def form_valid(self, form):
        try:
            with transaction.atomic():
                self.object = form.save(commit=False)
                self.object.cby = self.request.user
                self.object._request_user = self.request.user
                self.object.save()

            SystemLogService.log(
                request=self.request,
                action=LogAction.CREATE,
                module="SupplyChain",
                feature="Customer Contact Create",
                description=f"User created Customer Contact: {self.object.full_name} ({self.object.customer.name}).",
                obj=self.object,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                self.request,
                _("Kontak customer '%(name)s' berhasil ditambahkan.") % {"name": self.object.full_name},
            )
            return HttpResponseRedirect(self.get_success_url())
        except Exception as e:
            SystemLogService.log(
                request=self.request,
                action=LogAction.CREATE,
                module="SupplyChain",
                feature="Customer Contact Create",
                description=f"Failed to create Customer Contact: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(self.request, _("Gagal menambahkan kontak customer: %(error)s") % {"error": str(e)})
            return self.form_invalid(form)


class CustomerContactUpdateView(LoginRequiredMixin, CustomerPermissionMixin, PermissionRequiredMixin, UpdateView):
    model = CustomerContact
    form_class = CustomerContactForm
    template_name = "customer/contact_form.html"
    success_url = reverse_lazy("supplychain:customer_contact_list")
    permission_required = "supplychain.change_customercontact"

    def form_valid(self, form):
        try:
            with transaction.atomic():
                self.object = form.save(commit=False)
                self.object.uby = self.request.user
                self.object._request_user = self.request.user
                self.object.save()

            SystemLogService.log(
                request=self.request,
                action=LogAction.UPDATE,
                module="SupplyChain",
                feature="Customer Contact Update",
                description=f"User updated Customer Contact: {self.object.full_name} ({self.object.customer.name}).",
                obj=self.object,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                self.request,
                _("Kontak customer '%(name)s' berhasil diperbarui.") % {"name": self.object.full_name},
            )
            return HttpResponseRedirect(self.get_success_url())
        except Exception as e:
            SystemLogService.log(
                request=self.request,
                action=LogAction.UPDATE,
                module="SupplyChain",
                feature="Customer Contact Update",
                description=f"Failed to update Customer Contact: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(self.request, _("Gagal memperbarui kontak customer: %(error)s") % {"error": str(e)})
            return self.form_invalid(form)


class CustomerContactDeleteView(LoginRequiredMixin, CustomerPermissionMixin, PermissionRequiredMixin, DeleteView):
    model = CustomerContact
    success_url = reverse_lazy("supplychain:customer_contact_list")
    permission_required = "supplychain.delete_customercontact"

    def delete(self, request, *args, **kwargs):
        self.object = self.get_object()
        contact_name = self.object.full_name
        cust_name = self.object.customer.name
        try:
            with transaction.atomic():
                self.object.dby = request.user
                self.object._request_user = request.user
                self.object.delete()

            SystemLogService.log(
                request=request,
                action=LogAction.DELETE,
                module="SupplyChain",
                feature="Customer Contact Delete",
                description=f"User soft deleted Customer Contact: {contact_name} ({cust_name}).",
                obj=self.object,
                status="SUCCESS",
                log_type="SYSTEM",
            )
            messages.success(
                request,
                _("Kontak customer '%(name)s' berhasil dihapus.") % {"name": contact_name},
            )

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"status": "success", "message": f"Contact {contact_name} deleted."})

            return HttpResponseRedirect(self.get_success_url())
        except Exception as e:
            SystemLogService.log(
                request=request,
                action=LogAction.DELETE,
                module="SupplyChain",
                feature="Customer Contact Delete",
                description=f"Failed to delete Customer Contact {contact_name}: {e}",
                status="FAILED",
                error_message=str(e),
                log_type="SYSTEM",
            )
            messages.error(request, _("Gagal menghapus kontak customer: %(error)s") % {"error": str(e)})
            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                return JsonResponse({"status": "error", "message": str(e)}, status=400)
            return HttpResponseRedirect(self.get_success_url())
