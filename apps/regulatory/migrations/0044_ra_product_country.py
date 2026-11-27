from collections import defaultdict

import django.db.models.deletion
from django.db import migrations, models


def forwards(apps, schema_editor):
    Product = apps.get_model("regulatory", "Product")
    ProductMaster = apps.get_model("regulatory", "ProductMaster")
    countries = defaultdict(set)
    for product_id, country_id in ProductMaster.objects.filter(deleted=False, country__isnull=False).values_list("product_id", "country_id"):
        countries[product_id].add(country_id)
    filled, split = 0, []
    for product_id, found in countries.items():
        if len(found) == 1:
            filled += Product.objects.filter(pk=product_id).update(country_id=found.pop())
        else:
            split.append(product_id)
    print(f"\n  Products given a country: {filled}", end="")
    # Rows in two countries: RA moves the extra rows to their own product, then picks the country
    for name in Product.objects.filter(pk__in=split).order_by("name").values_list("name", flat=True):
        print(f"\n  More than one country, split it in the admin: {name}", end="")


class Migration(migrations.Migration):

    dependencies = [
        ("base", "__latest__"),
        ("regulatory", "0043_ra_clean_pack_sizes"),
    ]

    operations = [
        migrations.AddField(
            model_name="product",
            name="country",
            field=models.ForeignKey(default="", null=True, on_delete=django.db.models.deletion.PROTECT, related_name="ra_products", to="base.country", verbose_name="Country"),
        ),
        migrations.AlterField(
            model_name="productmaster",
            name="country",
            field=models.ForeignKey(blank=True, default="", help_text="Leave empty to use the product's country.", null=True, on_delete=django.db.models.deletion.PROTECT, related_name="ra_product_masters", to="base.country", verbose_name="Country"),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]