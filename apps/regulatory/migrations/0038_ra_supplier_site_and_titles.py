import django.db.models.deletion
from django.db import migrations, models
from django.utils.text import slugify

# Drug substance site -> company that owns it (RA, Oct/06-2026). A site that is also a
# Drug Product Manufacturer takes that company; the names here must match base Company exactly.
SITE_COMPANY = {
    "Saga": "Otsuka Pharmaceutical Co., Ltd.",
    "Second Tokushima": "Otsuka Pharmaceutical Co., Ltd.",
}

DRUG_SUBSTANCE = """
SELECT 'ds-' || ds.id::text AS hiveforest_key,
    coalesce(ds.name, '') AS title,
    coalesce(sub.name, '') AS substance,
    concat_ws(', ', coalesce(nullif(sc.shortname, ''), sc.name), st.name) AS source,
    coalesce('company-' || sp.company_id::text, '') AS manufacturer_key,
    md5(concat_ws('|', coalesce(ds.name, ''), coalesce(sub.name, ''),
        concat_ws(', ', coalesce(nullif(sc.shortname, ''), sc.name), st.name),
        coalesce('company-' || sp.company_id::text, ''))) AS hiveforest_hash
FROM regulatory_drugsubstance ds
LEFT JOIN regulatory_substance sub ON sub.id = ds.substance_id
LEFT JOIN regulatory_supplier sp ON sp.id = ds.supplier_id
LEFT JOIN base_company sc ON sc.id = sp.company_id
LEFT JOIN regulatory_manufacturingsite st ON st.id = sp.site_id
WHERE ds.deleted = false
"""

# Same columns as 0036; only the title changes to brand - strength - pack size - Product ID
PRODUCT_MASTER = """
WITH substance_list AS (
    SELECT l.product_master_id,
        string_agg('ds-' || ds.id::text, ',' ORDER BY ds.id) AS drug_substance_keys,
        string_agg(ds.name, '; ' ORDER BY ds.name) AS drug_substances
    FROM regulatory_productmasterdrugsubstance l
    JOIN regulatory_drugsubstance ds ON ds.id = l.drug_substance_id AND ds.deleted = false
    WHERE l.deleted = false
    GROUP BY l.product_master_id
),
base AS (
    SELECT 'pm-' || pm.id::text AS hiveforest_key,
        concat_ws(' - ', nullif(pn.name, ''), nullif(st.name, ''), nullif(ps.name, ''), nullif(pr.product_id, '')) AS title,
        coalesce('country-' || pm.country_id::text, '') AS country_key,
        coalesce(c.name, '') AS country,
        coalesce(pr.product_id, '') AS product_code,
        coalesce('producttype-' || pr.product_type_id::text, '') AS product_type_key,
        coalesce('productgroup-' || pr.business_id::text, '') AS product_group_key,
        coalesce('productname-' || pr.product_name_id::text, '') AS product_name_key,
        coalesce(pn.name, pr.name, '') AS product_name,
        coalesce(md5(nullif(st.name, '')), '') AS strength_key,
        coalesce(st.name, '') AS strength,
        coalesce('dosageform-' || pr.dosage_form_id::text, '') AS dosage_form_key,
        coalesce('route-' || pr.route_of_administration_id::text, '') AS route_key,
        coalesce(s.drug_substance_keys, '') AS drug_substance_keys,
        coalesce(s.drug_substances, '') AS drug_substances,
        coalesce(ps.name, '') AS pack_size,
        coalesce(reg.license_no, '') AS license_no,
        coalesce('maholder-' || reg.ma_holder_id::text, '') AS ma_holder_key,
        pm.initial_approval_date,
        pm.current_approval_date,
        pm.license_validity,
        coalesce(md5(nullif(rs.name, '')), '') AS regulatory_status_key,
        coalesce(md5(nullif(sc.name, '')), '') AS storage_condition_key,
        coalesce('site-' || m.site_id::text, 'company-' || m.company_id::text, '') AS manufacturer_key,
        coalesce(reg.approved_indication, '') AS approved_indication,
        coalesce(md5(nullif(sl.name, '')), '') AS shelf_life_key,
        coalesce(md5(nullif(cs.name, '')), '') AS commercial_status_key,
        coalesce(rs.name, '') AS regulatory_status,
        coalesce(sc.name, '') AS storage_condition,
        coalesce(sl.name, '') AS shelf_life,
        coalesce(cs.name, '') AS commercial_status,
        coalesce(pr.ra_code, '') AS ra_code
    FROM regulatory_productmaster pm
    LEFT JOIN regulatory_registration reg ON reg.id = pm.registration_id AND reg.deleted = false
    LEFT JOIN base_country c ON c.id = pm.country_id
    LEFT JOIN regulatory_product pr ON pr.id = pm.product_id
    LEFT JOIN regulatory_productname pn ON pn.id = pr.product_name_id
    LEFT JOIN regulatory_productmanufacturer m ON m.id = pm.drug_product_manufacturer_id AND m.deleted = false
    LEFT JOIN substance_list s ON s.product_master_id = pm.id
    LEFT JOIN regulatory_strength st ON st.id = pm.strength_id
    LEFT JOIN regulatory_packsize ps ON ps.id = pm.pack_size_id
    LEFT JOIN regulatory_storagecondition sc ON sc.id = pm.storage_condition_id
    LEFT JOIN regulatory_shelflife sl ON sl.id = pm.shelf_life_id
    LEFT JOIN regulatory_commercialstatus cs ON cs.id = pm.commercial_status_id
    LEFT JOIN regulatory_regulatorystatus rs ON rs.id = reg.regulatory_status_id
    WHERE pm.deleted = false
)
SELECT b.*,
    md5(concat_ws('|', b.title, b.country_key, b.product_code, b.product_type_key, b.product_group_key,
        b.product_name_key, b.strength_key, b.dosage_form_key, b.route_key, b.drug_substance_keys, b.pack_size,
        b.license_no, b.ma_holder_key, coalesce(b.initial_approval_date::text, ''),
        coalesce(b.current_approval_date::text, ''), coalesce(b.license_validity::text, ''),
        b.regulatory_status_key, b.storage_condition_key, b.manufacturer_key, b.approved_indication,
        b.shelf_life_key, b.commercial_status_key, b.ra_code)) AS hiveforest_hash
FROM base b
"""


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


def source_label(supplier):
    if supplier is None:
        return ""
    company = supplier.company
    text = (company.shortname or company.name) if company else ""
    site = supplier.site.name if supplier.site_id else ""
    return f"{text}, {site}" if site else text


def row_label(row):
    product = row.product if row.product_id else None
    brand = product.product_name.name if product is not None and product.product_name_id else ""
    code = (product.product_id or "") if product is not None else ""
    strength = row.strength.name if row.strength_id else ""
    pack_size = row.pack_size.name if row.pack_size_id else ""
    return " - ".join(part for part in (brand, strength, pack_size, code) if part)


def forwards(apps, schema_editor):
    # Checks the new foreign keys now, so drugsubstance.site can be dropped later in this migration
    schema_editor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    Company = apps.get_model("base", "Company")
    Maker = apps.get_model("regulatory", "ProductManufacturer")
    Supplier = apps.get_model("regulatory", "Supplier")
    DrugSubstance = apps.get_model("regulatory", "DrugSubstance")
    ProductMaster = apps.get_model("regulatory", "ProductMaster")

    # Our own factories become suppliers (company + site)
    slugs = SlugMaker(Supplier)
    missing = set()
    for ds in DrugSubstance.objects.filter(site__isnull=False).select_related("site"):
        site = ds.site
        maker = Maker.objects.filter(deleted=False, site=site).select_related("company").first()
        company = maker.company if maker else Company.objects.filter(deleted=False, name__iexact=SITE_COMPANY.get(site.name, "")).first()
        if company is None:
            if not ds.deleted:
                missing.add(site.name)
            continue
        supplier = Supplier.objects.filter(deleted=False, company=company, site=site).first()
        if supplier is None:
            label = f"{company.name}, {site.name}"[:100]
            supplier = Supplier.objects.create(company=company, site=site, name=label, slug=slugs.make(label), status=1)
        DrugSubstance.objects.filter(pk=ds.pk).update(supplier=supplier, site=None)
    if missing:
        raise RuntimeError(f"No company for drug substance site(s) {sorted(missing)}: add them to SITE_COMPANY")

    # Names in the new format: Substance - Company, Site
    names = []
    for ds in DrugSubstance.objects.select_related("substance", "supplier__company", "supplier__site"):
        base = ds.substance.name if ds.substance_id else ""
        source = source_label(ds.supplier if ds.supplier_id else None)
        ds.name = f"{base} - {source}" if source else base
        names.append(ds)
    DrugSubstance.objects.bulk_update(names, ["name"])

    titles = []
    for row in ProductMaster.objects.select_related("product__product_name", "strength", "pack_size"):
        row.name = row_label(row)[:100]
        titles.append(row)
    ProductMaster.objects.bulk_update(titles, ["name"])
    schema_editor.execute("SET CONSTRAINTS ALL DEFERRED")
    print(f"\n  Drug substances renamed: {len(names)}, Product Master titles: {len(titles)}", end="")


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0037_ra_merge_pack_sizes"),
    ]

    # Not reversible: drug substance sites move into suppliers
    operations = [
        migrations.RunSQL(
            sql=["DROP VIEW IF EXISTS regulatory_sp_product_master", "DROP VIEW IF EXISTS regulatory_sp_drug_substance"],
        ),
        migrations.RemoveConstraint(
            model_name="supplier",
            name="ra_supplier_company_active_uniq",
        ),
        migrations.AddField(
            model_name="supplier",
            name="site",
            field=models.ForeignKey(blank=True, default="", null=True, on_delete=django.db.models.deletion.PROTECT, related_name="suppliers", to="regulatory.manufacturingsite", verbose_name="Site"),
        ),
        migrations.AddConstraint(
            model_name="supplier",
            constraint=models.UniqueConstraint(condition=models.Q(("deleted", False)), fields=("company", "site"), name="ra_supplier_company_site_active_uniq"),
        ),
        migrations.AddConstraint(
            model_name="supplier",
            constraint=models.UniqueConstraint(condition=models.Q(("deleted", False), ("site__isnull", True)), fields=("company",), name="ra_supplier_company_active_uniq"),
        ),
        migrations.RunPython(forwards),
        migrations.RemoveField(
            model_name="drugsubstance",
            name="site",
        ),
        migrations.RunSQL(
            sql=[f"CREATE VIEW regulatory_sp_drug_substance AS {DRUG_SUBSTANCE}", f"CREATE VIEW regulatory_sp_product_master AS {PRODUCT_MASTER}"],
        ),
    ]