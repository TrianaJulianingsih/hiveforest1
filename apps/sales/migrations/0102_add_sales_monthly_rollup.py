import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("humancapital", "0043_merge_20260909_1034"),
        ("sales", "0101_add_sellingout_status_deleted_date_index"),
    ]

    operations = [
        migrations.CreateModel(
            name="SalesMonthlyRollup",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("year", models.PositiveSmallIntegerField(verbose_name="Year")),
                ("month", models.PositiveSmallIntegerField(verbose_name="Month")),
                ("total_qty", models.BigIntegerField(default=0, verbose_name="Total Quantity")),
                ("total_gross", models.DecimalField(decimal_places=2, default=0, max_digits=100, verbose_name="Total Gross Value")),
                ("total_disc", models.DecimalField(decimal_places=2, default=0, max_digits=100, verbose_name="Total Discount Value")),
                ("total_net", models.DecimalField(decimal_places=2, default=0, max_digits=100, verbose_name="Total Net Value")),
                ("total_hjp", models.DecimalField(decimal_places=2, default=0, max_digits=100, verbose_name="Total HJP Value")),
                ("last_sale_date", models.DateField(verbose_name="Last Sale Date")),
                ("business", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="humancapital.business", verbose_name="Business")),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="sales.product", verbose_name="Product")),
            ],
            options={
                "verbose_name": "Sales Monthly Rollup",
                "verbose_name_plural": "Sales Monthly Rollups",
            },
        ),
        migrations.AddIndex(
            model_name="salesmonthlyrollup",
            index=models.Index(fields=["business", "year", "month"], name="sales_rollup_biz_ym_idx"),
        ),
        migrations.AddConstraint(
            model_name="salesmonthlyrollup",
            constraint=models.UniqueConstraint(fields=["business", "product", "year", "month"], name="sales_rollup_unique_bucket"),
        ),
    ]
