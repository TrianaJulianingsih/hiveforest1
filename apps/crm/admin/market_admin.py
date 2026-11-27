from django.contrib import admin
from apps.base.admin_base import BaseModelAdmin
from apps.base.admin_utils import MassActionMixin
from apps.crm.models.market_models import MarketCompany, MarketProduct

# CRM | Market
# __________________________

@admin.register(MarketCompany)
class MarketCompanyAdmin(MassActionMixin, BaseModelAdmin):
    list_display = ('name', 'base_company', 'iqvia_company', 'ipmg_company', 'effective_date')
    fields = None
    fieldsets = (
        ('Primary Info', {
            'fields': ('name', 'base_company', 'iqvia_company', 'ipmg_company', 'effective_date', 'description', 'remark')
        }),
        ('System Info', {
            'classes': ('collapsed',),
            'fields': ('status', 'slug', 'cat', 'cby', 'uat', 'uby', 'dat', 'dby', 'deleted'),
            'description': 'System related information.',
        }),
    )

@admin.register(MarketProduct)
class MarketProductAdmin(MassActionMixin, BaseModelAdmin):
    list_display = ('name', 'market_company', 'base_product', 'iqvia_product', 'ipmg_product', 'effective_date')
    fields = None
    fieldsets = (
        ('Primary Info', {
            'fields': ('name', 'market_company', 'base_product', 'iqvia_product', 'ipmg_product', 'effective_date', 'description', 'remark')
        }),
        ('System Info', {
            'classes': ('collapsed',),
            'fields': ('status', 'slug', 'cat', 'cby', 'uat', 'uby', 'dat', 'dby', 'deleted'),
            'description': 'System related information.',
        }),
    )
