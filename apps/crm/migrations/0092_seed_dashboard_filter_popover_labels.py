from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# Buttons/placeholder of the filter popovers (chart_filter.html reads hcp_analytics,
# period_filter_popover.html the page's own module); missing keys rendered as "btn_reset".
MODULES = {
    "hcp_analytics": "Healthcare Professionals - Analytics",
    "hospital_sales_dashboard": "Hospital - Sales Dashboard",
}
ENTRIES = [
    ("btn_reset", "Reset", "Atur Ulang"),
    ("btn_select_all", "Select All", "Pilih Semua"),
    ("btn_deselect_all", "Deselect All", "Batalkan Semua"),
    ("btn_confirm", "Confirm", "Konfirmasi"),
    ("filter_search_placeholder", "Search", "Cari"),
]


def add_translations(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    for module_code, module_name in MODULES.items():
        module, _ = TranslationModule.objects.get_or_create(code=module_code, defaults={"name": module_name})
        for key, default_value, id_value in ENTRIES:
            translation_key, _ = TranslationKey.objects.get_or_create(
                module=module, key=key, defaults={"name": key, "default_value": default_value}
            )
            Translation.objects.get_or_create(
                translation_key=translation_key, language="id",
                defaults={"value": id_value, "name": f"{key}_id"},
            )
        clear_translation_cache(module_code)


def remove_translations(apps, schema_editor):
    TranslationKey = apps.get_model("base", "TranslationKey")
    TranslationKey.objects.filter(module__code__in=MODULES, key__in=[key for key, _, _ in ENTRIES]).delete()
    for module_code in MODULES:
        clear_translation_cache(module_code)


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0091_merge_20261005_0848"),
    ]

    operations = [
        migrations.RunPython(add_translations, remove_translations),
    ]
