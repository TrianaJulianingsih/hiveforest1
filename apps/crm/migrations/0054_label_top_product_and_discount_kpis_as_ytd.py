from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# Top Product Share and Blended Discount % now compute over YTD data instead
# of all-time (matching Total YTD Sales and YoY Growth next to them) - labels
# updated to say so, so it's not ambiguous which period these cards cover.
MODULE_CODE = "hospital_sales_dashboard"

UPDATES = {
    "kpi_top_product_share": {"default_value": "Top Product Share (YTD)", "id": "Pangsa Produk Teratas (YTD)"},
    "kpi_blended_discount": {"default_value": "Blended Discount % (YTD)", "id": "Diskon Gabungan % (YTD)"},
}
OLD_VALUES = {
    "kpi_top_product_share": {"default_value": "Top Product Share", "id": "Pangsa Produk Teratas"},
    "kpi_blended_discount": {"default_value": "Blended Discount %", "id": "Diskon Gabungan %"},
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
        ("crm", "0053_rename_sub_product_to_group"),
    ]

    operations = [
        migrations.RunPython(apply_changes, revert_changes),
    ]
