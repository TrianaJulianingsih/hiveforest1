from collections import Counter, defaultdict

import django.db.models.functions.comparison
from django.db import migrations, models
from django.utils.text import slugify

# Same columns as 0041; the country now comes from the product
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
        coalesce('country-' || pr.country_id::text, '') AS country_key,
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
    LEFT JOIN regulatory_product pr ON pr.id = pm.product_id
    LEFT JOIN base_country c ON c.id = pr.country_id
    LEFT JOIN regulatory_productname pn ON pn.id = pr.product_name_id
    LEFT JOIN regulatory_productmanufacturer m ON m.id = pm.drug_product_manufacturer_id AND m.deleted = false
    LEFT JOIN substance_list s ON s.product_master_id = pm.id
    LEFT JOIN regulatory_strength st ON st.id = pm.strength_id
    LEFT JOIN regulatory_packsize ps ON ps.id = pm.pack_size_id
    LEFT JOIN regulatory_storagecondition sc ON sc.id = pm.storage_condition_id
    LEFT JOIN regulatory_shelflife sl ON sl.id = pm.shelf_life_id
    LEFT JOIN regulatory_commercialstatus cs ON cs.id = pr.commercial_status_id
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


def joined(items, separator):
    return separator.join(sorted(item for item in items if item))


def row_label(row):
    # Same title as ProductMaster._label(): brand - strength - pack size - Product ID
    product = row.product if row.product_id else None
    brand = product.product_name.name if product is not None and product.product_name_id else ""
    code = (product.product_id or "") if product is not None else ""
    strength = row.strength.name if row.strength_id else ""
    pack_size = row.pack_size.name if row.pack_size_id else ""
    return " - ".join(part for part in (brand, strength, pack_size, code) if part)


def forwards(apps, schema_editor):
    # Checks foreign keys now, so productmaster.country can be dropped later in this migration
    schema_editor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    Country = apps.get_model("base", "Country")
    Product = apps.get_model("regulatory", "Product")
    ProductMaster = apps.get_model("regulatory", "ProductMaster")
    country_names = dict(Country.objects.values_list("pk", "name"))

    # 1. A product with rows in more than one country becomes one product per country
    counts = defaultdict(Counter)
    for product_id, country_id in ProductMaster.objects.filter(deleted=False, country__isnull=False).values_list("product_id", "country_id"):
        counts[product_id][country_id] += 1
    slugs = SlugMaker(Product)
    moved, report = [], []
    for product_id, found in counts.items():
        product = Product.objects.get(pk=product_id)
        # Most rows stay, a tie goes by country name; a country already chosen is kept
        keep = product.country_id if product.country_id in found else sorted(found, key=lambda pk: (-found[pk], country_names.get(pk, "")))[0]
        if product.country_id != keep:
            Product.objects.filter(pk=product.pk).update(country_id=keep)
        for country_id in sorted(set(found) - {keep}, key=lambda pk: country_names.get(pk, "")):
            copy = Product.objects.create(
                product_name_id=product.product_name_id,
                business_id=product.business_id,
                product_type_id=product.product_type_id,
                dosage_form_id=product.dosage_form_id,
                route_of_administration_id=product.route_of_administration_id,
                commercial_status_id=product.commercial_status_id,
                manufacturing_item_id=None,
                country_id=country_id,
                description=product.description,
                remark=product.remark,
                status=product.status,
                slug=slugs.make(f"{product.slug or product.name}-{country_names.get(country_id, '')}"),
            )
            rows = ProductMaster.objects.filter(product_id=product.pk, country_id=country_id)
            moved += list(rows.values_list("pk", flat=True))
            rows.update(product_id=copy.pk)
            report.append(f"{product.name}: stays {country_names.get(keep)}, new product for {country_names.get(country_id)}")

    # 2. Product names: country from the product only; a name RA typed stays
    data = Product.objects.filter(deleted=False).values_list(
        "pk", "name", "auto_name", "product_name__name", "dosage_form__name", "route_of_administration__name",
        "product_id", "country__name", "product_masters__deleted", "product_masters__strength__name",
    )
    current, details = {}, {}
    for pk, name, auto_name, brand, form, route, code, country, row_deleted, strength in data:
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
    typed = {pk for pk, (name, auto_name) in current.items() if name and name != auto_name and name != f"{auto_name} - #{pk}"[:255]}
    final = {pk: current[pk][0] if pk in typed else automatic[pk] for pk in automatic}
    used = Counter(name.lower() for name in final.values())
    changed = []
    for pk, name in final.items():
        if used[name.lower()] > 1 and name == automatic[pk]:
            name = f"{name} - #{pk}"[:255]
        if (name, automatic[pk]) != current[pk]:
            changed.append(Product(pk=pk, name=name, auto_name=automatic[pk]))
    Product.objects.bulk_update(changed, ["name", "auto_name"])

    # 3. Rows that changed product get the title of their new product
    titles = []
    for row in ProductMaster.objects.filter(pk__in=moved).select_related("product__product_name", "strength", "pack_size"):
        row.name = row_label(row)[:100]
        titles.append(row)
    ProductMaster.objects.bulk_update(titles, ["name"])
    schema_editor.execute("SET CONSTRAINTS ALL DEFERRED")
    print(f"\n  Products split: {len(report)}, rows moved: {len(moved)}", end="")
    for line in report:
        print(f"\n  {line}", end="")


class Migration(migrations.Migration):

    dependencies = [
        ("base", "__latest__"),
        ("regulatory", "0044_ra_product_country"),
    ]

    # Not reversible: the row country is folded into the product
    operations = [
        migrations.RunSQL(
            sql=["DROP VIEW IF EXISTS regulatory_sp_product_master"],
        ),
        migrations.RunPython(forwards),
        migrations.RemoveConstraint(
            model_name="productmaster",
            name="ra_productmaster_key_active_uniq",
        ),
        migrations.RemoveField(
            model_name="productmaster",
            name="country",
        ),
        migrations.AddConstraint(
            model_name="productmaster",
            constraint=models.UniqueConstraint(models.F("product"), models.F("pack_size"), django.db.models.functions.comparison.Coalesce("strength", models.Value(0), output_field=models.BigIntegerField()), django.db.models.functions.comparison.Coalesce("drug_product_manufacturer", models.Value(0), output_field=models.BigIntegerField()), condition=models.Q(("deleted", False)), name="ra_productmaster_key_active_uniq"),
        ),
        migrations.RunSQL(
            sql=[f"CREATE VIEW regulatory_sp_product_master AS {PRODUCT_MASTER}"],
        ),
    ]