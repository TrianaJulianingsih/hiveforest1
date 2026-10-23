from django.db import migrations

# Same SQL as ra_sharepoint_views_0020.sql, tested in DBeaver first. Views only, no new table:
# HF Country reads every country in base_country, HF Company every company in base_company.
VIEWS = [
    ("regulatory_sp_country", """
SELECT 'country-' || c.id::text AS hiveforest_key,
    coalesce(c.name, '') AS title,
    md5(coalesce(c.name, '')) AS hiveforest_hash
FROM base_country c
WHERE c.deleted = false
"""),
    ("regulatory_sp_company", """
SELECT 'company-' || co.id::text AS hiveforest_key,
    CASE WHEN count(*) OVER (PARTITION BY lower(coalesce(co.name, ''))) > 1
         THEN coalesce(co.name, '') || ' (' || coalesce(nullif(co.code, ''), co.id::text) || ')'
         ELSE coalesce(co.name, '') END AS title,
    md5(coalesce(co.code, '') || '|' || coalesce(co.name, '')) AS hiveforest_hash
FROM base_company co
WHERE co.deleted = false
"""),
]

OLD_COUNTRY = """
SELECT 'country-' || c.id::text AS hiveforest_key,
    coalesce(c.name, '') AS title,
    md5(coalesce(c.name, '')) AS hiveforest_hash
FROM base_country c
WHERE c.id IN (
    SELECT reg.country_id FROM regulatory_registration reg
    WHERE reg.deleted = false AND reg.country_id IS NOT NULL
)
"""


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0019_ra_sharepoint_views"),
    ]

    operations = [
        migrations.RunSQL(
            sql=[f"DROP VIEW IF EXISTS {name}" for name, _ in VIEWS]
            + [f"CREATE VIEW {name} AS {body}" for name, body in VIEWS],
            reverse_sql=[
                "DROP VIEW IF EXISTS regulatory_sp_company",
                "DROP VIEW IF EXISTS regulatory_sp_country",
                f"CREATE VIEW regulatory_sp_country AS {OLD_COUNTRY}",
            ],
        ),
    ]