from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# The new Sub Product filter popover needs its own label distinct from
# col_sub_product (which is "SUB PRODUCT" in caps - the table's actual column
# header, left as-is) - otherwise the filter button renders all-caps too,
# the same issue col_business_unit had before 0050 renamed it for the
# Business filter.
MODULE_CODE = "hospital_sales_dashboard"
KEY = "label_sub_product"
DEFAULT_VALUE = "Sub Product"
ID_VALUE = "Sub Produk"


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
        ("crm", "0051_seed_hospital_sales_period_mode_label"),
    ]

    operations = [
        migrations.RunPython(add_translation, remove_translation),
    ]
