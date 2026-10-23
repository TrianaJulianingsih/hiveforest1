from django.db import migrations

# Same SQL as ra_sharepoint_views_product_master_choice.sql, tested in DBeaver first.
# Text of the 4 status columns (SharePoint Choice, not Lookup) and RA Code; the hash changes once,
# so the flow fills the new columns on existing items.
PRODUCT_MASTER = """
WITH row_list AS (
    SELECT 'dpm-' || d.id::text AS hiveforest_key, d.packaging_id, d.id AS maker_id, d.site_id
    FROM regulatory_drugproductmanufacturer d
    JOIN regulatory_packaging p ON p.id = d.packaging_id AND p.deleted = false
    WHERE d.deleted = false
    UNION ALL
    SELECT 'pack-' || p.id::text, p.id, NULL, NULL
    FROM regulatory_packaging p
    WHERE p.deleted = false
      AND NOT EXISTS (
          SELECT 1 FROM regulatory_drugproductmanufacturer d
          WHERE d.packaging_id = p.id AND d.deleted = false
      )
),
substance_list AS (
    SELECT r.hiveforest_key,
        string_agg('ds-' || ds.id::text, ',' ORDER BY ds.id) AS drug_substance_keys,
        string_agg(ds.name, '; ' ORDER BY ds.name) AS drug_substances
    FROM row_list r
    JOIN regulatory_packagingdrugsubstance pds
      ON pds.deleted = false
     AND ((r.maker_id IS NOT NULL AND pds.drug_product_manufacturer_id = r.maker_id)
       OR (r.maker_id IS NULL AND pds.packaging_id = r.packaging_id AND pds.drug_product_manufacturer_id IS NULL))
    JOIN regulatory_drugsubstance ds ON ds.id = pds.drug_substance_id AND ds.deleted = false
    GROUP BY r.hiveforest_key
),
base AS (
    SELECT r.hiveforest_key,
        coalesce(p.name, '') AS title,
        coalesce('country-' || reg.country_id::text, '') AS country_key,
        coalesce(c.name, '') AS country,
        coalesce(pr.product_id, '') AS product_code,
        coalesce('producttype-' || pr.product_type_id::text, '') AS product_type_key,
        coalesce('productgroup-' || pr.business_id::text, '') AS product_group_key,
        coalesce(md5(nullif(pr.name, '')), '') AS product_name_key,
        coalesce(pr.name, '') AS product_name,
        coalesce(md5(nullif(p.strength, '')), '') AS strength_key,
        coalesce(p.strength, '') AS strength,
        coalesce('dosageform-' || pr.dosage_form_id::text, '') AS dosage_form_key,
        coalesce('route-' || pr.route_of_administration_id::text, '') AS route_key,
        coalesce(s.drug_substance_keys, '') AS drug_substance_keys,
        coalesce(s.drug_substances, '') AS drug_substances,
        coalesce(p.pack_size, '') AS pack_size,
        coalesce(reg.license_no, '') AS license_no,
        coalesce('maholder-' || reg.ma_holder_id::text, '') AS ma_holder_key,
        p.initial_approval_date,
        p.current_approval_date,
        p.license_validity,
        coalesce(md5(nullif(reg.regulatory_status, '')), '') AS regulatory_status_key,
        coalesce(md5(nullif(reg.storage_condition, '')), '') AS storage_condition_key,
        coalesce('site-' || r.site_id::text, '') AS manufacturer_key,
        coalesce(reg.approved_indication, '') AS approved_indication,
        coalesce(md5(nullif(p.shelf_life, '')), '') AS shelf_life_key,
        coalesce(md5(nullif(p.commercial_status, '')), '') AS commercial_status_key,
        coalesce(reg.regulatory_status, '') AS regulatory_status,
        coalesce(reg.storage_condition, '') AS storage_condition,
        coalesce(p.shelf_life, '') AS shelf_life,
        coalesce(p.commercial_status, '') AS commercial_status,
        coalesce(pr.ra_code, '') AS ra_code
    FROM row_list r
    JOIN regulatory_packaging p ON p.id = r.packaging_id
    LEFT JOIN regulatory_registration reg ON reg.id = p.registration_id
    LEFT JOIN base_country c ON c.id = reg.country_id
    LEFT JOIN regulatory_product pr ON pr.id = p.product_id
    LEFT JOIN substance_list s ON s.hiveforest_key = r.hiveforest_key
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

PRODUCT_MASTER_0019 = """
WITH row_list AS (
    SELECT 'dpm-' || d.id::text AS hiveforest_key, d.packaging_id, d.id AS maker_id, d.site_id
    FROM regulatory_drugproductmanufacturer d
    JOIN regulatory_packaging p ON p.id = d.packaging_id AND p.deleted = false
    WHERE d.deleted = false
    UNION ALL
    SELECT 'pack-' || p.id::text, p.id, NULL, NULL
    FROM regulatory_packaging p
    WHERE p.deleted = false
      AND NOT EXISTS (
          SELECT 1 FROM regulatory_drugproductmanufacturer d
          WHERE d.packaging_id = p.id AND d.deleted = false
      )
),
substance_list AS (
    SELECT r.hiveforest_key,
        string_agg('ds-' || ds.id::text, ',' ORDER BY ds.id) AS drug_substance_keys,
        string_agg(ds.name, '; ' ORDER BY ds.name) AS drug_substances
    FROM row_list r
    JOIN regulatory_packagingdrugsubstance pds
      ON pds.deleted = false
     AND ((r.maker_id IS NOT NULL AND pds.drug_product_manufacturer_id = r.maker_id)
       OR (r.maker_id IS NULL AND pds.packaging_id = r.packaging_id AND pds.drug_product_manufacturer_id IS NULL))
    JOIN regulatory_drugsubstance ds ON ds.id = pds.drug_substance_id AND ds.deleted = false
    GROUP BY r.hiveforest_key
),
base AS (
    SELECT r.hiveforest_key,
        coalesce(p.name, '') AS title,
        coalesce('country-' || reg.country_id::text, '') AS country_key,
        coalesce(c.name, '') AS country,
        coalesce(pr.product_id, '') AS product_code,
        coalesce('producttype-' || pr.product_type_id::text, '') AS product_type_key,
        coalesce('productgroup-' || pr.business_id::text, '') AS product_group_key,
        coalesce(md5(nullif(pr.name, '')), '') AS product_name_key,
        coalesce(pr.name, '') AS product_name,
        coalesce(md5(nullif(p.strength, '')), '') AS strength_key,
        coalesce(p.strength, '') AS strength,
        coalesce('dosageform-' || pr.dosage_form_id::text, '') AS dosage_form_key,
        coalesce('route-' || pr.route_of_administration_id::text, '') AS route_key,
        coalesce(s.drug_substance_keys, '') AS drug_substance_keys,
        coalesce(s.drug_substances, '') AS drug_substances,
        coalesce(p.pack_size, '') AS pack_size,
        coalesce(reg.license_no, '') AS license_no,
        coalesce('maholder-' || reg.ma_holder_id::text, '') AS ma_holder_key,
        p.initial_approval_date,
        p.current_approval_date,
        p.license_validity,
        coalesce(md5(nullif(reg.regulatory_status, '')), '') AS regulatory_status_key,
        coalesce(md5(nullif(reg.storage_condition, '')), '') AS storage_condition_key,
        coalesce('site-' || r.site_id::text, '') AS manufacturer_key,
        coalesce(reg.approved_indication, '') AS approved_indication,
        coalesce(md5(nullif(p.shelf_life, '')), '') AS shelf_life_key,
        coalesce(md5(nullif(p.commercial_status, '')), '') AS commercial_status_key
    FROM row_list r
    JOIN regulatory_packaging p ON p.id = r.packaging_id
    LEFT JOIN regulatory_registration reg ON reg.id = p.registration_id
    LEFT JOIN base_country c ON c.id = reg.country_id
    LEFT JOIN regulatory_product pr ON pr.id = p.product_id
    LEFT JOIN substance_list s ON s.hiveforest_key = r.hiveforest_key
)
SELECT b.*,
    md5(concat_ws('|', b.title, b.country_key, b.product_code, b.product_type_key, b.product_group_key,
        b.product_name_key, b.strength_key, b.dosage_form_key, b.route_key, b.drug_substance_keys, b.pack_size,
        b.license_no, b.ma_holder_key, coalesce(b.initial_approval_date::text, ''),
        coalesce(b.current_approval_date::text, ''), coalesce(b.license_validity::text, ''),
        b.regulatory_status_key, b.storage_condition_key, b.manufacturer_key, b.approved_indication,
        b.shelf_life_key, b.commercial_status_key)) AS hiveforest_hash
FROM base b
"""


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0022_ra_product_group_all"),
    ]

    operations = [
        migrations.RunSQL(
            sql=["DROP VIEW IF EXISTS regulatory_sp_product_master", f"CREATE VIEW regulatory_sp_product_master AS {PRODUCT_MASTER}"],
            reverse_sql=["DROP VIEW IF EXISTS regulatory_sp_product_master", f"CREATE VIEW regulatory_sp_product_master AS {PRODUCT_MASTER_0019}"],
        ),
    ]