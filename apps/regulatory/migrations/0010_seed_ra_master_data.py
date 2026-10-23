# Generated for seeding RA master data: supplier, MA holder, site, drug substance

from django.db import migrations
from django.utils.text import slugify

MA_HOLDERS = [
    "Otsuka Pharmaceutical (H.K.) Ltd.",
    "Otsuka Pharmaceutical Factory Inc.",
    "Otsuka Pharmaceutical India Pvt., Ltd.",
    "PT Otsuka Indonesia",
    "Thai Otsuka Pharmaceutical Co., Ltd.",
]

# (company name, site name)
SITES = [
    ("Otsuka Pharmaceutical Co., Ltd.", "Saga"),
    ("Otsuka Pharmaceutical Co., Ltd.", "Second Tokushima"),
    ("Otsuka Pharmaceutical Co., Ltd.", "Tokushima Factory"),
    ("Otsuka Pharmaceutical Co., Ltd.", "Tokushima Itano Factory"),
    ("Otsuka Pharmaceutical Co., Ltd.", "Tokushima Wajiki Factory"),
    ("Otsuka Pharmaceutical Co., Ltd.", "Uji"),
    ("PT Otsuka Indonesia", "Medical Device"),
    ("PT Otsuka Indonesia", "Non-betalactam Large Volume Injection (Plastic Bottle)"),
    ("PT Otsuka Indonesia", "Non-betalactam Tablet"),
    ("PT Otsuka Indonesia", "Plastic Ampoule Production Unit"),
    ("PT Otsuka Indonesia", "Soft Bag I Production Unit"),
    ("PT Otsuka Indonesia", "Soft Bag II Production Unit"),
    ("PT Otsuka Indonesia", "Special Medical Purpose Diet in Powder for Malnutrition"),
    ("PT Widatra Bhakti", "Pabrik 1 - Line 3"),
    ("PT Widatra Bhakti", "Pabrik 2 - Unit 1"),
    ("PT Widatra Bhakti", "Pabrik 2 - Unit 2"),
]

# (sharepoint id, substance, source: factory site or supplier shortname, empty when unknown)
DRUG_SUBSTANCES = [
    (1, "Aripiprazole", "Saga"),
    (2, "Aripiprazole", "Second Tokushima"),
    (3, "Brexpiprazole", ""),
    (4, "Tolvaptan", "Saga"),
    (5, "Urea", ""),
    (6, "Delamanid", ""),
    (7, "Procaterol hydrochloride hydrate", ""),
    (9, "Tolvaptan", "Second Tokushima"),
    (10, "Aripiprazole monohydrate, sterile", "Valdepharm"),
    (11, "Rebamipide", ""),
    (12, "Cilostazol", ""),
    (13, "Glycine", ""),
    (14, "Alanine", "Shanghai"),
    (15, "Alanine", "Evonik"),
    (16, "Arginine hydrochloride", ""),
    (17, "Isoleucine", "Shanghai Kyowa"),
    (18, "Leucine", "Shanghai Kyowa"),
    (19, "Lysine Hydrochloride", ""),
    (20, "Methionine", "Evonik Rexim"),
    (21, "Phenylalanine", "Shanghai Kyowa"),
    (22, "Serine", "Evonik Rexim"),
    (23, "Threonine", ""),
    (24, "Tryptophan", "Ajinomoto North America"),
    (25, "Valine", "Shanghai Kyowa"),
    (26, "Proline", "Shanghai Kyowa"),
    (27, "Cysteine Hydrochloride Monohydrate", ""),
    (28, "Histidine Hydrochloride Monohydrate", ""),
    (29, "Sodium chloride, pharma grade", "TKDI"),
    (30, "Sodium chloride, pharma grade", "Unichem"),
    (31, "Sodium chloride, pharma grade", "GDM"),
    (32, "Calcium chloride dihydrate", ""),
    (33, "Calcium chloride dihydrate", "CFL"),
    (34, "Potassium chloride", "Uji"),
    (35, "Sodium acetate trihydrate", ""),
    (36, "Sodium chloride", "K+S"),
    (38, "Acetyl Cysteine", "Nippon"),
    (40, "Dextrose monohydrate", "Roquette"),
    (42, "Aspartic Acid", "Evonik"),
    (44, "Glutamic Acid", "Evonik SAS"),
    (45, "Histidine", ""),
    (52, "Tryptophan", "Kyowa"),
    (53, "Tyrosine", "Ajinomoto Co"),
    (55, "Dibasic Potassium Phosphate / Dipotassium Phosphate", ""),
    (56, "Dibasic Sodium Phosphate Hydrate", ""),
    (57, "Sodium Citrate Hydrate", ""),
    (58, "Sodium L-Lactate/Lactate", "Purac"),
    (59, "Calcium Chloride Hydrate", ""),
    (60, "Dextrose/Glucose Anhydrate", ""),
    (61, "Magnesium Sulfate Heptahydrate/Hydrate", ""),
    (62, "Thiamine HCl/Chloride HCl", ""),
    (63, "Zinc Sulfate Heptahydrate/Hydrate", ""),
    (64, "Arginine", ""),
    (65, "Water for injection", ""),
    (66, "Dextrose monohydrate", "weifang"),
    (67, "Mannitol", ""),
    (68, "Lysine Acetate", ""),
    (69, "Glutamic Acid", "Evonik Rexim"),
    (70, "Cysteine", ""),
    (71, "Sodium bicarbonate", ""),
    (72, "Sorbitol", ""),
    (73, "Soybean Oil", ""),
    (74, "Tetrastarch", ""),
    (75, "Paracetamol", ""),
    (77, "Magnesium Chloride Hexahydrate", "Merck KGAA"),
    (78, "Ponatinib Hydrochloride", ""),
    (79, "Busulfan", ""),
    (80, "N/A", ""),
    (81, "Sodium chloride", "Dansk Salt"),
    (82, "Potassium chloride", "K+S"),
    (83, "Calcium Chloride Dihydrate", "Merck"),
    (84, "Sodium Lactate", "Luoyang"),
]

FACTORY_SITES = ["Saga", "Second Tokushima", "Uji"]

# shortname of the drug substance suppliers, as RA writes them
SUPPLIER_SHORTNAMES = [
    "Ajinomoto Co",
    "Ajinomoto North America",
    "CFL",
    "Dansk Salt",
    "Evonik",
    "Evonik Rexim",
    "Evonik SAS",
    "GDM",
    "K+S",
    "Kyowa",
    "Luoyang",
    "Merck",
    "Merck KGAA",
    "Nippon",
    "Purac",
    "Roquette",
    "Shanghai",
    "Shanghai Kyowa",
    "TKDI",
    "Unichem",
    "Valdepharm",
    "weifang",
]


def seed_master_data(apps, schema_editor):
    Company = apps.get_model("base", "Company")
    Supplier = apps.get_model("regulatory", "Supplier")
    MAHolder = apps.get_model("regulatory", "MAHolder")
    Site = apps.get_model("regulatory", "ManufacturingSite")
    Substance = apps.get_model("regulatory", "Substance")
    DrugSubstance = apps.get_model("regulatory", "DrugSubstance")

    # rows left over from the old import have no company yet
    for orphan in Supplier.objects.filter(company__isnull=True, deleted=False):
        company = Company.objects.filter(shortname__iexact=orphan.name, deleted=False).first()
        if company:
            orphan.company = company
            orphan.name = company.name
            orphan.save()

    for shortname in SUPPLIER_SHORTNAMES:
        company = Company.objects.filter(shortname__iexact=shortname, deleted=False).first()
        if not company or Supplier.objects.filter(company=company, deleted=False).exists():
            continue
        Supplier.objects.create(company=company, name=company.name, slug=slugify(shortname))

    for name in MA_HOLDERS:
        company = Company.objects.filter(name__iexact=name, deleted=False).first()
        if company and not MAHolder.objects.filter(company=company, deleted=False).exists():
            MAHolder.objects.create(company=company, name=company.name, slug=slugify(name))

    for company_name, site_name in SITES:
        company = Company.objects.filter(name__iexact=company_name, deleted=False).first()
        if not company:
            continue
        if Site.objects.filter(name__iexact=site_name, company=company, deleted=False).exists():
            continue
        Site.objects.create(company=company, name=site_name, code="", slug=slugify(company_name + " " + site_name))

    for sharepoint_id, substance_name, source in DRUG_SUBSTANCES:
        if DrugSubstance.objects.filter(sharepoint_id=sharepoint_id).exists():
            continue
        substance = Substance.objects.filter(name__iexact=substance_name).first()
        if not substance:
            continue
        site = supplier = None
        if source in FACTORY_SITES:
            site = Site.objects.filter(name__iexact=source, deleted=False).first()
            if not site:
                continue
        elif source:
            supplier = Supplier.objects.filter(company__shortname__iexact=source, deleted=False).first()
            if not supplier:
                continue
        label = f"{substance_name} - {source}" if source else substance_name
        if DrugSubstance.objects.filter(slug=slugify(label)).exists():
            continue
        DrugSubstance.objects.create(name=label, slug=slugify(label), sharepoint_id=sharepoint_id,
                                     substance=substance, supplier=supplier, site=site)


def reverse_seed(apps, schema_editor):
    apps.get_model("regulatory", "DrugSubstance").objects.filter(
        sharepoint_id__in=[d[0] for d in DRUG_SUBSTANCES]).delete()
    apps.get_model("regulatory", "ManufacturingSite").objects.filter(
        name__in=[s[1] for s in SITES]).delete()
    apps.get_model("regulatory", "MAHolder").objects.all().delete()
    apps.get_model("regulatory", "Supplier").objects.filter(
        company__shortname__in=SUPPLIER_SHORTNAMES).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0009_seed_ra_lookup_lists"),
    ]

    operations = [
        migrations.RunPython(seed_master_data, reverse_code=reverse_seed),
    ]
