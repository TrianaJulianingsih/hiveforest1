import django.db.models.deletion

from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):

    dependencies = [
        ("bom", "0002_seed_best_estimate_translations"),
    ]

    operations = [
        migrations.AlterField(
            model_name="bestestimate",
            name="rm",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="bestestimate_rm",
                to="humancapital.employee",
            ),
        ),
        migrations.AddIndex(
            model_name="bestestimate",
            index=models.Index(fields=["period", "status"], name="be_period_status_idx"),
        ),
        migrations.AddIndex(
            model_name="bestestimate",
            index=models.Index(fields=["am", "period"], name="be_am_period_idx"),
        ),
        migrations.AddIndex(
            model_name="bestestimate",
            index=models.Index(fields=["region", "period"], name="be_region_period_idx"),
        ),
        migrations.AddConstraint(
            model_name="bestestimate",
            constraint=models.UniqueConstraint(
                condition=Q(deleted=False),
                fields=("period", "am"),
                name="unique_active_be_period_am",
            ),
        ),
        migrations.AddIndex(
            model_name="bestestimatedetail",
            index=models.Index(fields=["header", "subgroup"], name="be_detail_header_subgroup_idx"),
        ),
    ]