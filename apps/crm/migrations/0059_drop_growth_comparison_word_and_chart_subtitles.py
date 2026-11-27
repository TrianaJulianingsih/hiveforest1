from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

MODULE_CODE = "hospital_sales_dashboard"

UPDATES = {
    "chart_growth_title": {"default_value": "Sales Growth", "id": "Pertumbuhan Penjualan"},
}
OLD_VALUES = {
    "chart_growth_title": {"default_value": "Sales Growth Comparison", "id": "Perbandingan Pertumbuhan Penjualan"},
}


def _apply(apps, schema_editor, values):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module = TranslationModule.objects.filter(code=MODULE_CODE).first()
    if not module:
        return
    for key, v in values.items():
        TranslationKey.objects.filter(module=module, key=key).update(default_value=v["default_value"])
        Translation.objects.filter(translation_key__module=module, translation_key__key=key, language="id").update(
            value=v["id"]
        )
    clear_translation_cache(MODULE_CODE)


def apply_changes(apps, schema_editor):
    _apply(apps, schema_editor, UPDATES)


def revert_changes(apps, schema_editor):
    _apply(apps, schema_editor, OLD_VALUES)


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0058_rename_blended_discount_and_add_profile_nav_buttons"),
    ]

    operations = [
        migrations.RunPython(apply_changes, revert_changes),
    ]
