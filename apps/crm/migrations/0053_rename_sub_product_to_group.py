from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# Renames "Sub Product" -> "Group" for both the product table's column header
# (col_sub_product, seeded as "SUB PRODUCT" in 0048) and the table's filter
# button (label_sub_product, seeded as "Sub Product" in 0052). The column
# itself is unchanged - it still shows Group (bold) over Subgroup (gray) per
# row, and the filter still picks individual subgroups - this only renames
# the visible labels to match what the column's primary line actually shows.
MODULE_CODE = "hospital_sales_dashboard"

UPDATES = {
    "col_sub_product": {"default_value": "GROUP", "id": "GRUP"},
    "label_sub_product": {"default_value": "Group", "id": "Grup"},
}
OLD_VALUES = {
    "col_sub_product": {"default_value": "SUB PRODUCT", "id": "SUB PRODUK"},
    "label_sub_product": {"default_value": "Sub Product", "id": "Sub Produk"},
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
        ("crm", "0052_seed_hospital_sales_sub_product_filter_label"),
    ]

    operations = [
        migrations.RunPython(apply_changes, revert_changes),
    ]
