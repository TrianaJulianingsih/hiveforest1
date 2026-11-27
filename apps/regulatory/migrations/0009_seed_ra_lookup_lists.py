# Generated for seeding the RA lookup lists

from django.db import migrations
from django.utils.text import slugify

PRODUCT_TYPES = [
    "Enteral Nutrition",
    "Infusion",
    "Injection",
    "Medical Device",
    "Parenteral Nutrition",
    "Therapeutic Drug",
]

DOSAGE_FORMS = [
    "Blue (Tube 10 cm)",
    "Capsule",
    "Extended release injectable suspension",
    "Film Coated Tablet",
    "Film-Coated Tablet",
    "Film-coated tablet",
    "Infusion",
    "Inhalation Solution",
    "Injection",
    "Irrigation",
    "OB-1 / 18 G x 1 1/2",
    "OI-24 / 21G x 1 1/2 / 15 drops/ml",
    "OI-34 / 21 G x 1 1/2 / 60 Drops /ml",
    "OI-44 / 21 G x 1 1/2",
    "OI-64 / 21 G x 1 1/2",
    "Oral Powder for Drink",
    "Oral Solution",
    "Orally Disintegrating Tablet",
    "Processed food for medicinal purposes",
    "Sustained-release capsule",
    "T-Valve / 2000 mL",
    "Tablet",
    "VENTED WING SPIKE AND Y-INJECTION SET : 20 DROPS/ML",
    "Vented Wing Spike And Y-Injection Set ; 20 drops/ml",
]

ROUTES = [
    "Inhalation",
    "Injection",
    "Intramuscular Injection",
    "Intravenous",
    "Irrigation",
    "Oral",
]

SUBSTANCES = [
    "Acetyl Cysteine",
    "Alanine",
    "Arginine",
    "Arginine hydrochloride",
    "Aripiprazole",
    "Aripiprazole monohydrate, sterile",
    "Aspartic Acid",
    "Brexpiprazole",
    "Busulfan",
    "Calcium Chloride Dihydrate",
    "Calcium Chloride Hydrate",
    "Cilostazol",
    "Cysteine",
    "Cysteine Hydrochloride Monohydrate",
    "Delamanid",
    "Dextrose monohydrate",
    "Dextrose/Glucose Anhydrate",
    "Dibasic Potassium Phosphate / Dipotassium Phosphate",
    "Dibasic Sodium Phosphate Hydrate",
    "Glutamic Acid",
    "Glycine",
    "Histidine",
    "Histidine Hydrochloride Monohydrate",
    "Isoleucine",
    "Leucine",
    "Lysine Acetate",
    "Lysine Hydrochloride",
    "Magnesium Chloride Hexahydrate",
    "Magnesium Sulfate Heptahydrate/Hydrate",
    "Mannitol",
    "Methionine",
    "N/A",
    "Paracetamol",
    "Phenylalanine",
    "Ponatinib Hydrochloride",
    "Potassium chloride",
    "Procaterol hydrochloride hydrate",
    "Proline",
    "Rebamipide",
    "Serine",
    "Sodium Citrate Hydrate",
    "Sodium L-Lactate/Lactate",
    "Sodium Lactate",
    "Sodium acetate trihydrate",
    "Sodium bicarbonate",
    "Sodium chloride",
    "Sodium chloride, pharma grade",
    "Sorbitol",
    "Soybean Oil",
    "Tetrastarch",
    "Thiamine HCl/Chloride HCl",
    "Threonine",
    "Tolvaptan",
    "Tryptophan",
    "Tyrosine",
    "Urea",
    "Valine",
    "Water for injection",
    "Zinc Sulfate Heptahydrate/Hydrate",
]

LOOKUPS = [
    ("ProductType", PRODUCT_TYPES),
    ("DosageForm", DOSAGE_FORMS),
    ("RouteOfAdministration", ROUTES),
    ("Substance", SUBSTANCES),
]


def seed_lookups(apps, schema_editor):
    for model_name, values in LOOKUPS:
        Model = apps.get_model("regulatory", model_name)
        for value in values:
            slug = slugify(value)
            # spelling variants collapse into one row because they share a slug
            if Model.objects.filter(name__iexact=value).exists() or Model.objects.filter(slug=slug).exists():
                continue
            Model.objects.create(name=value, slug=slug, code="")


def reverse_seed(apps, schema_editor):
    for model_name, values in LOOKUPS:
        Model = apps.get_model("regulatory", model_name)
        Model.objects.filter(name__in=values).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0008_seed_ra_supplier_companies"),
    ]

    operations = [
        migrations.RunPython(seed_lookups, reverse_code=reverse_seed),
    ]
