from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# The new YTD/MTD popover filter (period_filter_popover.html) needs a label
# for itself distinct from label_ytd/label_mtd (which label the two options
# inside it) - missed when the popover filters were first built, which is
# why it rendered the literal key "label_period" instead of falling back
# (SafeTranslationDict returns the key itself for anything unseeded, so a
# template |default: never kicks in - see apps/base/utils/translation.py).
MODULE_CODE = "hospital_sales_dashboard"
KEY = "label_period"
DEFAULT_VALUE = "Period"
ID_VALUE = "Periode"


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
        ("crm", "0050_rename_business_unit_filter_label"),
    ]

    operations = [
        migrations.RunPython(add_translation, remove_translation),
    ]
