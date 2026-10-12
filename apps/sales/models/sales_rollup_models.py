from django.db import models


class SalesMonthlyRollup(models.Model):
    # Pre-aggregated (business, product, year, month) totals off SellingOut -
    # built to make the CRM Sales Dashboard's product table and charts fast.
    # Those pages were scanning the multi-million-row SellingOut table fresh
    # on every new filter combination (cold cache), taking several seconds
    # each; a "complete" month's numbers never change once the month is over,
    # so there is no reason to keep re-summing its raw rows. Refreshed by the
    # refresh_sales_rollup management command - see that command's docstring
    # for how callers should combine this with a live query for whichever
    # trailing month is still in progress.
    business = models.ForeignKey(
        "humancapital.Business", on_delete=models.CASCADE, verbose_name="Business",
    )
    product = models.ForeignKey(
        "sales.Product", on_delete=models.CASCADE, verbose_name="Product",
    )
    year = models.PositiveSmallIntegerField(verbose_name="Year")
    month = models.PositiveSmallIntegerField(verbose_name="Month")
    total_qty = models.BigIntegerField(default=0, verbose_name="Total Quantity")
    total_gross = models.DecimalField(max_digits=100, decimal_places=2, default=0, verbose_name="Total Gross Value")
    total_disc = models.DecimalField(max_digits=100, decimal_places=2, default=0, verbose_name="Total Discount Value")
    total_net = models.DecimalField(max_digits=100, decimal_places=2, default=0, verbose_name="Total Net Value")
    total_hjp = models.DecimalField(max_digits=100, decimal_places=2, default=0, verbose_name="Total HJP Value")
    last_sale_date = models.DateField(verbose_name="Last Sale Date")

    class Meta:
        verbose_name = "Sales Monthly Rollup"
        verbose_name_plural = "Sales Monthly Rollups"
        constraints = [
            models.UniqueConstraint(
                fields=["business", "product", "year", "month"], name="sales_rollup_unique_bucket",
            ),
        ]
        indexes = [
            # The dashboard always filters by business first, then a
            # year/month range - covers that access pattern directly.
            models.Index(fields=["business", "year", "month"], name="sales_rollup_biz_ym_idx"),
        ]
