import django.db.models.deletion
from django.db import migrations, models

# Country of each supplier, from the Country column of the RA Drug Substance list (Oct/06-2026):
# (company code, site or "") -> ISO code in base Country
SUPPLIER_COUNTRY = {
    ("OP", "Saga"): "JP",
    ("OP", "Second Tokushima"): "JP",
    ("AJICO", ""): "JP",
    ("AJICO", "Kawasaki Plant"): "JP",
    ("AGC", "Kashima Plant"): "JP",
    ("FUJ", ""): "JP",
    ("KYO", ""): "JP",
    ("NIP", ""): "JP",
    ("SANEI", ""): "JP",
    ("TOM", ""): "JP",
    ("UJI", ""): "JP",
    ("UMA", ""): "JP",
    ("ANQ", ""): "CN",
    ("EVO", ""): "CN",
    ("LIAON", ""): "CN",
    ("LUO", ""): "CN",
    ("SHAKY", ""): "CN",
    ("WEI", ""): "CN",
    ("KOP", ""): "KR",
    ("GDM", ""): "ID",
    ("OI", ""): "ID",
    ("TKD", ""): "ID",
    ("UNI", ""): "ID",
    ("CFL", ""): "DE",
    ("DSM", ""): "DE",
    ("KS", ""): "DE",
    ("MERKG", ""): "DE",
    ("SERUM", ""): "DE",
    ("EVORE", ""): "FR",
    ("ROQ", ""): "FR",
    ("VAL", ""): "FR",
    ("AJINO", ""): "US",
    ("ASH", ""): "US",
    ("DANSA", ""): "DK",
    # RA wrote "Netherland" in the address, the country column was empty
    ("PUR", ""): "NL",
}

# View from 0038, kept so this migration can be reversed
OLD_DRUG_SUBSTANCE = """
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

# Same as 0038 plus country_key, matching the HiveforestKey of the HF Country list
DRUG_SUBSTANCE = """
SELECT 'ds-' || ds.id::text AS hiveforest_key,
    coalesce(ds.name, '') AS title,
    coalesce(sub.name, '') AS substance,
    concat_ws(', ', coalesce(nullif(sc.shortname, ''), sc.name), st.name) AS source,
    coalesce('company-' || sp.company_id::text, '') AS manufacturer_key,
    coalesce('country-' || sp.country_id::text, '') AS country_key,
    md5(concat_ws('|', coalesce(ds.name, ''), coalesce(sub.name, ''),
        concat_ws(', ', coalesce(nullif(sc.shortname, ''), sc.name), st.name),
        coalesce('company-' || sp.company_id::text, ''),
        coalesce('country-' || sp.country_id::text, ''))) AS hiveforest_hash
FROM regulatory_drugsubstance ds
LEFT JOIN regulatory_substance sub ON sub.id = ds.substance_id
LEFT JOIN regulatory_supplier sp ON sp.id = ds.supplier_id
LEFT JOIN base_company sc ON sc.id = sp.company_id
LEFT JOIN regulatory_manufacturingsite st ON st.id = sp.site_id
WHERE ds.deleted = false
"""


def forwards(apps, schema_editor):
    Country = apps.get_model("base", "Country")
    Supplier = apps.get_model("regulatory", "Supplier")
    countries = {}
    for code in set(SUPPLIER_COUNTRY.values()):
        country = Country.objects.filter(deleted=False, code__iexact=code).first()
        if country is None:
            raise RuntimeError(f"No base Country with code {code}")
        countries[code] = country
    filled = 0
    # Only empty countries are filled, a value RA already chose stays
    for supplier in Supplier.objects.filter(deleted=False, country__isnull=True).select_related("company", "site"):
        key = (supplier.company.code if supplier.company_id else "", supplier.site.name if supplier.site_id else "")
        if key in SUPPLIER_COUNTRY:
            Supplier.objects.filter(pk=supplier.pk).update(country=countries[SUPPLIER_COUNTRY[key]])
            filled += 1
    print(f"\n  Supplier countries filled: {filled}", end="")


class Migration(migrations.Migration):

    dependencies = [
        ("base", "__latest__"),
        ("regulatory", "0039_ra_company_names_and_suppliers"),
    ]

    operations = [
        migrations.AddField(
            model_name="supplier",
            name="country",
            field=models.ForeignKey(blank=True, default="", null=True, on_delete=django.db.models.deletion.PROTECT, related_name="ra_suppliers", to="base.country", verbose_name="Country"),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
        migrations.RunSQL(
            sql=["DROP VIEW IF EXISTS regulatory_sp_drug_substance", f"CREATE VIEW regulatory_sp_drug_substance AS {DRUG_SUBSTANCE}"],
            reverse_sql=["DROP VIEW IF EXISTS regulatory_sp_drug_substance", f"CREATE VIEW regulatory_sp_drug_substance AS {OLD_DRUG_SUBSTANCE}"],
        ),
    ]