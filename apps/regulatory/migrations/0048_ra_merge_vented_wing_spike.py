import re
from collections import Counter

from django.db import migrations
from django.utils import timezone

# RA decision (Oct/09-2026, via Akram): the spelling that stays
KEEP = "Vented Wing Spike And Y-Injection Set ; 20 drops/ml"


def key(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def joined(items, separator):
    return separator.join(sorted(item for item in items if item))


def refresh_product_names(Product):
    # Same automatic name as product_models.refresh_product_names()
    rows = Product.objects.filter(deleted=False).values_list(
        "pk", "name", "auto_name", "product_name__name", "dosage_form__name", "route_of_administration__name",
        "product_id", "country__name", "product_masters__deleted", "product_masters__strength__name",
    )
    current, details = {}, {}
    for pk, name, auto_name, brand, form, route, code, country, row_deleted, strength in rows:
        current[pk] = (name, auto_name)
        values = details.setdefault(pk, ([brand, form, route], set(), country or "", code))
        if row_deleted is False:
            values[1].add(strength or "")
    automatic = {
        pk: " - ".join(part for part in (*base, joined(strengths, " / "), country, code) if part)
        for pk, (base, strengths, country, code) in details.items()
    }
    used = Counter(name.lower() for name in automatic.values())
    automatic = {pk: (f"{name} - #{pk}" if used[name.lower()] > 1 else name)[:255] for pk, name in automatic.items()}
    final = {pk: current[pk][0] if automatic[pk] == current[pk][1] else automatic[pk] for pk in automatic}
    used = Counter(name.lower() for name in final.values())
    changed = []
    for pk, name in final.items():
        if used[name.lower()] > 1 and name == automatic[pk]:
            name = f"{name} - #{pk}"[:255]
        if (name, automatic[pk]) != current[pk]:
            changed.append(Product(pk=pk, name=name, auto_name=automatic[pk]))
    Product.objects.bulk_update(changed, ["name", "auto_name"])


def forwards(apps, schema_editor):
    DosageForm = apps.get_model("regulatory", "DosageForm")
    Product = apps.get_model("regulatory", "Product")
    now = timezone.now()
    # Spellings that differ only by letter case, spaces or punctuation are one dosage form
    forms = [form for form in DosageForm.objects.filter(deleted=False).order_by("pk") if key(form.name) == key(KEEP)]
    if not forms:
        print("\n  Dosage forms merged: 0", end="")
        return
    keep = next((form for form in forms if " ".join(form.name.split()) == KEEP), forms[0])
    renamed = keep.name != KEEP
    if renamed:
        DosageForm.objects.filter(pk=keep.pk).update(name=KEEP, uat=now)
    moved = 0
    for form in forms:
        if form.pk != keep.pk:
            # Soft deleted products move too, so a restore never brings the old spelling back
            moved += Product.objects.filter(dosage_form=form).update(dosage_form=keep, uat=now)
            DosageForm.objects.filter(pk=form.pk).update(deleted=True, dat=now, uat=now)
    refresh_product_names(Product)
    print(f"\n  Dosage forms merged: {len(forms) - 1}, products moved: {moved}, renamed: {int(renamed)}", end="")


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0047_ra_product_brand"),
    ]

    # Not reversible: the moved products are not recorded
    operations = [
        migrations.RunPython(forwards),
    ]