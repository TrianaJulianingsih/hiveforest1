from django.db import migrations

# Same SQL as ra_sharepoint_views_product_group.sql, tested in DBeaver first.
# Every business is listed, like HF Country and HF Company.
PRODUCT_GROUP = """
SELECT 'productgroup-' || b.id::text AS hiveforest_key,
    coalesce(b.name, '') AS title,
    md5(coalesce(b.name, '')) AS hiveforest_hash
FROM humancapital_business b
WHERE b.deleted = false
"""

PRODUCT_GROUP_0019 = """
SELECT 'productgroup-' || b.id::text AS hiveforest_key,
    coalesce(b.name, '') AS title,
    md5(coalesce(b.name, '')) AS hiveforest_hash
FROM humancapital_business b
WHERE b.id IN (
    SELECT pr.business_id FROM regulatory_product pr
    WHERE pr.deleted = false AND pr.business_id IS NOT NULL
)
"""


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0021_ra_company_code"),
    ]

    operations = [
        migrations.RunSQL(
            sql=["DROP VIEW IF EXISTS regulatory_sp_product_group", f"CREATE VIEW regulatory_sp_product_group AS {PRODUCT_GROUP}"],
            reverse_sql=["DROP VIEW IF EXISTS regulatory_sp_product_group", f"CREATE VIEW regulatory_sp_product_group AS {PRODUCT_GROUP_0019}"],
        ),
    ]