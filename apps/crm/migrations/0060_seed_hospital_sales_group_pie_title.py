from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

MODULE_CODE = "hospital_sales_dashboard"
KEY = "chart_group_pie_title"
DEFAULT_VALUE = "Sales Distribution by Product Group"
ID_VALUE = "Distribusi Penjualan per Grup Produk"


def add_translation(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module, _ = TranslationModule.objects.get_or_create(
        code=MODULE_CODE, defaults={"name": "Hospital - Sales Dashboard"}
    )
    translation_key, _ = TranslationKey.objects.get_or_create(
        module=module, key=KEY, defaults={"name": KEY, "default_value": DEFAULT_VALUE}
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
        ("crm", "0059_drop_growth_comparison_word_and_chart_subtitles"),
    ]

    operations = [
        migrations.RunPython(add_translation, remove_translation),
    ]
