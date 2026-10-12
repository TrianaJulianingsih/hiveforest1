from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# New Subgroup filter on the product table, cascading off the Group filter -
# distinct from label_sub_product (which was renamed to mean "Group" in
# 0053, after the Group filter/column were found to actually be wired to
# ProductSubgroup by mistake).
MODULE_CODE = "hospital_sales_dashboard"
KEY = "label_subgroup"
DEFAULT_VALUE = "Subgroup"
ID_VALUE = "Subgrup"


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
        ("crm", "0055_seed_hospital_sales_discount_rate_filter_label"),
    ]

    operations = [
        migrations.RunPython(add_translation, remove_translation),
    ]
