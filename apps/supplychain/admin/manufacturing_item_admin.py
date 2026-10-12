from django.forms.widgets import *
from django.forms import TextInput, Textarea
from django.db import models
from django.contrib import admin
from apps.base.admin_base import BaseModelAdmin, PandasImportMixin
from apps.base.admin_utils import MassActionMixin
from apps.base.filters import StatusListFilter, DeletedListFilter
from django.contrib import messages
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.utils.safestring import mark_safe
from django.utils.timezone import now
from decimal import Decimal, InvalidOperation
from django.db.models import Count, Max, QuerySet
from django.utils import timezone
import os
import tempfile
import chardet
import dbfread
import re
from django.urls import path, reverse
from django.utils.text import slugify
from django import forms
import pandas as pd
import numpy as np
from django.shortcuts import redirect, render

class CsvImportForm(forms.Form):
    csv_file = forms.FileField()
from apps.supplychain.models.manufacturing_models import (
    ManufacturingItem,
    ManufacturingItemSubgroup,
    ManufacturingItemGroup,
)
from apps.sales.models.product_models import Product
from apps.base.models.entity_models import Company
from apps.base.models.item_models import UoM

@admin.register(ManufacturingItem)
class ManufacturingItemAdmin(PandasImportMixin, MassActionMixin, BaseModelAdmin):
    list_display = (
        BaseModelAdmin.list_display_id
        + ("code",)
        + BaseModelAdmin.list_display_name
        + (
            "initial",
            "shortname",
            "subgroup",
            "owner",
            "product",
            "deliveryuom",
            "stockuom",
        )
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    list_display_links = ("name",)
    search_fields = BaseModelAdmin.search_fields + (
        "code",
        "name",
        "initial",
        "shortname",
    )
    list_per_page = 1000
    has_pandas_import = True
    autocomplete_fields = ("product",)
    list_select_related = ("product",)
    change_list_template = "admin/supplychain/manufacturingitem/change_list.html"

    fields = None
    fieldsets = (
        (
            "Primary Information",
            {
                "fields": (
                    "code",
                    "name",
                    "initial",
                    "shortname",
                    "description",
                    "subgroup",
                    "owner",
                    "product",
                    "deliveryuom",
                    "stockuom",
                ),
            },
        ),
        (
            "System Information",
            {
                "fields": ("status", "remark", "slug"),
            },
        ),
    )

    _ID_MONTHS = (
        "",
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    )

    def _qad_base_qs(self):
        return ManufacturingItem.objects.filter(deleted=False)

    def _to_local(self, value):
        if not value:
            return None
        if timezone.is_aware(value):
            return timezone.localtime(value)
        return value

    def _format_qad_date(self, value):
        local = self._to_local(value)
        if not local:
            return ""
        return (
            f"{local.day} {self._ID_MONTHS[local.month]} {local.year}, "
            f"{local.strftime('%H:%M')} WIB"
        )

    def _qad_last_at(self):
        agg = self._qad_base_qs().aggregate(
            last_created=Max("qad_cat"),
            last_updated=Max("qad_uat"),
        )
        stamps = [d for d in (agg["last_created"], agg["last_updated"]) if d is not None]
        return max(stamps) if stamps else None

    def _qad_last_date(self):
        last_at = self._to_local(self._qad_last_at())
        return last_at.date() if last_at else None

    def _qad_new_qs(self, last_date):
        return self._qad_base_qs().filter(qad_cat__date=last_date)

    def _qad_updated_qs(self, last_date):
        return (
            self._qad_base_qs()
            .filter(qad_uat__date=last_date)
            .exclude(qad_cat__date=last_date)
        )

    def _qad_change_items(self, last_date):
        items = []
        if not last_date:
            return items
        new_rows = self._qad_new_qs(last_date).values("id", "code", "name").order_by("-id")
        updated_rows = (
            self._qad_updated_qs(last_date).values("id", "code", "name").order_by("-id")
        )
        for row in new_rows:
            items.append(
                {
                    "id": row["id"],
                    "code": row["code"] or "",
                    "name": row["name"] or "",
                    "status": "New",
                }
            )
        for row in updated_rows:
            items.append(
                {
                    "id": row["id"],
                    "code": row["code"] or "",
                    "name": row["name"] or "",
                    "status": "Updated",
                }
            )
        return items

    def _qad_sync_summary(self):
        last_at = self._qad_last_at()
        last_date = self._qad_last_date()
        items = self._qad_change_items(last_date)
        return {
            "qad_last_date": last_date,
            "qad_last_date_display": self._format_qad_date(last_at),
            "qad_new_count": sum(1 for item in items if item["status"] == "New"),
            "qad_updated_count": sum(
                1 for item in items if item["status"] == "Updated"
            ),
            "qad_items": items,
        }

    def changelist_view(self, request, extra_context=None):
        """
        Add pandas import URL and QAD last-sync summary to the changelist.
        """
        opts = self.model._meta
        pandas_import_url = reverse(
            f"admin:{opts.app_label}_{opts.model_name}_pandas_import"
        )
        extra_context = extra_context or {}
        extra_context["has_pandas_import"] = self.has_pandas_import
        extra_context["pandas_import_url"] = pandas_import_url
        extra_context.update(self._qad_sync_summary())
        return super().changelist_view(request, extra_context=extra_context)

    def get_urls(self):
        opts = self.model._meta
        custom_urls = [
            path(
                "qad-last-changes/",
                self.admin_site.admin_view(self.qad_last_changes_view),
                name=f"{opts.app_label}_{opts.model_name}_qad_last_changes",
            ),
        ]
        return custom_urls + super().get_urls()

    def qad_last_changes_view(self, request):
        summary = self._qad_sync_summary()
        return JsonResponse(
            {
                "last_date_display": summary["qad_last_date_display"],
                "new_count": summary["qad_new_count"],
                "updated_count": summary["qad_updated_count"],
                "items": summary["qad_items"],
            }
        )

    def process_pandas_data(self, data):
        """
        Process the imported data and save it to the database.
        """

        def handle_blank(value):
            """
            Convert blank or NaN values to None for decimal fields.
            """
            if pd.isna(value) or value == "":
                return None
            return value

        for _, row in data.iterrows():
            owner_code = row["owner"]
            owner = None
            if pd.notna(owner_code) and owner_code.strip() != "":
                try:
                    owner = Company.objects.get(code=owner_code)
                except Company.DoesNotExist:
                    owner = None

            subgroup_code = row["subgroup"]
            subgroup = None
            if pd.notna(subgroup_code) and str(subgroup_code).strip() != "":
                try:
                    subgroup = ManufacturingItemSubgroup.objects.get(
                        code=str(subgroup_code)
                    )
                except ManufacturingItemSubgroup.DoesNotExist:
                    subgroup = None

            product_code = row["product"]
            product = None
            if pd.notna(product_code) and product_code.strip() != "":
                try:
                    product = Product.objects.get(code=product_code)
                except Product.DoesNotExist:
                    product = None

            code = handle_blank(row["code"])
            description = handle_blank(row["description"])
            remark = handle_blank(row["remark"])
            initial = handle_blank(row["initial"])
            shortname = handle_blank(row["shortname"])

            ManufacturingItem.objects.create(
                code=code,
                name=row["name"],
                description=description,
                remark=remark,
                initial=initial,
                shortname=shortname,
                subgroup=subgroup,
                owner=owner,
                product=product,
                status=row["status"],
            )


@admin.register(ManufacturingItemSubgroup)
class ManufacturingItemSubgroupAdmin(MassActionMixin, BaseModelAdmin):
    list_display = (
        BaseModelAdmin.list_display_id
        + ("code",)
        + BaseModelAdmin.list_display_name
        + ("initial", "shortname", "group")
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    list_display_links = ("name",)
    search_fields = BaseModelAdmin.search_fields + (
        "code",
        "initial",
        "shortname",
        "group__name",
        "group__code",
    )


@admin.register(ManufacturingItemGroup)
class ManufacturingItemGroupAdmin(MassActionMixin, BaseModelAdmin):
    list_display = (
        BaseModelAdmin.list_display_id
        + ("code",)
        + BaseModelAdmin.list_display_name
        + ("initial", "shortname")
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    list_display_links = ("name",)
    search_fields = BaseModelAdmin.search_fields + ("code", "initial", "shortname")


