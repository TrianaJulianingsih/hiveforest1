from django.db import migrations
from django.utils import timezone

# RA decision (Oct/08-2026, via Akram): wrong spelling -> pack size that stays
MERGES = {
    "1 ampoule plastic @ 25 mL": "1 Plastic ampoule @ 25 mL",
    "1 Plastic ampoule @ 10 mL": "1 Ampoule plastic @ 10 mL",
    "Box, 120 ampoule plastic @ 25 mL": "Box, 120 plastic ampoules @ 25 mL",
    "Box, 1 blister @ 10 orally disintegrating tablets": "Box, 1 blister @ 10 orally disintegrating tablet",
    "Box, 1 blister @ 10 tablet": "Box, 1 blister @ 10 tablets",
    "Box, 3 blister @ 10 tablets": "Box, 3 blister @ 10 tablet",
    "Plastic/ Aluminium Foil (36 g), Plastic/Aluminium foil in carton (216 / 6 sachet @ 36 g)": "Plastic/ Aluminium Foil (36 g), Plastic/Aluminium Foil in Carton (216 g / 6 sachet @ 36 g)",
    "Sachet Aluminium Foil (50 g), Sachet ALuminium Foil and Carton (1000g/20 sachet @ 50 g)": "Sachet Aluminium Foil (50 g), Sachet Aluminium Foil and Carton (1000 g/20 sachet @ 50 g)",
    "Soft bag @ 500 mL": "Softbag @ 500 mL",
    "Sotfbag @ 500 mL": "Softbag @ 500 mL",
    "Box, 3 blisters @ 10 tablets": "Box, 3 blister @ 10 tablet",
}


def row_label(row):
    # Same title as ProductMaster._label(): brand - strength - pack size - Product ID
    product = row.product if row.product_id else None
    brand = product.product_name.name if product is not None and product.product_name_id else ""
    code = (product.product_id or "") if product is not None else ""
    strength = row.strength.name if row.strength_id else ""
    pack_size = row.pack_size.name if row.pack_size_id else ""
    return " - ".join(part for part in (brand, strength, pack_size, code) if part)


def key(row, pack_size_id):
    # Product Master key of an active row: product, country, pack size, strength, maker
    return (row.product_id, row.country_id, pack_size_id, row.strength_id or 0, row.drug_product_manufacturer_id or 0)


def forwards(apps, schema_editor):
    PackSize = apps.get_model("regulatory", "PackSize")
    ProductMaster = apps.get_model("regulatory", "ProductMaster")
    now = timezone.now()

    # 1. Wrong pack size -> the one that stays; pairs missing in this database are skipped
    target = {}
    for wrong_name, right_name in MERGES.items():
        right = PackSize.objects.filter(deleted=False, name=right_name).first()
        if right is None:
            continue
        for wrong in PackSize.objects.filter(name=wrong_name).exclude(pk=right.pk):
            target[wrong.pk] = right

    # 2. A row may not become a copy of another active row
    active = ProductMaster.objects.filter(deleted=False)
    taken = {key(row, row.pack_size_id): row for row in active.exclude(pack_size_id__in=target)}
    clashes = []
    for row in active.filter(pack_size_id__in=target).select_related("product", "country", "pack_size"):
        other = taken.setdefault(key(row, target[row.pack_size_id].pk), row)
        if other.pk != row.pk:
            clashes.append(f"row {row.pk} ({row.pack_size.name}) and row {other.pk}: {row.product.name if row.product_id else ''}, {row.country.name if row.country_id else ''}")
    if clashes:
        raise RuntimeError("Same product, country, strength and maker after the merge; delete one row of each pair first:\n  " + "\n  ".join(clashes))

    # 3. Every row moves, soft deleted ones too, so the wrong pack sizes can be deleted for good
    moved = []
    for wrong_id, right in target.items():
        rows = ProductMaster.objects.filter(pack_size_id=wrong_id)
        moved += list(rows.values_list("pk", flat=True))
        rows.update(pack_size=right, uat=now)
    titles = []
    for row in ProductMaster.objects.filter(pk__in=moved).select_related("product__product_name", "strength", "pack_size"):
        row.name = row_label(row)[:100]
        titles.append(row)
    ProductMaster.objects.bulk_update(titles, ["name"])

    # 4. Permanent delete: the merged spellings, and soft deleted pack sizes no row uses (left by 0037)
    used = ProductMaster.objects.values("pack_size_id")
    unused = PackSize.objects.filter(pk__in=list(target)) | PackSize.objects.filter(deleted=True).exclude(pk__in=used)
    deleted, _ = unused.delete()
    print(f"\n  Product Master rows moved: {len(moved)}, pack sizes deleted: {deleted}", end="")


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0042_ra_product_brand_labels"),
    ]

    # Not reversible: the merged pack sizes are deleted for good
    operations = [
        migrations.RunPython(forwards),
    ]