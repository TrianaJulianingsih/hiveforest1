import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("bom", "0004_bestestimate_product_level"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="BestEstimateLegacyInput",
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
                ("be_month1_unit", models.DecimalField(decimal_places=2, default=0, max_digits=18)),
                ("be_month2_unit", models.DecimalField(decimal_places=2, default=0, max_digits=18)),
                ("be_month3_unit", models.DecimalField(decimal_places=2, default=0, max_digits=18)),
                ("cby", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to=settings.AUTH_USER_MODEL, verbose_name="Created by")),
                ("dby", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_deleted", to=settings.AUTH_USER_MODEL, verbose_name="Deleted by")),
                ("header", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="legacy_inputs", to="bom.bestestimate")),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="best_estimate_legacy_inputs", to="sales.product")),
                ("uby", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Updated by")),
            ],
            options={
                "verbose_name": "Best Estimate Legacy Input",
                "verbose_name_plural": "Best Estimate Legacy Inputs",
                "db_table": "bom_bestestimatelegacyinput",
            },
        ),
        migrations.AddConstraint(
            model_name="bestestimatelegacyinput",
            constraint=models.UniqueConstraint(fields=("header", "product"), name="unique_bestestimate_legacy_product"),
        ),
        migrations.AddIndex(
            model_name="bestestimatelegacyinput",
            index=models.Index(fields=["header", "product"], name="be_legacy_header_product_idx"),
        ),
    ]