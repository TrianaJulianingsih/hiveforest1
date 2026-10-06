from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from import_export.admin import ImportExportModelAdmin
from import_export.formats.base_formats import CSV, XLSX

from apps.base.admin_base import BaseModelAdmin
from apps.base.admin_utils import MassActionMixin
from apps.base.models.currency_models import Currency
from apps.base.models.resource_models import CurrencyImportRsc


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: CurrencyAdmin                                         ║
# ║  Type: ModelAdmin                                            ║
# ║  Purpose: Master Currency Administration                     ║
# ╟──────────────────────────────────────────────────────────────╢
# ║  Path: apps/base/admin/currency_admin.py                     ║
# ║  Created: Sep/25-2026 by Faisal S                            ║
# ╚══════════════════════════════════════════════════════════════╝
@admin.register(Currency)
class CurrencyAdmin(MassActionMixin, BaseModelAdmin, ImportExportModelAdmin):
    resource_class = CurrencyImportRsc
    import_formats = [CSV, XLSX]
    export_formats = [CSV, XLSX]
    list_per_page = 50

    list_display = (
        BaseModelAdmin.list_display_id
        + ("code_badge",)
        + BaseModelAdmin.list_display_name
        + (
            "symbol_badge",
            "country",
            "exchange_rate_display",
            "is_default_badge",
        )
        + BaseModelAdmin.list_display_info
        + BaseModelAdmin.list_display_last
    )
    list_display_links = ("id", "code_badge", "name")
    search_fields = BaseModelAdmin.search_fields + (
        "code",
        "symbol",
        "country__name",
        "country_name",
    )
    list_filter = BaseModelAdmin.list_filter + (
        "is_default",
        "country",
    )
    ordering = ("code",)
    autocomplete_fields = ("country",)

    fields = None
    fieldsets = (
        (
            _("Currency Information"),
            {
                "fields": (
                    ("code", "symbol"),
                    "name",
                    ("country", "country_name"),
                    ("exchange_rate", "is_default"),
                    "description",
                )
            },
        ),
        (
            _("System Info"),
            {
                "classes": ("collapsed",),
                "fields": (
                    "status",
                    "remark",
                    "slug",
                ),
                "description": "System related information.",
            },
        ),
    )

    @admin.display(description=_("Code"), ordering="code")
    def code_badge(self, obj):
        if not obj.code:
            return "-"
        return format_html(
            '<span style="font-weight: 700; background-color: #e3f2fd; color: #0d47a1; '
            'padding: 3px 8px; border-radius: 4px; font-family: monospace; font-size: 0.95em;">{}</span>',
            obj.code,
        )

    @admin.display(description=_("Symbol"), ordering="symbol")
    def symbol_badge(self, obj):
        if not obj.symbol:
            return "-"
        return format_html(
            '<span style="font-weight: 700; color: #2e7d32; font-size: 1.05em; background-color: #e8f5e9; '
            'padding: 2px 7px; border-radius: 4px;">{}</span>',
            obj.symbol,
        )

    @admin.display(description=_("Exchange Rate"), ordering="exchange_rate")
    def exchange_rate_display(self, obj):
        if obj.exchange_rate is None:
            return "-"
        # Format decimal with standard comma/point notation
        formatted = f"{obj.exchange_rate:,.4f}".rstrip("0").rstrip(".")
        return format_html(
            '<span style="font-family: monospace; font-weight: 600;">{}</span>',
            formatted,
        )

    @admin.display(description=_("Default"), ordering="is_default", boolean=True)
    def is_default_badge(self, obj):
        return obj.is_default

    def get_search_results(self, request, queryset, search_term):
        """
        Support search for autocomplete widgets as well as regular admin changelist.
        """
        if "autocomplete" in request.path:
            queryset = queryset.filter(
                admin.models.Q(name__icontains=search_term)
                | admin.models.Q(code__icontains=search_term)
            )
            return queryset, False
        return super().get_search_results(request, queryset, search_term)
