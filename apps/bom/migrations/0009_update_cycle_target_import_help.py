from django.db import migrations


def update_translations(apps, schema_editor):
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    translation_key = TranslationKey.objects.select_related("module").get(
        module__code="cycle_targets",
        key="import_help",
    )
    translation_key.default_value = (
        "Upload CSV/XLSX with columns: product_code, month, year, type, qty, value, am, mr, rm, version, remark. "
        "Use code or name from the humancapital_position sheet in the downloaded template."
    )
    translation_key.save(update_fields=["default_value"])

    translations = {
        "en": (
            "Upload CSV/XLSX with columns: product_code, month, year, type, qty, value, am, mr, rm, version, remark. "
            "Use code or name from the humancapital_position sheet in the downloaded template."
        ),
        "id": (
            "Unggah CSV/XLSX dengan kolom: product_code, month, year, type, qty, value, am, mr, rm, version, remark. "
            "Gunakan code atau name dari sheet humancapital_position pada template yang diunduh."
        ),
    }

    for language, value in translations.items():
        Translation.objects.update_or_create(
            translation_key=translation_key,
            language=language,
            defaults={"value": value},
        )


def rollback_translations(apps, schema_editor):
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    translation_key = TranslationKey.objects.select_related("module").get(
        module__code="cycle_targets",
        key="import_help",
    )
    translation_key.default_value = (
        "Upload CSV/XLSX with columns: product_code, month, year, type, qty, value, am_id, mr_id, rm_id, version, remark."
    )
    translation_key.save(update_fields=["default_value"])

    translations = {
        "en": "Upload CSV/XLSX with columns: product_code, month, year, type, qty, value, am_id, mr_id, rm_id, version, remark.",
        "id": "Unggah CSV/XLSX dengan kolom: product_code, month, year, type, qty, value, am_id, mr_id, rm_id, version, remark.",
    }

    for language, value in translations.items():
        Translation.objects.update_or_create(
            translation_key=translation_key,
            language=language,
            defaults={"value": value},
        )


class Migration(migrations.Migration):

    dependencies = [
        ("bom", "0008_cycle_target_import_translations"),
    ]

    operations = [
        migrations.RunPython(update_translations, rollback_translations),
    ]