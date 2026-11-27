# Generated for the flat view SharePoint pulls through Power Automate

from django.db import migrations

# One row per RA line: packaging x manufacturer, same shape as the RA excel
CREATE_VIEW = """
CREATE OR REPLACE VIEW regulatory_product_master AS
SELECT
    CASE WHEN dpm.id IS NOT NULL THEN 'dpm-' || dpm.id ELSE 'pack-' || pack.id END AS hiveforest_key,
    GREATEST(pack.uat, pack.cat, reg.uat, reg.cat, prod.uat, prod.cat, dpm.uat, dpm.cat) AS hiveforest_updated,
    prod.name                     AS product_name,
    prod.product_id               AS product_id,
    prod.ra_code                  AS ra_code,
    ptype.name                    AS product_type,
    biz.name                      AS product_group,
    dform.name                    AS dosage_form,
    route.name                    AS route_of_administration,
    ctry.name                     AS country,
    reg.license_no                AS license_no,
    mhcomp.name                   AS ma_holder,
    reg.regulatory_status         AS regulatory_status,
    reg.storage_condition         AS storage_condition,
    reg.approved_indication       AS approved_indication,
    pack.pack_size                AS pack_size,
    pack.strength                 AS strength,
    pack.initial_approval_date    AS initial_approval_date,
    pack.current_approval_date    AS current_approval_date,
    pack.license_validity         AS license_validity,
    pack.shelf_life               AS shelf_life,
    pack.commercial_status        AS commercial_status,
    COALESCE(subs.names, '')      AS drug_substance,
    CASE
        WHEN dpm.id IS NULL THEN ''
        WHEN site.id IS NULL THEN dcomp.name
        ELSE dcomp.name || ' - ' || site.name
    END                           AS drug_product_manufacturer
FROM regulatory_packaging pack
LEFT JOIN regulatory_registration reg   ON reg.id = pack.registration_id AND reg.deleted = false
LEFT JOIN regulatory_product prod       ON prod.id = pack.product_id AND prod.deleted = false
LEFT JOIN regulatory_producttype ptype  ON ptype.id = prod.product_type_id AND ptype.deleted = false
LEFT JOIN humancapital_business biz     ON biz.id = prod.business_id AND biz.deleted = false
LEFT JOIN regulatory_dosageform dform   ON dform.id = prod.dosage_form_id AND dform.deleted = false
LEFT JOIN regulatory_routeofadministration route ON route.id = prod.route_of_administration_id AND route.deleted = false
LEFT JOIN base_country ctry             ON ctry.id = reg.country_id AND ctry.deleted = false
LEFT JOIN regulatory_maholder mh        ON mh.id = reg.ma_holder_id AND mh.deleted = false
LEFT JOIN base_company mhcomp           ON mhcomp.id = mh.company_id
LEFT JOIN LATERAL (
    SELECT string_agg(ds.name, '; ' ORDER BY ds.name) AS names
    FROM regulatory_packagingdrugsubstance link
    JOIN regulatory_drugsubstance ds ON ds.id = link.drug_substance_id AND ds.deleted = false
    WHERE link.packaging_id = pack.id AND link.deleted = false
) subs ON true
LEFT JOIN regulatory_drugproductmanufacturer dpm ON dpm.packaging_id = pack.id AND dpm.deleted = false
LEFT JOIN base_company dcomp            ON dcomp.id = dpm.company_id
LEFT JOIN regulatory_manufacturingsite site ON site.id = dpm.site_id AND site.deleted = false
WHERE pack.deleted = false;
"""

DROP_VIEW = "DROP VIEW IF EXISTS regulatory_product_master;"


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0013_seed_ra_registration_packaging_and_links"),
    ]

    operations = [
        migrations.RunSQL(sql=CREATE_VIEW, reverse_sql=DROP_VIEW),
    ]
