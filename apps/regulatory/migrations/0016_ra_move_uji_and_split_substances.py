from django.db import migrations
from django.utils import timezone
from django.utils.text import slugify

UJI_CODE = "UJI"
UJI_NAME = "Uji Pharmaceutical Co., Ltd."
UJI_SHORTNAME = "Uji"
UJI_SHAREPOINT_ID = 34


def unique_slug(model, text):
    base = slugify(text) or "item"
    slug, counter = base, 1
    while model.objects.filter(slug=slug).exists():
        slug = f"{base}-{counter}"
        counter += 1
    return slug


def move_uji_to_supplier(apps, now):
    Company = apps.get_model("base", "Company")
    Supplier = apps.get_model("regulatory", "Supplier")
    Site = apps.get_model("regulatory", "ManufacturingSite")
    DrugSubstance = apps.get_model("regulatory", "DrugSubstance")
    Manufacturer = apps.get_model("regulatory", "DrugProductManufacturer")

    drug_substance = DrugSubstance.objects.filter(sharepoint_id=UJI_SHAREPOINT_ID, deleted=False).first()
    if drug_substance is None or not drug_substance.site_id:
        return
    company = Company.objects.filter(code=UJI_CODE).first()
    if company is None:
        company = Company.objects.create(code=UJI_CODE, name=UJI_NAME, shortname=UJI_SHORTNAME, initial="", slug=unique_slug(Company, UJI_SHORTNAME))
    supplier = Supplier.objects.filter(company=company, deleted=False).first()
    if supplier is None:
        supplier = Supplier.objects.create(company=company, name=company.name, slug=unique_slug(Supplier, UJI_SHORTNAME))

    old_site_id = drug_substance.site_id
    # Same row is updated: sharepoint_id is unique and the name stays "Potassium chloride - Uji"
    drug_substance.site = None
    drug_substance.supplier = supplier
    drug_substance.uat = now
    drug_substance.save(update_fields=["site", "supplier", "uat"])

    in_use = (DrugSubstance.objects.filter(site_id=old_site_id, deleted=False).exists()
              or Manufacturer.objects.filter(site_id=old_site_id, deleted=False).exists())
    if not in_use:
        # nondeleted_objects reads dat, so both flags are set
        Site.objects.filter(pk=old_site_id).update(deleted=True, dat=now)


def give_sites_to_manufacturers(apps, now):
    Company = apps.get_model("base", "Company")
    Site = apps.get_model("regulatory", "ManufacturingSite")
    Manufacturer = apps.get_model("regulatory", "DrugProductManufacturer")

    company_ids = set(Manufacturer.objects.filter(site__isnull=True, deleted=False).values_list("company_id", flat=True))
    for company in Company.objects.filter(pk__in=company_ids).order_by("pk"):
        site = Site.objects.filter(company=company, name="", deleted=False).first()
        if site is None:
            site = Site.objects.create(company=company, name="", code=company.code or "", slug=unique_slug(Site, company.name), drug_product_site=True)
        Manufacturer.objects.filter(company=company, site__isnull=True, deleted=False).update(site=site, uat=now)

    used = set(Manufacturer.objects.filter(site__isnull=False, deleted=False).values_list("site_id", flat=True))
    Site.objects.filter(pk__in=used).update(drug_product_site=True)


def split_substances_per_manufacturer(apps, now):
    Manufacturer = apps.get_model("regulatory", "DrugProductManufacturer")
    PackagingDrugSubstance = apps.get_model("regulatory", "PackagingDrugSubstance")

    rows = PackagingDrugSubstance.objects.filter(drug_product_manufacturer__isnull=True, deleted=False).order_by("pk")
    for row in rows:
        makers = list(Manufacturer.objects.filter(packaging_id=row.packaging_id, deleted=False).order_by("pk"))
        if not makers:
            continue
        row.drug_product_manufacturer = makers[0]
        row.save(update_fields=["drug_product_manufacturer"])
        # Every factory of the packaging starts with the same list; RA can change it per factory
        for maker in makers[1:]:
            PackagingDrugSubstance.objects.create(
                packaging_id=row.packaging_id,
                drug_product_manufacturer=maker,
                drug_substance_id=row.drug_substance_id,
                name=row.name,
                status=row.status,
                slug=unique_slug(PackagingDrugSubstance, f"{row.name} {maker.pk}"),
            )


def forwards(apps, schema_editor):
    now = timezone.now()
    move_uji_to_supplier(apps, now)
    give_sites_to_manufacturers(apps, now)
    split_substances_per_manufacturer(apps, now)


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0015_ra_dpm_site_and_substance"),
    ]

    operations = [
        # Not reversed; never migrate back past 0010, its reverse hard deletes rows
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]