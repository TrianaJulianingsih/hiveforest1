import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("sales", "0098_merge_20260820_1146"),
        ("sales", "0099_alter_sellingout_prsnbmp_alter_sellingout_prsnbp"),
        ("humancapital", "0040_merge_20260820_1146"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ProductAssignment",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("name", models.CharField(blank=True, default="", max_length=100, verbose_name="Name")),
                ("description", models.CharField(blank=True, default="", max_length=255, null=True, verbose_name="Description")),
                ("remark", models.CharField(blank=True, max_length=255, null=True, verbose_name="Remark")),
                ("status", models.IntegerField(choices=[(1, "Active"), (0, "Inactive")], default=1, verbose_name="Status")),
                ("slug", models.SlugField(blank=True, default=None, max_length=255, null=True, unique=True, verbose_name="Slug")),
                ("cat", models.DateTimeField(auto_now_add=True, verbose_name="Created at")),
                ("uat", models.DateTimeField(blank=True, null=True, verbose_name="Updated at")),
                ("dat", models.DateTimeField(blank=True, null=True, verbose_name="Deleted at")),
                ("deleted", models.BooleanField(default=False)),
                ("code", models.CharField(default="", max_length=50, verbose_name="Code")),
                ("initial", models.CharField(blank=True, default="", max_length=30, null=True, verbose_name="Initial")),
                ("shortname", models.CharField(blank=True, default="", max_length=50, null=True, verbose_name="Shortname")),
                ("effective", models.DateField(verbose_name="Effective")),
                ("terminated", models.DateField(blank=True, null=True, verbose_name="Terminated")),
                ("cby", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to=settings.AUTH_USER_MODEL, verbose_name="Created by")),
                ("dby", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_deleted", to=settings.AUTH_USER_MODEL, verbose_name="Deleted by")),
                ("position", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="product_assignments", to="humancapital.position", verbose_name="Position")),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="position_assignments", to="sales.product", verbose_name="Product")),
                ("uby", models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="%(class)s_updated", to=settings.AUTH_USER_MODEL, verbose_name="Updated by")),
            ],
            options={
                "verbose_name": "Product Assignment",
                "verbose_name_plural": "Product Assignments",
                "ordering": ("position__name", "product__name", "-effective", "-id"),
                "permissions": [("soft_delete", "Can delete items"), ("soft_restore", "Can restore deleted items")],
            },
        ),
        migrations.AddIndex(
            model_name="productassignment",
            index=models.Index(fields=["position", "product", "effective"], name="sales_pa_pos_prod_eff_idx"),
        ),
        migrations.AddIndex(
            model_name="productassignment",
            index=models.Index(fields=["position", "status", "terminated"], name="sales_pa_pos_status_idx"),
        ),
    ]
