from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# "Reset All" button next to the Discount Rate filter, clearing every table
# filter (Business/Group/Subgroup/Period/Year-Month/Discount Rate) at once.
MODULE_CODE = "hospital_sales_dashboard"
KEY = "btn_reset_all_filters"
DEFAULT_VALUE = "Reset All"
ID_VALUE = "Atur Ulang Semua"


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
        ("crm", "0056_seed_hospital_sales_subgroup_filter_label"),
    ]

    operations = [
        migrations.RunPython(add_translation, remove_translation),
    ]
