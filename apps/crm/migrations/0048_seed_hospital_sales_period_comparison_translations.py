from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# Translations for the product table's new Year/Month/YTD-MTD period-comparison
# format (Current vs Previous period, per metric) - mirrors the seeding pattern
# used everywhere else on this page (see 0039_seed_hospital_sales_dashboard_translations.py).
MODULE_CODE = "hospital_sales_dashboard"
KEYS = {
    "label_year": ("Year", "Tahun"),
    "label_month": ("Month", "Bulan"),
    "label_ytd": ("YTD", "YTD"),
    "label_mtd": ("MTD", "MTD"),
    "label_current": ("Current", "Saat Ini"),
    "label_previous": ("Previous", "Sebelumnya"),
    "label_growth_short": ("% Gro", "% Growth"),
    "col_sub_product": ("SUB PRODUCT", "SUB PRODUK"),
    "col_discount_value": ("DISCOUNT VALUE", "NILAI DISKON"),
    "col_hjp_value": ("HJP VALUE", "NILAI HJP"),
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
        ("crm", "0047_replace_avg_value_kpi_with_top_product_share"),
    ]

    operations = [
        migrations.RunPython(add_translations, remove_translations),
    ]
