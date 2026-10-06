from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# The first KPI card ("Total Product Sold") was a distinct-product COUNT - the
# same "quantity isn't comparable across products" problem kpi_total_quantity
# had (see 0045). Replaced with YoY Growth %, compared period-to-date on both
# sides (not full-year-so-far vs a complete prior year) so an in-progress year
# isn't unfairly compared against a finished one.
#
# The third card ("Total Gross Value") was an all-time cumulative sum (2019 to
# now) that doesn't change often enough to be actionable day-to-day. Replaced
# with Average Net Value per Product, which stays informative regardless of
# how the product mix shifts. kpi_total_products and kpi_total_gross_value are
# left in place (unused, but harmless) rather than deleted.
MODULE_CODE = "hospital_sales_dashboard"
KEYS = {
    "kpi_yoy_growth": ("YoY Growth (period-to-date)", "Pertumbuhan YoY (hingga tanggal ini)"),
    "kpi_avg_value_per_product": ("Avg. Net Value per Product", "Rata-rata Nilai Bersih per Produk"),
}


def add_translations(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module, _ = TranslationModule.objects.get_or_create(
        code=MODULE_CODE, defaults={"name": "Hospital - Sales Dashboard"}
    )
    for key, (default_value, id_value) in KEYS.items():
        translation_key, _ = TranslationKey.objects.get_or_create(
            module=module, key=key, defaults={"name": key, "default_value": default_value},
        )
        Translation.objects.get_or_create(
            translation_key=translation_key, language="id",
            defaults={"value": id_value, "name": f"{key}_id"},
        )
    clear_translation_cache(MODULE_CODE)


def remove_translations(apps, schema_editor):
    TranslationKey = apps.get_model("base", "TranslationKey")
    TranslationKey.objects.filter(module__code=MODULE_CODE, key__in=KEYS.keys()).delete()
    clear_translation_cache(MODULE_CODE)


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0045_replace_hospital_sales_quantity_kpi_with_discount"),
    ]

    operations = [
        migrations.RunPython(add_translations, remove_translations),
    ]
