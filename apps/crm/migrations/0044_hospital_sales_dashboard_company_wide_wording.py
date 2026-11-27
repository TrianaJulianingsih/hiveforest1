from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# The Hospital Sales Dashboard is reached from a specific hospital's profile
# page, but was changed to show company-wide sales data rather than that one
# hospital's own transactions (a single hospital's history was too sparse for
# a meaningful 2019-2026 trend). These two strings still said "for this
# hospital" / "for this hospital", which no longer matches what's shown.
MODULE_CODE = "hospital_sales_dashboard"

WORDING = {
    "no_business_access": {
        "old_default": "You don't have access to any business unit's sales data for this hospital.",
        "new_default": "You don't have access to any business unit's sales data.",
        "old_id": "Anda tidak memiliki akses ke data penjualan unit bisnis mana pun untuk rumah sakit ini.",
        "new_id": "Anda tidak memiliki akses ke data penjualan unit bisnis mana pun.",
    },
    "empty_state": {
        "old_default": "No sales data found for this hospital.",
        "new_default": "No sales data found.",
        "old_id": "Tidak ada data penjualan untuk rumah sakit ini.",
        "new_id": "Tidak ada data penjualan ditemukan.",
    },
}


def _apply(apps, use_new):
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    for key, wording in WORDING.items():
        default_from = wording["old_default"] if use_new else wording["new_default"]
        default_to = wording["new_default"] if use_new else wording["old_default"]
        id_from = wording["old_id"] if use_new else wording["new_id"]
        id_to = wording["new_id"] if use_new else wording["old_id"]

        TranslationKey.objects.filter(
            module__code=MODULE_CODE, key=key, default_value=default_from
        ).update(default_value=default_to)
        Translation.objects.filter(
            translation_key__module__code=MODULE_CODE,
            translation_key__key=key,
            language="id",
            value=id_from,
        ).update(value=id_to)

    clear_translation_cache(MODULE_CODE)


def update_wording(apps, schema_editor):
    _apply(apps, use_new=True)


def revert_wording(apps, schema_editor):
    _apply(apps, use_new=False)


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0043_add_hospital_sales_dashboard_search_translations"),
    ]

    operations = [
        migrations.RunPython(update_wording, revert_wording),
    ]
