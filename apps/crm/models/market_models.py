from django.db import models
from apps.base.models.abstract_models import GenericAbstract

class MarketCompany(GenericAbstract):
    base_company = models.ForeignKey(
        'base.Company',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='market_companies',
        verbose_name='Base Company'
    )
    iqvia_company = models.ForeignKey(
        'analytics.IQV_Company',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='market_companies',
        verbose_name='IQVIA Company'
    )
    ipmg_company = models.IntegerField(
        null=True,
        blank=True,
        verbose_name='IPMG Company ID'
    )
    effective_date = models.DateField(
        null=True,
        blank=True,
        verbose_name='Effective Date'
    )

    class Meta:
        db_table = 'market_company'
        verbose_name = 'Market Company'
        verbose_name_plural = 'Market Companies'
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def __str__(self):
        return f"{self.name}" if self.name else f"Market Company {self.id}"


class MarketProduct(GenericAbstract):
    market_company = models.ForeignKey(
        'MarketCompany',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        db_column='id_market_company',
        related_name='market_products',
        verbose_name='Market Company'
    )
    base_product = models.ForeignKey(
        'sales.Product',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='market_products',
        verbose_name='Base Product'
    )
    iqvia_product = models.ForeignKey(
        'analytics.IQV_Product',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='market_products',
        verbose_name='IQVIA Product'
    )
    ipmg_product = models.IntegerField(
        null=True,
        blank=True,
        verbose_name='IPMG Product ID'
    )
    effective_date = models.DateField(
        null=True,
        blank=True,
        verbose_name='Effective Date'
    )

    class Meta:
        db_table = 'market_product'
        verbose_name = 'Market Product'
        verbose_name_plural = 'Market Products'
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def __str__(self):
        return f"{self.name}" if self.name else f"Market Product {self.id}"
