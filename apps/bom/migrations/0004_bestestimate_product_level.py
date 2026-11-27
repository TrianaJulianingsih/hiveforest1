import django.db.models.deletion

from django.db import migrations, models


def migrate_subgroup_to_product(apps, schema_editor):
    Product = apps.get_model("sales", "Product")
    BestEstimateDetail = apps.get_model("bom", "BestEstimateDetail")

    subgroup_map = {}
    for product in Product.objects.filter(deleted=False).order_by("name", "id"):
        subgroup_map.setdefault(product.subgroup_id, []).append(product)

    updated_details = []
    for detail in BestEstimateDetail.objects.all().iterator():
        products = subgroup_map.get(detail.subgroup_id, [])
        selected_product = None
        note = detail.remark or ""

        if len(products) == 1:
            selected_product = products[0]
        elif len(products) > 1:
            selected_product = products[0]
            note = (note + " | Migrated from subgroup, review product mapping.").strip(" |")
        else:
            note = (note + " | No active product found for legacy subgroup.").strip(" |")

        detail.product_id = selected_product.id if selected_product else None
        detail.remark = note[:255] if note else detail.remark
        updated_details.append(detail)

    if updated_details:
        BestEstimateDetail.objects.bulk_update(updated_details, ["product", "remark"], batch_size=500)


class Migration(migrations.Migration):

    dependencies = [
        ("bom", "0003_alter_bestestimate_rm_and_constraints"),
        ("sales", "0092_product_box_per_palletac"),
    ]

    operations = [
        migrations.AddField(
            model_name="bestestimatedetail",
            name="product",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="best_estimate_details",
                to="sales.product",
            ),
        ),
        migrations.RunPython(migrate_subgroup_to_product, migrations.RunPython.noop),
        migrations.RemoveIndex(
            model_name="bestestimatedetail",
            name="be_detail_header_subgroup_idx",
        ),
        migrations.RemoveConstraint(
            model_name="bestestimatedetail",
            name="unique_bestestimate_subgroup",
        ),
        migrations.RemoveField(
            model_name="bestestimatedetail",
            name="subgroup",
        ),
        migrations.AddConstraint(
            model_name="bestestimatedetail",
            constraint=models.UniqueConstraint(
                fields=("header", "product"),
                name="unique_bestestimate_product",
            ),
        ),
        migrations.AddIndex(
            model_name="bestestimatedetail",
            index=models.Index(fields=["header", "product"], name="be_detail_header_product_idx"),
        ),
    ]