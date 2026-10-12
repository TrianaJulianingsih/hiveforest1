from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# "Total Product Quantity Sold" summed raw unit counts across different
# products - the same "quantity isn't comparable across products" problem the
# rest of this dashboard was built to avoid (see sales_sellingout value fields
# used everywhere else here). Replaced with a value-based rate instead: total
# discount value / total gross value, which stays meaningful regardless of the
# underlying product mix. kpi_total_quantity is left in place (unused, but
# harmless) rather than deleted, in case it's still referenced elsewhere.
MODULE_CODE = "hospital_sales_dashboard"
KEY = "kpi_blended_discount"
DEFAULT_VALUE = "Blended Discount %"
ID_VALUE = "Diskon Gabungan %"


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
        ("crm", "0044_hospital_sales_dashboard_company_wide_wording"),
    ]

    operations = [
        migrations.RunPython(add_translation, remove_translation),
    ]
