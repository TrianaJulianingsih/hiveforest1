from django.db import migrations
from django.utils import timezone

# RA decision (Oct/04-2026, via Akram): look-alike pack sizes become one spelling
MERGES = {
    "Softbag @ 500 ml": "Softbag @ 500 mL",
    "Double softbag @ 500 ml": "Double softbag @ 500 mL",
    "Fiber drum, 1 double polyethylene bag @ 2000 tablets": "Fiber Drum, 1 double polyethylene bag @ 2000 tablets",
}


def row_label(row):
    # Same title as ProductMaster._label(): Product ID (or brand) - Pack Size
    product = row.product if row.product_id else None
    head = ""
    if product is not None:
        head = product.product_id or (product.product_name.name if product.product_name_id else "")
    pack_size = row.pack_size.name if row.pack_size_id else ""
    return " - ".join(part for part in (head, pack_size) if part)


def forwards(apps, schema_editor):
    PackSize = apps.get_model("regulatory", "PackSize")
    ProductMaster = apps.get_model("regulatory", "ProductMaster")
    now = timezone.now()
    moved = []
    for wrong_name, right_name in MERGES.items():
        right = PackSize.objects.filter(deleted=False, name=right_name).first()
        wrong = PackSize.objects.filter(deleted=False, name=wrong_name)
        # Skipped where the data has no such pair (for example on another server)
        if right is None or not wrong.exists():
            continue
        rows = ProductMaster.objects.filter(pack_size__in=wrong)
        moved += list(rows.values_list("pk", flat=True))
        rows.update(pack_size=right, uat=now)
        wrong.update(deleted=True, dat=now)
    titles = []
    for row in ProductMaster.objects.filter(pk__in=moved).select_related("product__product_name", "pack_size"):
        row.name = row_label(row)[:100]
        titles.append(row)
    ProductMaster.objects.bulk_update(titles, ["name"])
    print(f"\n  Product Master rows moved: {len(moved)}")


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0036_ra_value_lists"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]