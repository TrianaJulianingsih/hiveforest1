from collections import Counter

from django.db import migrations


def refresh_product_names(apps, schema_editor):
    # Same automatic name as product_models.refresh_product_names(); the new formula overwrites every name once
    Product = apps.get_model("regulatory", "Product")
    for product in Product.objects.filter(manufacturing_item__isnull=False).select_related("manufacturing_item"):
        if product.product_id != product.manufacturing_item.code:
            Product.objects.filter(pk=product.pk).update(product_id=product.manufacturing_item.code)
    rows = Product.objects.filter(deleted=False).values_list(
        "pk", "name", "auto_name", "product_name__name", "dosage_form__name", "route_of_administration__name",
        "product_id", "product_masters__deleted", "product_masters__strength",
    )
    current, details = {}, {}
    for pk, name, auto_name, brand, form, route, code, row_deleted, strength in rows:
        current[pk] = (name, auto_name)
        values = details.setdefault(pk, ([brand, form, route], set(), code))
        if row_deleted is False:
            values[1].add(strength or "")

    def joined(items, separator):
        return separator.join(sorted(item for item in items if item))

    automatic = {
        pk: " - ".join(part for part in (*base, joined(strengths, " / "), code) if part)
        for pk, (base, strengths, code) in details.items()
    }
    used = Counter(name.lower() for name in automatic.values())
    automatic = {pk: (f"{name} - #{pk}" if used[name.lower()] > 1 else name)[:255] for pk, name in automatic.items()}
    changed = [Product(pk=pk, name=name, auto_name=name) for pk, name in automatic.items() if (name, name) != current[pk]]
    Product.objects.bulk_update(changed, ["name", "auto_name"])


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0031_ra_product_item_uniq"),
    ]

    operations = [
        migrations.RunPython(refresh_product_names, migrations.RunPython.noop),
    ]