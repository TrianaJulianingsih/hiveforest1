from django.db import migrations

# Same SQL as ra_sharepoint_views_company_code.sql, tested in DBeaver first.
# 'v2' changes every hash once, so the flow updates existing SharePoint items with the new Code column.
COMPANY = """
SELECT 'company-' || co.id::text AS hiveforest_key,
    CASE WHEN count(*) OVER (PARTITION BY lower(coalesce(co.name, ''))) > 1
         THEN coalesce(co.name, '') || ' (' || coalesce(nullif(co.code, ''), co.id::text) || ')'
         ELSE coalesce(co.name, '') END AS title,
    coalesce(co.code, '') AS code,
    md5(concat_ws('|', 'v2', coalesce(co.code, ''), coalesce(co.name, ''))) AS hiveforest_hash
FROM base_company co
WHERE co.deleted = false
"""

COMPANY_0020 = """
SELECT 'company-' || co.id::text AS hiveforest_key,
    CASE WHEN count(*) OVER (PARTITION BY lower(coalesce(co.name, ''))) > 1
         THEN coalesce(co.name, '') || ' (' || coalesce(nullif(co.code, ''), co.id::text) || ')'
         ELSE coalesce(co.name, '') END AS title,
    md5(coalesce(co.code, '') || '|' || coalesce(co.name, '')) AS hiveforest_hash
FROM base_company co
WHERE co.deleted = false
"""


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0020_ra_sharepoint_views_update"),
    ]

    operations = [
        migrations.RunSQL(
            sql=["DROP VIEW IF EXISTS regulatory_sp_company", f"CREATE VIEW regulatory_sp_company AS {COMPANY}"],
            reverse_sql=["DROP VIEW IF EXISTS regulatory_sp_company", f"CREATE VIEW regulatory_sp_company AS {COMPANY_0020}"],
        ),
    ]