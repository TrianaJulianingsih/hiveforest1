from django.db import models
from django.db.models import Q

from apps.base.models.abstract_models import GenericAbstract

from apps.sales.models.territory_models import (
    SalesRegion,
    SalesArea,
)

from apps.sales.models.product_models import Product

from apps.humancapital.models.employee_models import Employee


class BestEstimateStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    REVIEW = "review", "Review"
    SELESAI = "selesai", "Selesai"


class BestEstimate(GenericAbstract):

    period = models.DateField()

    region = models.ForeignKey(
        SalesRegion,
        on_delete=models.PROTECT,
        related_name="best_estimates",
    )

    area = models.ForeignKey(
        SalesArea,
        on_delete=models.PROTECT,
        related_name="best_estimates",
    )

    am = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        related_name="bestestimate_am",
    )

    rm = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        related_name="bestestimate_rm",
        null=True,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=BestEstimateStatus.choices,
        default=BestEstimateStatus.DRAFT,
    )

    class Meta:
        db_table = "bom_bestestimate"
        verbose_name = "Best Estimate"
        verbose_name_plural = "Best Estimates"
        ordering = ["-period"]
        indexes = [
            models.Index(fields=["period", "status"], name="be_period_status_idx"),
            models.Index(fields=["am", "period"], name="be_am_period_idx"),
            models.Index(fields=["region", "period"], name="be_region_period_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["period", "am"],
                condition=Q(deleted=False),
                name="unique_active_be_period_am",
            )
        ]

        permissions = (
            (
                "submit_bestestimate",
                "Can submit best estimate",
            ),
            (
                "approve_bestestimate",
                "Can approve best estimate",
            ),
        )

    def __str__(self):
        return f"{self.period} - {self.region}"


class BestEstimateDetail(GenericAbstract):

    header = models.ForeignKey(
        BestEstimate,
        on_delete=models.PROTECT,
        related_name="details",
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="best_estimate_details",
        null=True,
        blank=True,
    )

    avg_hjp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    avg_unit = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    avg_value = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    target_hjp = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    target_unit = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    be_month1_unit = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    be_month2_unit = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    be_month3_unit = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    class Meta:
        db_table = "bom_bestestimatedetail"
        verbose_name = "Best Estimate Detail"
        verbose_name_plural = "Best Estimate Details"
        indexes = [
            models.Index(fields=["header", "product"], name="be_detail_header_product_idx"),
        ]

        constraints = [
            models.UniqueConstraint(
                fields=["header", "product"], name="unique_bestestimate_product"
            )
        ]

    def __str__(self):
        return f"{self.header} - {self.product}"


class BestEstimateMonthlyTarget(GenericAbstract):

    header = models.ForeignKey(
        BestEstimate,
        on_delete=models.PROTECT,
        related_name="monthly_targets",
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="best_estimate_monthly_targets",
    )

    period = models.DateField()

    unit = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0,
    )

    class Meta:
        db_table = "bom_bestestimatemonthlytarget"
        verbose_name = "Best Estimate Monthly Target"
        verbose_name_plural = "Best Estimate Monthly Targets"
        indexes = [
            models.Index(fields=["header", "product", "period"], name="be_monthly_target_idx"),
            models.Index(fields=["period"], name="be_monthly_period_idx"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["header", "product", "period"],
                name="unique_bestestimate_monthly_target",
            )
        ]

    def __str__(self):
        return f"{self.header} - {self.product} - {self.period}"
