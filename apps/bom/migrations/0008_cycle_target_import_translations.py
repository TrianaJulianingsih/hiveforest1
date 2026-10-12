from django.db import migrations


def seed_translations(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module = TranslationModule.objects.get(code="cycle_targets")

    translations_data = {
        "btn_download_template": {
            "en": "Download Template",
            "id": "Unduh Template",
        },
        "btn_import": {
            "en": "Import",
            "id": "Impor",
        },
        "btn_import_submit": {
            "en": "Upload Import File",
            "id": "Unggah File Impor",
        },
        "import_title": {
            "en": "Import Cycle Targets",
            "id": "Impor Target Siklus",
        },
        "import_help": {
            "en": "Upload CSV/XLSX with columns: product_code, month, year, type, qty, value, am_id, mr_id, rm_id, version, remark.",
            "id": "Unggah CSV/XLSX dengan kolom: product_code, month, year, type, qty, value, am_id, mr_id, rm_id, version, remark.",
        },
    }

    for key, trans in translations_data.items():
        translation_key, _ = TranslationKey.objects.get_or_create(
            module=module,
            key=key,
            defaults={"default_value": trans["en"]},
        )
        for language, value in trans.items():
            Translation.objects.get_or_create(
                translation_key=translation_key,
                language=language,
                defaults={"value": value},
            )


def rollback_translations(apps, schema_editor):
    TranslationKey = apps.get_model("base", "TranslationKey")
    TranslationKey.objects.filter(
        module__code="cycle_targets",
        key__in=[
            "btn_download_template",
            "btn_import",
            "btn_import_submit",
            "import_title",
            "import_help",
        ],
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("bom", "0007_seed_cycle_target_translations"),
    ]

    operations = [
        migrations.RunPython(seed_translations, rollback_translations),
    ]