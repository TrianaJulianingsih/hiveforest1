from django.db import migrations

# Same SQL as tested in DBeaver. Same columns as the 0027 views, so the flows keep their mapping;
# only the keys change: Product Master rows are pm-<id>, manufacturers site-<id> or company-<id>.
MANUFACTURER = """
SELECT coalesce('site-' || m.site_id::text, 'company-' || m.company_id::text) AS hiveforest_key,
    coalesce(m.name, '') AS title,
    coalesce('company-' || m.company_id::text, '') AS company_key,
    coalesce(co.name, '') AS company,
    coalesce(s.name, '') AS site,
    md5(concat_ws('|', coalesce(co.name, ''), coalesce(s.name, ''), coalesce(m.company_id::text, ''))) AS hiveforest_hash
FROM regulatory_productmanufacturer m
LEFT JOIN base_company co ON co.id = m.company_id
LEFT JOIN regulatory_manufacturingsite s ON s.id = m.site_id
WHERE m.deleted = false
"""

STRENGTH = """
SELECT md5(v.item) AS hiveforest_key,
    v.item AS title,
    md5(v.item) AS hiveforest_hash
FROM (
    SELECT DISTINCT x.strength AS item
    FROM regulatory_productmaster x
    WHERE x.deleted = false AND coalesce(x.strength, '') <> ''
) v
"""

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
        coalesce(pm.name, '') AS title,
        coalesce('country-' || pm.country_id::text, '') AS country_key,
        coalesce(c.name, '') AS country,
        coalesce(pr.product_id, '') AS product_code,
        coalesce('producttype-' || pr.product_type_id::text, '') AS product_type_key,
        coalesce('productgroup-' || pr.business_id::text, '') AS product_group_key,
        coalesce('productname-' || pr.product_name_id::text, '') AS product_name_key,
        coalesce(pn.name, pr.name, '') AS product_name,
        coalesce(md5(nullif(pm.strength, '')), '') AS strength_key,
        coalesce(pm.strength, '') AS strength,
        coalesce('dosageform-' || pr.dosage_form_id::text, '') AS dosage_form_key,
        coalesce('route-' || pr.route_of_administration_id::text, '') AS route_key,
        coalesce(s.drug_substance_keys, '') AS drug_substance_keys,
        coalesce(s.drug_substances, '') AS drug_substances,
        coalesce(pm.pack_size, '') AS pack_size,
        coalesce(reg.license_no, '') AS license_no,
        coalesce('maholder-' || reg.ma_holder_id::text, '') AS ma_holder_key,
        pm.initial_approval_date,
        pm.current_approval_date,
        pm.license_validity,
        coalesce(md5(nullif(reg.regulatory_status, '')), '') AS regulatory_status_key,
        coalesce(md5(nullif(pm.storage_condition, '')), '') AS storage_condition_key,
        coalesce('site-' || m.site_id::text, 'company-' || m.company_id::text, '') AS manufacturer_key,
        coalesce(reg.approved_indication, '') AS approved_indication,
        coalesce(md5(nullif(pm.shelf_life, '')), '') AS shelf_life_key,
        coalesce(md5(nullif(pm.commercial_status, '')), '') AS commercial_status_key,
        coalesce(reg.regulatory_status, '') AS regulatory_status,
        coalesce(pm.storage_condition, '') AS storage_condition,
        coalesce(pm.shelf_life, '') AS shelf_life,
        coalesce(pm.commercial_status, '') AS commercial_status,
        coalesce(pr.ra_code, '') AS ra_code
    FROM regulatory_productmaster pm
    LEFT JOIN regulatory_registration reg ON reg.id = pm.registration_id AND reg.deleted = false
    LEFT JOIN base_country c ON c.id = pm.country_id
    LEFT JOIN regulatory_product pr ON pr.id = pm.product_id
    LEFT JOIN regulatory_productname pn ON pn.id = pr.product_name_id
    LEFT JOIN regulatory_productmanufacturer m ON m.id = pm.drug_product_manufacturer_id AND m.deleted = false
    LEFT JOIN substance_list s ON s.product_master_id = pm.id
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

NEW_VIEWS = [
    ("regulatory_sp_manufacturer", MANUFACTURER),
    ("regulatory_sp_strength", STRENGTH),
    ("regulatory_sp_product_master", PRODUCT_MASTER),
]

# Product Master uses Choice columns for these four, their lists and flows are removed
DROPPED_VIEWS = [
    "regulatory_sp_regulatory_status",
    "regulatory_sp_storage_condition",
    "regulatory_sp_shelf_life",
    "regulatory_sp_commercial_status",
]


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0032_ra_product_names_from_rows"),
    ]

    operations = [
        migrations.RunSQL(
            sql=[f"DROP VIEW IF EXISTS {name}" for name, _ in NEW_VIEWS]
            + [f"DROP VIEW IF EXISTS {name}" for name in DROPPED_VIEWS]
            + [f"CREATE VIEW {name} AS {body}" for name, body in NEW_VIEWS],
            reverse_sql=[f"DROP VIEW IF EXISTS {name}" for name, _ in NEW_VIEWS],
        ),
    ]