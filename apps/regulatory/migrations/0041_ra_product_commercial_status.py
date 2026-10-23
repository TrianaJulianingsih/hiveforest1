from collections import Counter, defaultdict

import django.db.models.deletion
from django.db import migrations, models

# Same columns as 0038; the commercial status now comes from the product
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


def joined(items, separator):
    return separator.join(sorted(item for item in items if item))


def forwards(apps, schema_editor):
    # Checks foreign keys now, so productmaster.commercial_status can be dropped later in this migration
    schema_editor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    CommercialStatus = apps.get_model("regulatory", "CommercialStatus")
    Product = apps.get_model("regulatory", "Product")
    ProductMaster = apps.get_model("regulatory", "ProductMaster")

    # 1. SCM only has marketed products
    if not CommercialStatus.objects.filter(deleted=False, name__iexact="Marketed").update(uses_scm_item=True):
        print("\n  No 'Marketed' status: tick 'Uses SCM Item' in the Commercial Status menu", end="")
    flagged = set(CommercialStatus.objects.filter(uses_scm_item=True).values_list("pk", flat=True))
    status_names = dict(CommercialStatus.objects.values_list("pk", "name"))

    # 2. Each product takes the status of its rows
    counts = defaultdict(Counter)
    rows = ProductMaster.objects.filter(deleted=False, commercial_status__isnull=False)
    for product_id, status_id in rows.values_list("product_id", "commercial_status_id"):
        counts[product_id][status_id] += 1
    mixed = []
    for product_id, statuses in counts.items():
        # Rows that disagree: a status with an SCM item wins, then the most used one
        status_id = max(statuses, key=lambda pk: (pk in flagged, statuses[pk], -pk))
        Product.objects.filter(pk=product_id).update(commercial_status_id=status_id)
        if len(statuses) > 1:
            mixed.append((product_id, status_names[status_id], sorted(status_names[pk] for pk in statuses)))

    # 3. Names in the new format; a name RA typed stays
    data = Product.objects.filter(deleted=False).values_list(
        "pk", "name", "auto_name", "product_name__name", "dosage_form__name", "route_of_administration__name",
        "product_id", "product_masters__deleted", "product_masters__strength__name", "product_masters__country__name",
    )
    current, details = {}, {}
    for pk, name, auto_name, brand, form, route, code, row_deleted, strength, country in data:
        current[pk] = (name, auto_name)
        values = details.setdefault(pk, ([brand, form, route], set(), set(), code))
        if row_deleted is False:
            values[1].add(strength or "")
            values[2].add(country or "")
    automatic = {
        pk: " - ".join(part for part in (*base, joined(strengths, " / "), joined(countries, " / "), code) if part)
        for pk, (base, strengths, countries, code) in details.items()
    }
    used = Counter(name.lower() for name in automatic.values())
    automatic = {pk: (f"{name} - #{pk}" if used[name.lower()] > 1 else name)[:255] for pk, name in automatic.items()}
    typed = {pk for pk, (name, auto_name) in current.items() if name != auto_name and name != f"{auto_name} - #{pk}"[:255]}
    final = {pk: current[pk][0] if pk in typed else automatic[pk] for pk in automatic}
    used = Counter(name.lower() for name in final.values())
    changed = []
    for pk, name in final.items():
        if used[name.lower()] > 1 and name == automatic[pk]:
            name = f"{name} - #{pk}"[:255]
        if (name, automatic[pk]) != current[pk]:
            changed.append(Product(pk=pk, name=name, auto_name=automatic[pk]))
    Product.objects.bulk_update(changed, ["name", "auto_name"])
    schema_editor.execute("SET CONSTRAINTS ALL DEFERRED")

    names = dict(Product.objects.values_list("pk", "name"))
    print(f"\n  Products given a commercial status: {len(counts)}, renamed: {len(changed)}", end="")
    for product_id, chosen, statuses in mixed:
        print(f"\n  Mixed status {' / '.join(statuses)} -> {chosen}: {names[product_id]}", end="")
    for pk in sorted(typed):
        print(f"\n  Name typed by RA kept: {names[pk]}", end="")


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0040_ra_supplier_country"),
    ]

    # Not reversible: the commercial status moves from the rows to the product
    operations = [
        migrations.RunSQL(
            sql=["DROP VIEW IF EXISTS regulatory_sp_product_master"],
        ),
        migrations.AddField(
            model_name="commercialstatus",
            name="uses_scm_item",
            field=models.BooleanField(default=False, verbose_name="Uses SCM Item"),
        ),
        migrations.AddField(
            model_name="product",
            name="commercial_status",
            field=models.ForeignKey(blank=True, default="", null=True, on_delete=django.db.models.deletion.PROTECT, related_name="products", to="regulatory.commercialstatus", verbose_name="Commercial Status"),
        ),
        migrations.RunPython(forwards),
        migrations.RemoveField(
            model_name="productmaster",
            name="commercial_status",
        ),
        migrations.RunSQL(
            sql=[f"CREATE VIEW regulatory_sp_product_master AS {PRODUCT_MASTER}"],
        ),
    ]