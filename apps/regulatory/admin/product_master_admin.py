import copy
from django import forms
from django.contrib import admin, messages
from django.contrib.admin.widgets import RelatedFieldWidgetWrapper
from django.db.models import Prefetch
from apps.base.admin_base import BaseModelAdmin
from apps.base.admin_utils import register_if_not_registered, MassActionMixin
from apps.regulatory.admin.admin_mixins import RegulatoryChoicesMixin, RegulatorySoftDeleteAdminMixin
from apps.regulatory.models import (
    DrugSubstance,
    MAHolder,
    Product,
    ProductManufacturer,
    ProductMaster,
    ProductMasterDrugSubstance,
    Registration,
    RegulatoryStatus,
)

# Kept once per License No. + Country and shared by every row with that license
LICENSE_FIELDS = {"ma_holder": "MA Holder", "regulatory_status": "Regulatory Status", "approved_indication": "Approved Indication"}


def is_staff_user(request):
    # Product Master is open to every staff user for now (handover decision 9, deploy note)
    return request.user.is_active and request.user.is_staff


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ProductMasterForm                                   ║
# ║  Type: ModelForm                                           ║
# ║  Purpose: One RA line, license details and drug substances ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\product_master_admin.py       ║
# ║  Created: Oct/01-2026 by Akram                             ║
# ║  Updates: Oct/07-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class ProductMasterForm(forms.ModelForm):
    drug_substances = forms.ModelMultipleChoiceField(queryset=DrugSubstance.objects.none(), required=False, label="Drug Substance", widget=forms.SelectMultiple(attrs={"class": "ra-checklist"}))
    license_no = forms.CharField(max_length=255, required=False, label="License No.")
    ma_holder = forms.ModelChoiceField(queryset=MAHolder.objects.none(), required=False, label="MA Holder", widget=forms.Select(attrs={"class": "ra-searchable"}))
    regulatory_status = forms.ModelChoiceField(queryset=RegulatoryStatus.objects.none(), required=False, label="Regulatory Status", widget=forms.Select(attrs={"class": "ra-searchable"}))
    approved_indication = forms.CharField(required=False, label="Approved Indication", widget=forms.Textarea(attrs={"rows": 3}))

    class Meta:
        model = ProductMaster
        fields = (
            "product",
            "strength",
            "pack_size",
            "drug_product_manufacturer",
            "shelf_life",
            "storage_condition",
            "initial_approval_date",
            "current_approval_date",
            "license_validity",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        substances = self.fields["drug_substances"]
        substances.queryset = DrugSubstance.objects.filter(deleted=False).order_by("name")
        holders = self.fields["ma_holder"]
        holders.queryset = MAHolder.objects.filter(deleted=False).order_by("name")
        self.fields["regulatory_status"].queryset = RegulatoryStatus.objects.filter(deleted=False).order_by("name")
        row = self.instance
        if row.pk:
            links = row.drug_substance_links.filter(deleted=False)
            self.initial.setdefault("drug_substances", list(links.values_list("drug_substance_id", flat=True)))
        registration = row.registration if row.pk and row.registration_id else None
        if registration is not None:
            self.initial.setdefault("license_no", registration.license_no)
            self.initial.setdefault("ma_holder", registration.ma_holder_id)
            self.initial.setdefault("regulatory_status", registration.regulatory_status_id)
            self.initial.setdefault("approved_indication", registration.approved_indication)

    def clean(self):
        cleaned_data = super().clean()
        cleaned_data["license_no"] = (cleaned_data.get("license_no") or "").strip()
        typed = [name for name in LICENSE_FIELDS if name in self.changed_data and cleaned_data.get(name)]
        if typed and not cleaned_data["license_no"]:
            self.add_error("license_no", "MA Holder, Regulatory Status and Approved Indication belong to a license; fill the License No. first.")
        return cleaned_data


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ProductMasterAdmin                                  ║
# ║  Type: Model                                               ║
# ║  Purpose: One row per RA line, like the RA SharePoint list ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\product_master_admin.py       ║
# ║  Created: Oct/01-2026 by Akram                             ║
# ║  Updates: Oct/08-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
@register_if_not_registered(ProductMaster)
class ProductMasterAdmin(RegulatorySoftDeleteAdminMixin, MassActionMixin, RegulatoryChoicesMixin, BaseModelAdmin):
    form = ProductMasterForm
    # Same column order as the RA SharePoint list
    list_display = (
        "country",
        "product_code",
        "product_type",
        "product_group",
        "product_name",
        "strength",
        "dosage_form",
        "route_of_administration",
        "drug_substances",
        "pack_size",
        "license_no",
        "ma_holder",
        "initial_approval_date",
        "current_approval_date",
        "license_validity",
        "regulatory_status",
        "storage_condition",
        "manufacturer",
        "site_name",
        "shelf_life",
        "commercial_status",
    )
    list_display_links = ("product_name",)
    list_per_page = 500  # Akram | RA - one page, DataTables only sees the current page
    ordering = ("product__name", "pack_size__name")
    search_fields = BaseModelAdmin.search_fields + (
        "product__product_id",
        "product__name",
        "product__product_name__name",
        "product__country__name",
        "pack_size__name",
        "strength__name",
        "registration__license_no",
        "drug_product_manufacturer__name",
    )
    readonly_fields = BaseModelAdmin.readonly_fields
    prepopulated_fields = {}
    fields = None
    fieldsets = (
        (
            "Primary Info",
            {
                "fields": (
                    "product",
                    "strength",
                    "pack_size",
                    "drug_product_manufacturer",
                    "drug_substances",
                    "shelf_life",
                    "storage_condition",
                    # Filled once the registration is issued
                    "license_no",
                    "ma_holder",
                    "regulatory_status",
                    "approved_indication",
                    "initial_approval_date",
                    "current_approval_date",
                    "license_validity",
                    "description",
                    "remark",
                )
            },
        ),
        (
            "System Info",
            {
                "classes": ("collapsed",),
                "fields": ("status", "slug"),
                "description": "System related information.",
            },
        ),
    )

    def get_queryset(self, request):
        links = ProductMasterDrugSubstance.objects.filter(deleted=False).select_related("drug_substance")
        return (
            super().get_queryset(request)
            .select_related(
                "product__country",
                "registration__ma_holder",
                "registration__regulatory_status",
                "strength",
                "pack_size",
                "shelf_life",
                "storage_condition",
                "product__commercial_status",
                "product__product_type",
                "product__dosage_form",
                "product__route_of_administration",
                "product__business",
                "product__product_name",
                "drug_product_manufacturer__company",
                "drug_product_manufacturer__site",
            )
            .prefetch_related(Prefetch("drug_substance_links", queryset=links, to_attr="ra_substances"))
        )

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        # Both fields live outside ProductMaster, so Django does not add the usual icons by itself
        targets = {
            "ma_holder": Registration._meta.get_field("ma_holder").remote_field,
            "regulatory_status": Registration._meta.get_field("regulatory_status").remote_field,
            "drug_substances": ProductMasterDrugSubstance._meta.get_field("drug_substance").remote_field,
        }
        for name, remote_field in targets.items():
            related_admin = self.admin_site._registry.get(remote_field.model)
            if name not in form.base_fields or related_admin is None:
                continue
            field = copy.deepcopy(form.base_fields[name])
            field.widget = RelatedFieldWidgetWrapper(
                field.widget,
                remote_field,
                self.admin_site,
                can_add_related=related_admin.has_add_permission(request),
                can_change_related=related_admin.has_change_permission(request),
                can_view_related=related_admin.has_view_permission(request),
            )
            form.base_fields[name] = field
        return form

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "product":
            kwargs["queryset"] = Product.objects.filter(deleted=False).order_by("name")
        elif db_field.name == "drug_product_manufacturer":
            kwargs["queryset"] = ProductManufacturer.objects.filter(deleted=False).select_related("company", "site").order_by("name")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def has_module_permission(self, request):
        return is_staff_user(request)

    def has_view_permission(self, request, obj=None):
        return is_staff_user(request)

    def has_add_permission(self, request):
        return is_staff_user(request)

    def has_change_permission(self, request, obj=None):
        return is_staff_user(request)

    def save_model(self, request, obj, form, change):
        obj.registration = self.save_registration(request, obj, form)
        super().save_model(request, obj, form, change)

    def save_registration(self, request, row, form):
        data = form.cleaned_data
        license_no = data.get("license_no", "")
        if not license_no:
            return None
        country = row.product.country if row.product_id else None
        registration = Registration.objects.filter(deleted=False, license_no__iexact=license_no, country=country).first()
        existed = registration is not None
        # Moving to a license that already exists: its details win unless RA typed new ones
        joined = existed and registration.pk != (row.registration_id or None)
        if registration is None:
            registration = Registration(license_no=license_no, country=country, ma_holder=None, regulatory_status=None)
        changed = []
        for name in LICENSE_FIELDS:
            if joined and name not in form.changed_data:
                continue
            value = data.get(name)
            if name in ("ma_holder", "regulatory_status"):
                if getattr(registration, f"{name}_id") != (value.pk if value else None):
                    setattr(registration, name, value)
                    changed.append(name)
            elif (getattr(registration, name) or "") != (value or ""):
                setattr(registration, name, value or "")
                changed.append(name)
        if not existed or changed:
            registration.save()
        others = registration.product_masters.filter(deleted=False).exclude(pk=row.pk).count()
        label = f"{registration.license_no} ({country})"
        if existed and changed and others:
            fields = ", ".join(LICENSE_FIELDS[name] for name in changed)
            self.message_user(request, f"License {label} is also used by {others} other row(s); the new {fields} applies to them too.", messages.WARNING)
        elif joined:
            self.message_user(request, f"License {label} already exists; this row now uses its MA Holder, Regulatory Status and Approved Indication.", messages.INFO)
        return registration

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        row = form.instance
        chosen = {substance.pk for substance in form.cleaned_data.get("drug_substances", [])}
        current = {link.drug_substance_id: link for link in row.drug_substance_links.filter(deleted=False)}
        for substance_id, link in current.items():
            if substance_id not in chosen:
                link.delete()
        for substance_id in chosen - set(current):
            ProductMasterDrugSubstance(product_master=row, drug_substance_id=substance_id).save()

    @staticmethod
    def _value(item, name):
        value = getattr(item, name, None) if item is not None else None
        return "" if value is None else value

    @admin.display(description="Product ID", ordering="product__product_id")
    def product_code(self, obj):
        return self._value(obj.product, "product_id")

    @admin.display(description="Product Type")
    def product_type(self, obj):
        return self._value(obj.product, "product_type")

    @admin.display(description="Product Group")
    def product_group(self, obj):
        return self._value(obj.product, "business")

    @admin.display(description="Product Brand", ordering="product__product_name__name")
    def product_name(self, obj):
        return self._value(obj.product, "product_name")

    @admin.display(description="Dosage Forms / Device Type")
    def dosage_form(self, obj):
        return self._value(obj.product, "dosage_form")

    @admin.display(description="Route of Administration")
    def route_of_administration(self, obj):
        return self._value(obj.product, "route_of_administration")

    @admin.display(description="Drug Substance")
    def drug_substances(self, obj):
        return "; ".join(sorted(link.drug_substance.name for link in obj.ra_substances))

    @admin.display(description="License No.", ordering="registration__license_no")
    def license_no(self, obj):
        return self._value(obj.registration, "license_no")

    @admin.display(description="MA Holder")
    def ma_holder(self, obj):
        return self._value(obj.registration, "ma_holder")

    @admin.display(description="Regulatory Status", ordering="registration__regulatory_status__name")
    def regulatory_status(self, obj):
        return self._value(obj.registration, "regulatory_status")

    @admin.display(description="Drug Product Manufacturer", ordering="drug_product_manufacturer__company__name")
    def manufacturer(self, obj):
        return self._value(obj.drug_product_manufacturer, "company")

    @admin.display(description="Site", ordering="drug_product_manufacturer__site__name")
    def site_name(self, obj):
        maker = obj.drug_product_manufacturer
        return maker.site.name if maker is not None and maker.site_id else ""

    @admin.display(description="Commercial Status", ordering="product__commercial_status__name")
    def commercial_status(self, obj):
        return self._value(obj.product, "commercial_status")

    @admin.display(description="Country", ordering="product__country__name")
    def country(self, obj):
        return self._value(obj.product, "country")