from collections import defaultdict

from django.db import migrations
from django.utils import timezone
from django.utils.text import slugify

# Company data checked by Akram against the RA SharePoint lists (Oct/06-2026)

# code: (correct name, new short name or None to keep the current one)
RENAME = {
    "CFL": ("CFL Chemische Fabrik Lehrte GmbH & Co. KG", None),
    "EVO": ("Evonik Rexim (Nanning) Pharmaceutical Co., Ltd.", "Evonik Nanning"),
    "GDM": ("PT Garam Dua Musim", None),
    "LUO": ("Luoyang Longmen Pharmaceutical Co., Ltd.", None),
    "NIP": ("Nippon Protein Co., Ltd.", None),
    "TKD": ("PT Tudung Karya Daya Inovasi", None),
    "UNI": ("PT Unichemcandi Indonesia", None),
    "WEI": ("Weifang Shengtai Medicine Co., Ltd.", "Weifang"),
}

# Same company entered twice: code to drop -> code to keep
MERGE = {
    "EVOSA": "EVORE",
    "MER": "MERKG",
    "SHA": "SHAKY",
}

# Companies RA uses that base does not have yet: code -> (name, short name)
NEW = {
    "FUJ": ("Fujifilm Wako Pure Chemical Corporation", "Fujifilm Wako"),
    "ASH": ("Ash Stevens LLC", "Ash Stevens"),
    "AGC": ("AGC Inc.", "AGC"),
    "TOM": ("Tomita", "Tomita"),
    "SANEI": ("San-Ei", "San-Ei"),
    "UMA": ("Umai Chemical", "Umai"),
    "DSM": ("DSM Nutritional Products GmbH", "DSM"),
    "LIAON": ("Liaoning Shinsun Pharmaceutical Co., Ltd.", "Liaoning Shinsun"),
    "SERUM": ("Serumwerk Bernburg A.G", "Serumwerk"),
    "ANQ": ("Anqiu Lu'an Pharmaceutical Co., Ltd.", "Anqiu Lu'an"),
}

# Supplier of each drug substance, as in the RA Drug Substance Manufacturer list:
# (substance, current supplier code or "") -> (company code, site or "")
ASSIGN = {
    ("Arginine", ""): ("SHAKY", ""),
    ("Arginine hydrochloride", ""): ("SHAKY", ""),
    ("Brexpiprazole", ""): ("OP", "Saga"),
    ("Busulfan", ""): ("ASH", ""),
    ("Calcium Chloride Dihydrate", ""): ("CFL", ""),
    ("Calcium Chloride Hydrate", ""): ("TOM", ""),
    ("Cilostazol", ""): ("KOP", ""),
    ("Cysteine", ""): ("NIP", ""),
    ("Cysteine Hydrochloride Monohydrate", ""): ("NIP", ""),
    ("Delamanid", ""): ("OP", "Second Tokushima"),
    ("Dextrose/Glucose Anhydrate", ""): ("SANEI", ""),
    ("Dibasic Potassium Phosphate / Dipotassium Phosphate", ""): ("FUJ", ""),
    ("Dibasic Sodium Phosphate Hydrate", ""): ("FUJ", ""),
    ("Glycine", ""): ("EVO", ""),
    ("Histidine", ""): ("SHAKY", ""),
    ("Histidine Hydrochloride Monohydrate", ""): ("SHAKY", ""),
    ("Lysine Acetate", ""): ("EVORE", ""),
    ("Lysine Hydrochloride", ""): ("SHAKY", ""),
    ("Magnesium Sulfate Heptahydrate/Hydrate", ""): ("UMA", ""),
    ("Mannitol", ""): ("ROQ", ""),
    ("Paracetamol", ""): ("ANQ", ""),
    ("Ponatinib Hydrochloride", ""): ("ASH", ""),
    ("Procaterol hydrochloride hydrate", ""): ("OP", "Second Tokushima"),
    ("Rebamipide", ""): ("KOP", ""),
    ("Sodium acetate trihydrate", ""): ("FUJ", ""),
    ("Sodium bicarbonate", ""): ("AGC", "Kashima Plant"),
    ("Sodium Citrate Hydrate", ""): ("FUJ", ""),
    ("Sorbitol", ""): ("ROQ", ""),
    ("Soybean Oil", ""): ("LIAON", ""),
    ("Tetrastarch", ""): ("SERUM", ""),
    ("Thiamine HCl/Chloride HCl", ""): ("DSM", ""),
    ("Threonine", ""): ("SHAKY", ""),
    ("Tyrosine", "AJICO"): ("AJICO", "Kawasaki Plant"),
    ("Urea", ""): ("OP", "Second Tokushima"),
    ("Water for injection", ""): ("OI", ""),
    ("Zinc Sulfate Heptahydrate/Hydrate", ""): ("FUJ", ""),
}


class SlugMaker:
    # Unique slugs without one query per row (custom save() does not run here)
    def __init__(self, model):
        self.used = set(model.objects.exclude(slug__isnull=True).values_list("slug", flat=True))

    def make(self, text):
        base = slugify(text) or "item"
        slug, counter = base, 1
        while slug in self.used:
            slug = f"{base}-{counter}"
            counter += 1
        self.used.add(slug)
        return slug


def short(company):
    return (company.shortname or company.name) if company else ""


def forwards(apps, schema_editor):
    now = timezone.now()
    Company = apps.get_model("base", "Company")
    Site = apps.get_model("regulatory", "ManufacturingSite")
    Supplier = apps.get_model("regulatory", "Supplier")
    DrugSubstance = apps.get_model("regulatory", "DrugSubstance")
    Link = apps.get_model("regulatory", "ProductMasterDrugSubstance")
    MAHolder = apps.get_model("regulatory", "MAHolder")
    Maker = apps.get_model("regulatory", "ProductManufacturer")

    def companies():
        return {company.code: company for company in Company.objects.filter(deleted=False)}

    # 1. New companies; a name that already exists is reused
    company_slugs = SlugMaker(Company)
    by_code = companies()
    for code, (name, short_name) in NEW.items():
        if Company.objects.filter(deleted=False, name__iexact=name).exists():
            continue
        if code in by_code:
            raise RuntimeError(f"Code {code} is already used by '{by_code[code].name}': choose another code in NEW")
        Company.objects.create(code=code, name=name, shortname=short_name, slug=company_slugs.make(name), status=1)

    # 2. Correct names
    by_code = companies()
    for code, (name, short_name) in RENAME.items():
        if code in by_code:
            extra = {"shortname": short_name} if short_name else {}
            Company.objects.filter(pk=by_code[code].pk).update(name=name, uat=now, **extra)

    # 3. Duplicate companies: their suppliers move to the kept company
    by_code = companies()
    for drop_code, keep_code in MERGE.items():
        drop, keep = by_code.get(drop_code), by_code.get(keep_code)
        if drop is None or keep is None:
            continue
        if MAHolder.objects.filter(company=drop, deleted=False).exists() or Maker.objects.filter(company=drop, deleted=False).exists():
            raise RuntimeError(f"{drop_code} is also an MA Holder or Drug Product Manufacturer: merge it by hand first")
        for supplier in Supplier.objects.filter(company=drop):
            target = Supplier.objects.filter(company=keep, site_id=supplier.site_id, deleted=False).first()
            if target is None:
                Supplier.objects.filter(pk=supplier.pk).update(company=keep, uat=now)
            else:
                DrugSubstance.objects.filter(supplier=supplier).update(supplier=target, uat=now)
                Supplier.objects.filter(pk=supplier.pk).update(deleted=True, dat=now)
        Company.objects.filter(pk=drop.pk).update(deleted=True, dat=now)

    # 4. Supplier of each drug substance
    by_code = companies()
    site_slugs, supplier_slugs = SlugMaker(Site), SlugMaker(Supplier)

    def site_named(name):
        if not name:
            return None
        site = Site.objects.filter(deleted=False, name__iexact=name).first()
        return site or Site.objects.create(name=name, slug=site_slugs.make(name), status=1)

    def supplier_for(company, site):
        supplier = Supplier.objects.filter(deleted=False, company=company, site=site).first()
        if supplier is None:
            label = (f"{company.name}, {site.name}" if site else company.name)[:100]
            supplier = Supplier.objects.create(company=company, site=site, name=label, slug=supplier_slugs.make(label), status=1)
        return supplier

    missing, assigned = set(), 0
    for (substance, code), (new_code, new_site) in ASSIGN.items():
        rows = DrugSubstance.objects.filter(deleted=False, substance__name=substance)
        rows = rows.filter(supplier__company__code=code, supplier__site__isnull=True) if code else rows.filter(supplier__isnull=True)
        if not rows.exists():
            continue
        if new_code not in by_code:
            missing.add(new_code)
            continue
        assigned += rows.update(supplier=supplier_for(by_code[new_code], site_named(new_site)), uat=now)
    if missing:
        raise RuntimeError(f"Unknown company code(s) {sorted(missing)} in ASSIGN")

    # 5. One drug substance per substance + supplier; the most used one stays
    groups = defaultdict(list)
    for ds in DrugSubstance.objects.filter(deleted=False, supplier__isnull=False).select_related("substance"):
        # Grouped by substance text: the RA import may hold the same substance twice
        groups[((ds.substance.name if ds.substance_id else "").strip().lower(), ds.supplier_id)].append(ds)
    merged = 0
    for items in groups.values():
        if len(items) < 2:
            continue
        used = {ds.pk: Link.objects.filter(drug_substance=ds, deleted=False).count() for ds in items}
        keep = max(items, key=lambda ds: (used[ds.pk], -ds.pk))
        for ds in items:
            if ds.pk == keep.pk:
                continue
            for link in Link.objects.filter(drug_substance=ds, deleted=False):
                if Link.objects.filter(product_master_id=link.product_master_id, drug_substance=keep, deleted=False).exists():
                    Link.objects.filter(pk=link.pk).update(deleted=True, dat=now)
                else:
                    Link.objects.filter(pk=link.pk).update(drug_substance=keep, uat=now)
            DrugSubstance.objects.filter(pk=ds.pk).update(deleted=True, dat=now)
            merged += 1

    # 6. Names built from company names
    for supplier in Supplier.objects.select_related("company", "site"):
        site = supplier.site.name if supplier.site_id else ""
        name = supplier.company.name if supplier.company_id else ""
        Supplier.objects.filter(pk=supplier.pk).update(name=(f"{name}, {site}" if site else name)[:100])
    for ds in DrugSubstance.objects.select_related("substance", "supplier__company", "supplier__site"):
        supplier = ds.supplier if ds.supplier_id else None
        site = supplier.site.name if supplier and supplier.site_id else ""
        source = f"{short(supplier.company)}, {site}" if site else short(supplier.company if supplier else None)
        base = ds.substance.name if ds.substance_id else ""
        DrugSubstance.objects.filter(pk=ds.pk).update(name=f"{base} - {source}" if source else base)
    for link in Link.objects.select_related("drug_substance"):
        Link.objects.filter(pk=link.pk).update(name=(link.drug_substance.name if link.drug_substance_id else "")[:100])
    for holder in MAHolder.objects.select_related("company"):
        MAHolder.objects.filter(pk=holder.pk).update(name=(holder.company.name if holder.company_id else "")[:100])
    for maker in Maker.objects.select_related("company", "site"):
        company = maker.company.name if maker.company_id else ""
        site = maker.site.name if maker.site_id else ""
        Maker.objects.filter(pk=maker.pk).update(name=(company if site in ("", company) else f"{company} - {site}")[:100])
    print(f"\n  Drug substances given a supplier: {assigned}, merged: {merged}", end="")


class Migration(migrations.Migration):

    dependencies = [
        ("base", "__latest__"),
        ("regulatory", "0038_ra_supplier_site_and_titles"),
    ]

    # Not reversible: companies and drug substances are merged
    operations = [
        migrations.RunPython(forwards),
    ]