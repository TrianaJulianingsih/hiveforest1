from django.db import migrations

# Same view as 0027, kept so this migration can be reversed
MANUFACTURER_0027 = """SELECT 'site-' || s.id::text AS hiveforest_key,
    CASE WHEN coalesce(s.name, '') = '' OR s.name = co.name THEN coalesce(co.name, '')
         ELSE coalesce(co.name, '') || ' - ' || s.name END AS title,
    coalesce('company-' || s.company_id::text, '') AS company_key,
    coalesce(co.name, '') AS company,
    coalesce(s.name, '') AS site,
    md5(concat_ws('|', coalesce(co.name, ''), coalesce(s.name, ''), coalesce(s.company_id::text, ''))) AS hiveforest_hash
FROM regulatory_manufacturingsite s
LEFT JOIN base_company co ON co.id = s.company_id
WHERE s.deleted = false AND s.drug_product_site = true
"""


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0027_ra_product_unique_name_and_views"),
    ]

    operations = [
        # This view reads manufacturingsite.drug_product_site, which the next migration removes
        migrations.RunSQL(
            sql=["DROP VIEW IF EXISTS regulatory_sp_manufacturer"],
            reverse_sql=["DROP VIEW IF EXISTS regulatory_sp_manufacturer", f"CREATE VIEW regulatory_sp_manufacturer AS {MANUFACTURER_0027}"],
        ),
    ]