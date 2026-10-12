from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

DISCOUNT_MODULE = "hospital_sales_dashboard"
DISCOUNT_KEY = "kpi_blended_discount"
DISCOUNT_NEW = {"default_value": "Average Discount % (YTD)", "id": "Diskon Rata-rata % (YTD)"}
DISCOUNT_OLD = {"default_value": "Blended Discount % (YTD)", "id": "Diskon Gabungan % (YTD)"}

PROFILE_MODULE = "hospital_profile"
SALES_TAB_KEY = "btn_sales_tab"
SALES_TAB_NEW = {"default_value": "Sales", "id": "Penjualan"}
SALES_TAB_OLD = {"default_value": "Sales Tab", "id": "Tab Penjualan"}

NEW_NAV_KEYS = {
    "btn_finance": {"default_value": "Finance", "id": "Keuangan"},
    "btn_people": {"default_value": "People", "id": "SDM"},
    "btn_misc": {"default_value": "Miscellaneous", "id": "Lain-lain"},
}


def _update_label(apps, module_code, key, values):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module = TranslationModule.objects.filter(code=module_code).first()
    if not module:
        return
    TranslationKey.objects.filter(module=module, key=key).update(default_value=values["default_value"])
    Translation.objects.filter(translation_key__module=module, translation_key__key=key, language="id").update(
        value=values["id"]
    )


def apply_changes(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    _update_label(apps, DISCOUNT_MODULE, DISCOUNT_KEY, DISCOUNT_NEW)
    _update_label(apps, PROFILE_MODULE, SALES_TAB_KEY, SALES_TAB_NEW)

    module, _ = TranslationModule.objects.get_or_create(
        code=PROFILE_MODULE, defaults={"name": "Hospital - Profile"}
    )
    for key, values in NEW_NAV_KEYS.items():
        translation_key, _ = TranslationKey.objects.get_or_create(
            module=module, key=key, defaults={"name": key, "default_value": values["default_value"]}
        )
        Translation.objects.get_or_create(
            translation_key=translation_key, language="id",
            defaults={"value": values["id"], "name": f"{key}_id"},
        )

    clear_translation_cache(DISCOUNT_MODULE)
    clear_translation_cache(PROFILE_MODULE)


def revert_changes(apps, schema_editor):
    TranslationKey = apps.get_model("base", "TranslationKey")

    _update_label(apps, DISCOUNT_MODULE, DISCOUNT_KEY, DISCOUNT_OLD)
    _update_label(apps, PROFILE_MODULE, SALES_TAB_KEY, SALES_TAB_OLD)
    TranslationKey.objects.filter(module__code=PROFILE_MODULE, key__in=NEW_NAV_KEYS.keys()).delete()

    clear_translation_cache(DISCOUNT_MODULE)
    clear_translation_cache(PROFILE_MODULE)


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0057_seed_hospital_sales_reset_all_filters_label"),
    ]

    operations = [
        migrations.RunPython(apply_changes, revert_changes),
    ]
