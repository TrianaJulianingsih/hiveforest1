import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def backfill_monthly_targets(apps, schema_editor):
    BestEstimateDetail = apps.get_model("bom", "BestEstimateDetail")
    BestEstimateLegacyInput = apps.get_model("bom", "BestEstimateLegacyInput")
    BestEstimateMonthlyTarget = apps.get_model("bom", "BestEstimateMonthlyTarget")

    monthly_targets = []
    seen_keys = set()

    for detail in BestEstimateDetail.objects.filter(deleted=False, product_id__isnull=False).select_related("header"):
        header = detail.header
        period_offsets = [
            (header.period, detail.be_month1_unit),
        ]

        month2 = header.period.month + 1
        year2 = header.period.year + ((month2 - 1) // 12)
        month2 = ((month2 - 1) % 12) + 1
        period_offsets.append((header.period.replace(year=year2, month=month2, day=1), detail.be_month2_unit))

        month3 = header.period.month + 2
        year3 = header.period.year + ((month3 - 1) // 12)
        month3 = ((month3 - 1) % 12) + 1
        period_offsets.append((header.period.replace(year=year3, month=month3, day=1), detail.be_month3_unit))

        for period, unit in period_offsets:
            key = (header.id, detail.product_id, period)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            monthly_targets.append(
                BestEstimateMonthlyTarget(
                    header_id=header.id,
                    product_id=detail.product_id,
                    period=period,
                    unit=unit or 0,
                )
            )

    for legacy_input in BestEstimateLegacyInput.objects.filter(deleted=False, product_id__isnull=False).select_related("header"):
        header = legacy_input.header
        period_offsets = [
            (header.period, legacy_input.be_month1_unit),
        ]

        month2 = header.period.month + 1
        year2 = header.period.year + ((month2 - 1) // 12)
        month2 = ((month2 - 1) % 12) + 1
        period_offsets.append((header.period.replace(year=year2, month=month2, day=1), legacy_input.be_month2_unit))

        month3 = header.period.month + 2
        year3 = header.period.year + ((month3 - 1) // 12)
        month3 = ((month3 - 1) % 12) + 1
        period_offsets.append((header.period.replace(year=year3, month=month3, day=1), legacy_input.be_month3_unit))

        for period, unit in period_offsets:
            key = (header.id, legacy_input.product_id, period)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            monthly_targets.append(
                BestEstimateMonthlyTarget(
                    header_id=header.id,
                    product_id=legacy_input.product_id,
                    period=period,
                    unit=unit or 0,
                )
            )

    if monthly_targets:
        BestEstimateMonthlyTarget.objects.bulk_create(monthly_targets, batch_size=500)


class Migration(migrations.Migration):

    dependencies = [
        ("bom", "0005_bestestimatelegacyinput"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="BestEstimateMonthlyTarget",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(blank=True, default="", max_length=100, verbose_name="Name")),
                ("description", models.CharField(blank=True, default="", max_length=255, null=True, verbose_name="Description")),
                ("remark", models.CharField(blank=True, max_length=255, null=True, verbose_name="Remark")),
                ("status", models.IntegerField(choices=[(1, "Active"), (0, "Inactive")], default=1, verbose_name="Status")),
                ("slug", models.SlugField(blank=True, default=None, max_length=255, null=True, unique=True, verbose_name="Slug")),
                ("cat", models.DateTimeField(auto_now_add=True, verbose_name="Created at")),
                ("uat", models.DateTimeField(blank=True, null=True, verbose_name="Updated at")),
                ("dat", models.DateTimeField(blank=True, null=True, verbose_name="Deleted at")),
                ("deleted", models.BooleanField(default=False)),
                ("period", models.DateField()),
                ("unit", models.DecimalField(decimal_places=2, default=0, max_digits=18)),
                ("cby", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to=settings.AUTH_USER_MODEL, verbose_name="Created by")),
                ("dby", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_deleted", to=settings.AUTH_USER_MODEL, verbose_name="Deleted by")),
                ("header", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="monthly_targets", to="bom.bestestimate")),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="best_estimate_monthly_targets", to="sales.product")),
                ("uby", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Updated by")),
            ],
            options={
                "verbose_name": "Best Estimate Monthly Target",
                "verbose_name_plural": "Best Estimate Monthly Targets",
                "db_table": "bom_bestestimatemonthlytarget",
            },
        ),
        migrations.AddConstraint(
            model_name="bestestimatemonthlytarget",
            constraint=models.UniqueConstraint(fields=("header", "product", "period"), name="unique_bestestimate_monthly_target"),
        ),
        migrations.AddIndex(
            model_name="bestestimatemonthlytarget",
            index=models.Index(fields=["header", "product", "period"], name="be_monthly_target_idx"),
        ),
        migrations.AddIndex(
            model_name="bestestimatemonthlytarget",
            index=models.Index(fields=["period"], name="be_monthly_period_idx"),
        ),
        migrations.RunPython(backfill_monthly_targets, migrations.RunPython.noop),
    ]