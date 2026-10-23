from django.db import migrations
from django.utils import timezone

# Typo fixes only: spacing, letter case, punctuation, degC, decimal comma
STRENGTH = {
    "0,15 g; 1,55 g; 3 g": "0.15 g / 1.55 g / 3 g",
    "0.1 g; 0.15 g; 1.9 g; 3 g": "0.1 g / 0.15 g / 1.9 g / 3 g",
    "0.9% Sodium Chloride": "0.9% Sodium chloride",
    "0,9% Sodium chloride injection": "0.9% Sodium chloride injection",
    "0.9% Sodium Chloride Injection": "0.9% Sodium chloride injection",
    "14,850 g; 0,750 g; 0,875 g; 1,120 g": "14.850 g / 0.750 g / 0.875 g / 1.120 g",
    "14,85 g ~ 13,50 g / 0,75 g / 0.875 g / 1.12 g": "14.85 g ~ 13.50 g / 0.75 g / 0.875 g / 1.12 g",
    "1.7 g~1.025 g / 5.5 g~5 g / 3.185 g / 0.149 g / 0.102 g / 0.337 g / 0.294 g": "1.7 g ~ 1.025 g / 5.5 g ~ 5 g / 3.185 g / 0.149 g / 0.102 g / 0.337 g / 0.294 g",
    "20,625 g; 1,125 g": "20.625 g / 1.125 g",
    "27,5 g; 3 g; 0,15 g; 0,1 g; 1,9g": "27.5 g / 3 g / 0.15 g / 0.1 g / 1.9 g",
    "30 g / 4,5 g": "30 g / 4.5 g",
    "8,4% Sodium bicarbonate": "8.4% Sodium bicarbonate",
    "Magnesium sulfate heptahydarte": "Magnesium sulfate heptahydrate",
    "Potassium chloride 74,6 mg": "Potassium chloride 74.6 mg",
}
STORAGE_CONDITION = {
    "Do not store at extreme temperature and humidity protect from direct sunlight": "Do not store at extreme temperature and humidity. Protect from direct sunlight.",
    "keep at room temperature": "Keep at room temperature",
    "Store at a temperature not exceeding 30 degC without opening the outer wrap": "Store at a temperature not exceeding 30 C without opening the outer wrap",
    "Store below 30 C. if not administered immediately, the reconstituted Neomune should be stored in the refrigerator": "Store below 30 C. If not administered immediately, the reconstituted Neomune should be stored in the refrigerator",
    "Store below 30 C protect from light": "Store below 30 C, protect from light",
    "Store below 30 degC, protect from light": "Store below 30 C, protect from light",
}
PRODUCT_NAME = {
    "OTSU - D10": "OTSU-D10",
    "OTSU - D10, 1/5 NS": "OTSU-D10, 1/5 NS",
    "OTSU - D40": "OTSU-D40",
    "OTSU - D5": "OTSU-D5",
    "OTSU - D5, 1/2 NS": "OTSU-D5, 1/2 NS",
    "OTSU - D5 1/4 NS": "OTSU-D5, 1/4 NS",
    "OTSUKA Y - Type Injection Site Disposable Infusion Set": "OTSUKA Y-Type Injection Site Disposable Infusion Set",
    "OTSU - KCL 7,46": "OTSU-KCL 7,46",
    "OTSU - MANITOL 20": "OTSU-MANITOL 20",
    "OTSU - MGSO4 20": "OTSU-MGSO4 20",
    "OTSU - MGSO4 40": "OTSU-MGSO4 40",
    "OTSU - NS": "OTSU-NS",
    "OTSU - RD5": "OTSU-RD5",
    "OTSU - RL": "OTSU-RL",
    "OTSU - RL D5": "OTSU-RL D5",
    "OTSU - RS": "OTSU-RS",
    "OTSU - SALIN 3": "OTSU-SALIN 3",
    "OTSU - WI": "OTSU-WI",
}

# Drug substance source follows the RA manufacturer column (handover decision 22)
REPOINT = {14: "SHAKY", 83: "MERKG", 20: "EVO", 22: "EVO"}  # sharepoint_id: supplier company code
MERGE = {44: 69}  # Glutamic Acid - Evonik SAS into Glutamic Acid - Evonik Rexim, same company
RETIRED_SUPPLIERS = ["SHA", "MER", "EVOSA"]


def clean_text(apps, now):
    Packaging = apps.get_model("regulatory", "Packaging")
    Registration = apps.get_model("regulatory", "Registration")
    Product = apps.get_model("regulatory", "Product")
    for old, new in STRENGTH.items():
        Packaging.objects.filter(strength=old).update(strength=new, uat=now)
    for old, new in STORAGE_CONDITION.items():
        Registration.objects.filter(storage_condition=old).update(storage_condition=new, uat=now)
    for old, new in PRODUCT_NAME.items():
        Product.objects.filter(name=old).update(name=new, uat=now)


def source_label(drug_substance):
    if drug_substance.site_id:
        return drug_substance.site.name
    if drug_substance.supplier_id and drug_substance.supplier.company_id:
        company = drug_substance.supplier.company
        return company.shortname or company.name
    return ""


def fix_drug_substances(apps, now):
    Supplier = apps.get_model("regulatory", "Supplier")
    DrugSubstance = apps.get_model("regulatory", "DrugSubstance")
    PackagingDrugSubstance = apps.get_model("regulatory", "PackagingDrugSubstance")

    for sharepoint_id, code in REPOINT.items():
        supplier = Supplier.objects.filter(company__code=code, deleted=False).first()
        if supplier:
            DrugSubstance.objects.filter(sharepoint_id=sharepoint_id, deleted=False).update(supplier=supplier, site=None, uat=now)

    for old_id, keep_id in MERGE.items():
        old = DrugSubstance.objects.filter(sharepoint_id=old_id, deleted=False).first()
        keep = DrugSubstance.objects.filter(sharepoint_id=keep_id, deleted=False).first()
        if old is None or keep is None:
            continue
        for row in PackagingDrugSubstance.objects.filter(drug_substance=old, deleted=False):
            taken = PackagingDrugSubstance.objects.filter(
                drug_product_manufacturer_id=row.drug_product_manufacturer_id, drug_substance=keep, deleted=False).exists()
            if taken:
                # The same factory already lists the kept one
                row.deleted, row.dat = True, now
                row.save(update_fields=["deleted", "dat"])
            else:
                row.drug_substance, row.name, row.uat = keep, keep.name[:100], now
                row.save(update_fields=["drug_substance", "name", "uat"])
        old.deleted, old.dat = True, now
        old.save(update_fields=["deleted", "dat"])

    # Names follow DrugSubstance.save(), which the seed and the steps above bypass
    for drug_substance in DrugSubstance.objects.filter(deleted=False).select_related("substance", "site", "supplier__company"):
        label = source_label(drug_substance)
        base = drug_substance.substance.name if drug_substance.substance_id else ""
        name = " - ".join(part for part in (base, label) if part)[:255]
        if name != drug_substance.name:
            drug_substance.name, drug_substance.uat = name, now
            drug_substance.save(update_fields=["name", "uat"])
            PackagingDrugSubstance.objects.filter(drug_substance=drug_substance).update(name=name[:100])

    for code in RETIRED_SUPPLIERS:
        for supplier in Supplier.objects.filter(company__code=code, deleted=False):
            if not DrugSubstance.objects.filter(supplier=supplier, deleted=False).exists():
                supplier.deleted, supplier.dat = True, now
                supplier.save(update_fields=["deleted", "dat"])


def forwards(apps, schema_editor):
    now = timezone.now()
    clean_text(apps, now)
    fix_drug_substances(apps, now)


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0016_ra_move_uji_and_split_substances"),
    ]

    operations = [
        # Not reversed; old spellings are not kept
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]