from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# Backend-computed filter-value labels ("All", "N selected", "Any" for the
# Discount Rate range) - these are built in dashboard_views.py, not a
# template, so they need their own translation lookup there instead of the
# template |default: pattern used elsewhere on this page.
MODULE_CODE = "hospital_sales_dashboard"
ENTRIES = [
    ("label_all", "All", "Semua"),
    ("label_selected_suffix", "selected", "dipilih"),
    ("label_disc_rate_any", "Any", "Apa Saja"),
]


def add_translations(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module, _ = TranslationModule.objects.get_or_create(
        code=MODULE_CODE, defaults={"name": "Hospital - Sales Dashboard"}
    )
    for key, default_value, id_value in ENTRIES:
        translation_key, _ = TranslationKey.objects.get_or_create(
            module=module, key=key, defaults={"name": key, "default_value": default_value}
        )
        Translation.objects.get_or_create(
            translation_key=translation_key, language="id",
            defaults={"value": id_value, "name": f"{key}_id"},
        )
    clear_translation_cache(MODULE_CODE)


def remove_translations(apps, schema_editor):
    TranslationKey = apps.get_model("base", "TranslationKey")
    TranslationKey.objects.filter(module__code=MODULE_CODE, key__in=[key for key, _, _ in ENTRIES]).delete()
    clear_translation_cache(MODULE_CODE)


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0060_seed_hospital_sales_group_pie_title"),
    ]

    operations = [
        migrations.RunPython(add_translations, remove_translations),
    ]
