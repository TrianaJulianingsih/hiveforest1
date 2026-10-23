from collections import defaultdict

from django.db import migrations
from django.utils import timezone
from django.utils.text import slugify


class SlugMaker:
    # Unique slugs per table without one query per row (custom save() does not run here)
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


def maker_label(company, site):
    company_name = company.name if company else ""
    site_name = site.name if site else ""
    return company_name if site_name in ("", company_name) else f"{company_name} - {site_name}"


def row_label(product, pack_size):
    head = (product.product_id or (product.product_name.name if product.product_name_id else "")) if product else ""
    return " - ".join(part for part in (head, pack_size) if part)


def first_filled(*values):
    return next((value for value in values if value), None)


def forwards(apps, schema_editor):
    now = timezone.now()
    Site = apps.get_model("regulatory", "ManufacturingSite")
    DrugSubstance = apps.get_model("regulatory", "DrugSubstance")
    Packaging = apps.get_model("regulatory", "Packaging")
    OldMaker = apps.get_model("regulatory", "DrugProductManufacturer")
    OldLink = apps.get_model("regulatory", "PackagingDrugSubstance")
    Maker = apps.get_model("regulatory", "ProductManufacturer")
    Row = apps.get_model("regulatory", "ProductMaster")
    Link = apps.get_model("regulatory", "ProductMasterDrugSubstance")

    # Sites named after their own company only stood for "no site" (0016, renamed in 0025)
    made_up = [
        site.pk for site in Site.objects.select_related("company")
        if site.company_id and (site.name or "").strip().lower() == (site.company.name or "").strip().lower()
    ]
    OldMaker.objects.filter(site_id__in=made_up).update(site=None, uat=now)

    # One Drug Product Manufacturer per company + site
    old_makers = list(
        OldMaker.objects.filter(deleted=False, packaging__deleted=False)
        .select_related("company", "site")
        .order_by("pk")
    )
    maker_slugs = SlugMaker(Maker)
    makers = {}
    for old in old_makers:
        key = (old.company_id, old.site_id)
        if key not in makers:
            label = maker_label(old.company, old.site)[:100]
            makers[key] = Maker(company_id=old.company_id, site_id=old.site_id, name=label, slug=maker_slugs.make(label), status=1)
    Maker.objects.bulk_create(makers.values())

    # Drug substances as the old SharePoint view read them
    by_maker, by_packaging = defaultdict(dict), defaultdict(dict)
    for link in OldLink.objects.filter(deleted=False, drug_substance__deleted=False).select_related("drug_substance"):
        target = by_maker[link.drug_product_manufacturer_id] if link.drug_product_manufacturer_id else by_packaging[link.packaging_id]
        target[link.drug_substance_id] = link.drug_substance.name

    # One Product Master row per packaging and factory, or one row when the packaging has no factory
    makers_of = defaultdict(list)
    for old in old_makers:
        makers_of[old.packaging_id].append(old)
    row_slugs = SlugMaker(Row)
    rows = []
    packagings = Packaging.objects.filter(deleted=False).select_related("registration", "product__product_name").order_by("pk")
    for packaging in packagings:
        registration = packaging.registration if packaging.registration_id else None
        pack_size = (packaging.pack_size or "").strip()
        for old in makers_of.get(packaging.pk) or [None]:
            label = row_label(packaging.product if packaging.product_id else None, pack_size)[:100]
            row = Row(
                product_id=packaging.product_id,
                country_id=registration.country_id if registration else None,
                pack_size=pack_size,
                strength=(packaging.strength or "").strip(),
                drug_product_manufacturer=makers[(old.company_id, old.site_id)] if old else None,
                registration=registration,
                storage_condition=(registration.storage_condition or "") if registration else "",
                shelf_life=packaging.shelf_life or "",
                commercial_status=packaging.commercial_status or "",
                initial_approval_date=packaging.initial_approval_date,
                current_approval_date=packaging.current_approval_date,
                license_validity=packaging.license_validity,
                description=first_filled(packaging.description, old.description if old else None) or "",
                remark=first_filled(packaging.remark, old.remark if old else None),
                status=packaging.status,
                name=label,
                slug=row_slugs.make(label),
            )
            substances = by_maker[old.pk] if old else by_packaging[packaging.pk]
            rows.append((row, substances))
    Row.objects.bulk_create([row for row, _ in rows])

    link_slugs = SlugMaker(Link)
    Link.objects.bulk_create([
        Link(product_master=row, drug_substance_id=substance_id, name=name[:100], slug=link_slugs.make(name))
        for row, substances in rows
        for substance_id, name in sorted(substances.items(), key=lambda item: item[1])
    ])

    # Made-up sites and the old Uji site are no longer used by anything
    removed = 0
    for pk in made_up + list(Site.objects.filter(name__iexact="Uji").values_list("pk", flat=True)):
        in_use = (
            OldMaker.objects.filter(site_id=pk).exists()
            or Maker.objects.filter(site_id=pk).exists()
            or DrugSubstance.objects.filter(site_id=pk).exists()
        )
        if not in_use:
            Site.objects.filter(pk=pk).delete()
            removed += 1
    print(f"\n  Drug Product Manufacturer: {len(makers)}, Product Master: {len(rows)}, sites removed: {removed}")


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0029_ra_new_design_tables"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]