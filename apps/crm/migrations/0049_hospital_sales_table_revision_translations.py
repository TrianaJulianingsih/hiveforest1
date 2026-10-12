from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# Follow-up revision to the product table: "Quantity Sold" -> "Quantity" (the
# growth line beneath it already implies "sold"), and a new "All" option label
# for the Business Unit filter that replaced the table's Business Unit column.
# Mirrors the seeding pattern in 0048_seed_hospital_sales_period_comparison_translations.py.
MODULE_CODE = "hospital_sales_dashboard"

UPDATED_DEFAULTS = {
    "col_quantity": "QUANTITY",
}
UPDATED_ID_TRANSLATIONS = {
    "col_quantity": "KUANTITAS",
}
NEW_KEYS = {
    "label_all_business_units": ("All", "Semua"),
}


def apply_changes(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module, _ = TranslationModule.objects.get_or_create(
        code=MODULE_CODE, defaults={"name": "Hospital - Sales Dashboard"}
    )

    for key, default_value in UPDATED_DEFAULTS.items():
        TranslationKey.objects.filter(module=module, key=key).update(default_value=default_value)
    for key, id_value in UPDATED_ID_TRANSLATIONS.items():
        Translation.objects.filter(translation_key__module=module, translation_key__key=key, language="id").update(
            value=id_value
        )

    for key, (default_value, id_value) in NEW_KEYS.items():
        translation_key, _ = TranslationKey.objects.get_or_create(
            module=module, key=key, defaults={"name": key, "default_value": default_value},
        )
        Translation.objects.get_or_create(
            translation_key=translation_key, language="id",
            defaults={"value": id_value, "name": f"{key}_id"},
        )
    clear_translation_cache(MODULE_CODE)


def revert_changes(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module = TranslationModule.objects.filter(code=MODULE_CODE).first()
    if module:
        TranslationKey.objects.filter(module=module, key="col_quantity").update(default_value="QUANTITY SOLD")
        Translation.objects.filter(
            translation_key__module=module, translation_key__key="col_quantity", language="id"
        ).update(value="KUANTITAS TERJUAL")
        TranslationKey.objects.filter(module=module, key__in=NEW_KEYS.keys()).delete()
    clear_translation_cache(MODULE_CODE)


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0048_seed_hospital_sales_period_comparison_translations"),
    ]

    operations = [
        migrations.RunPython(apply_changes, revert_changes),
    ]
