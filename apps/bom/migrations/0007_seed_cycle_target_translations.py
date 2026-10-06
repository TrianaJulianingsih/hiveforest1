from django.db import migrations


def seed_translations(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module, _ = TranslationModule.objects.get_or_create(
        code="cycle_targets",
        defaults={
            "name": "Cycle Targets",
            "description": "Module Cycle Targets BOM",
        },
    )

    translations_data = {
        "page_title": {"en": "Cycle Targets", "id": "Target Siklus"},
        "page_add": {"en": "Add Cycle Target", "id": "Tambah Target Siklus"},
        "page_edit": {"en": "Edit Cycle Target", "id": "Ubah Target Siklus"},
        "btn_add": {"en": "Add", "id": "Tambah"},
        "btn_back": {"en": "Back", "id": "Kembali"},
        "btn_save": {"en": "Save", "id": "Simpan"},
        "btn_edit": {"en": "Edit", "id": "Ubah"},
        "btn_delete": {"en": "Delete", "id": "Hapus"},
        "btn_cancel": {"en": "Cancel", "id": "Batal"},
        "col_code": {"en": "Code", "id": "Kode"},
        "col_group": {"en": "Group", "id": "Grup"},
        "col_subgroup": {"en": "Subgroup", "id": "Subgrup"},
        "col_item": {"en": "Item", "id": "Item"},
        "col_mr": {"en": "MR", "id": "MR"},
        "col_am": {"en": "AM", "id": "AM"},
        "col_rm": {"en": "RM", "id": "RM"},
        "col_period": {"en": "Period", "id": "Periode"},
        "col_type": {"en": "Type", "id": "Tipe"},
        "col_qty": {"en": "Qty", "id": "Qty"},
        "col_value": {"en": "Value", "id": "Nilai"},
        "col_version": {"en": "Version", "id": "Versi"},
        "col_action": {"en": "Action", "id": "Aksi"},
        "no_data": {"en": "No data available.", "id": "Tidak ada data."},
        "confirm_title": {"en": "Confirmation", "id": "Konfirmasi"},
        "confirm_delete": {
            "en": "Are you sure you want to delete",
            "id": "Apakah Anda yakin ingin menghapus",
        },
        "confirm_btn_delete": {"en": "Yes, Delete", "id": "Ya, Hapus"},
        "label_group_subgroup": {
            "en": "Group and subgroup will follow the selected item.",
            "id": "Grup dan subgrup akan mengikuti item yang dipilih.",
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
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationModule.objects.filter(code="cycle_targets").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("bom", "0006_bestestimatemonthlytarget"),
        ("base", "0091_translationmodule_translationkey_translation"),
    ]

    operations = [
        migrations.RunPython(seed_translations, rollback_translations),
    ]