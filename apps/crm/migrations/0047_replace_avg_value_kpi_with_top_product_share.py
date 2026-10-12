from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# "Avg. Net Value per Product" (0046) was still a cross-product average, which
# gets skewed by whatever the current product mix happens to be and doesn't
# say whether that's good or bad. Replaced with Top Product Share (the
# top-selling product's net value as a % of total net value) - a single,
# well-defined concentration signal that doesn't depend on averaging across
# products with very different price points. kpi_avg_value_per_product is
# left in place (unused, but harmless) rather than deleted.
MODULE_CODE = "hospital_sales_dashboard"
KEY = "kpi_top_product_share"
DEFAULT_VALUE = "Top Product Share"
ID_VALUE = "Pangsa Produk Teratas"


def add_translation(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module, _ = TranslationModule.objects.get_or_create(
        code=MODULE_CODE, defaults={"name": "Hospital - Sales Dashboard"}
    )
    translation_key, _ = TranslationKey.objects.get_or_create(
        module=module, key=KEY, defaults={"name": KEY, "default_value": DEFAULT_VALUE},
    )
    Translation.objects.get_or_create(
        translation_key=translation_key, language="id",
        defaults={"value": ID_VALUE, "name": f"{KEY}_id"},
    )
    clear_translation_cache(MODULE_CODE)


def remove_translation(apps, schema_editor):
    TranslationKey = apps.get_model("base", "TranslationKey")
    TranslationKey.objects.filter(module__code=MODULE_CODE, key=KEY).delete()
    clear_translation_cache(MODULE_CODE)


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0046_replace_gross_value_kpi_with_yoy_and_avg_value"),
    ]

    operations = [
        migrations.RunPython(add_translation, remove_translation),
    ]
