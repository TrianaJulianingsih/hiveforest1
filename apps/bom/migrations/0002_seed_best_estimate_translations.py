from django.db import migrations

def seed_translations(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")
    
    # Create TranslationModule
    module, _ = TranslationModule.objects.get_or_create(
        code="best_estimate",
        defaults={
            "name": "Best Estimate",
            "description": "Module Best Estimate Sales"
        }
    )
    
    translations_data = {
        "page_title": {
            "en": "Best Estimate Sales",
            "id": "Best Estimate Penjualan"
        },
        "page_list": {
            "en": "Best Estimates List",
            "id": "Daftar Best Estimate"
        },
        "page_add": {
            "en": "Add Best Estimate",
            "id": "Tambah Best Estimate"
        },
        "page_edit": {
            "en": "Edit Best Estimate",
            "id": "Ubah Best Estimate"
        },
        "btn_add": {
            "en": "Add",
            "id": "Tambah"
        },
        "btn_back": {
            "en": "Back",
            "id": "Kembali"
        },
        "btn_save": {
            "en": "Save Draft",
            "id": "Simpan Draft"
        },
        "btn_submit": {
            "en": "Submit",
            "id": "Kirim"
        },
        "btn_approve": {
            "en": "Approve",
            "id": "Setujui"
        },
        "btn_reject": {
            "en": "Reject",
            "id": "Tolak"
        },
        "btn_filter": {
            "en": "Filter",
            "id": "Saring"
        },
        "btn_reset": {
            "en": "Reset",
            "id": "Atur Ulang"
        },
        "col_period": {
            "en": "Period",
            "id": "Periode"
        },
        "col_region": {
            "en": "Region",
            "id": "Wilayah"
        },
        "col_area": {
            "en": "Area",
            "id": "Area"
        },
        "col_am": {
            "en": "AM",
            "id": "AM"
        },
        "col_rm": {
            "en": "RM",
            "id": "RM"
        },
        "col_status": {
            "en": "Status",
            "id": "Status"
        },
        "col_actions": {
            "en": "Actions",
            "id": "Aksi"
        },
        "col_product": {
            "en": "Product Subgroup",
            "id": "Subgrup Produk"
        },
        "col_avg_hjp": {
            "en": "Avg HJP",
            "id": "Rata-rata HJP"
        },
        "col_avg_unit": {
            "en": "Avg Unit",
            "id": "Rata-rata Unit"
        },
        "col_avg_value": {
            "en": "Avg Value",
            "id": "Rata-rata Nilai"
        },
        "col_target_hjp": {
            "en": "Target HJP",
            "id": "Target HJP"
        },
        "col_target_unit": {
            "en": "Target Unit",
            "id": "Target Unit"
        },
        "col_target_value": {
            "en": "Target Value",
            "id": "Target Nilai"
        },
        "col_be_month1": {
            "en": "Est Month 1 Unit",
            "id": "Est Unit Bulan 1"
        },
        "col_be_month2": {
            "en": "Est Month 2 Unit",
            "id": "Est Unit Bulan 2"
        },
        "col_be_month3": {
            "en": "Est Month 3 Unit",
            "id": "Est Unit Bulan 3"
        },
        "col_be_value": {
            "en": "Est Month 1 Value",
            "id": "Est Nilai Bulan 1"
        },
        "col_achievement": {
            "en": "Achievement (%)",
            "id": "Pencapaian (%)"
        },
        "col_growth": {
            "en": "Growth (%)",
            "id": "Pertumbuhan (%)"
        },
        "confirm_submit": {
            "en": "Are you sure you want to submit this Best Estimate? You won't be able to edit it anymore.",
            "id": "Apakah Anda yakin ingin mengirim Best Estimate ini? Anda tidak akan dapat mengubahnya lagi."
        },
        "confirm_approve": {
            "en": "Are you sure you want to approve this Best Estimate?",
            "id": "Apakah Anda yakin ingin menyetujui Best Estimate ini?"
        },
        "confirm_reject": {
            "en": "Are you sure you want to reject this Best Estimate?",
            "id": "Apakah Anda yakin ingin menolak Best Estimate ini?"
        },
        "success_save": {
            "en": "Draft saved successfully.",
            "id": "Draft berhasil disimpan."
        },
        "success_submit": {
            "en": "Best Estimate submitted successfully.",
            "id": "Best Estimate berhasil dikirim."
        },
        "success_approve": {
            "en": "Best Estimate approved successfully.",
            "id": "Best Estimate berhasil disetujui."
        },
        "success_reject": {
            "en": "Best Estimate rejected successfully.",
            "id": "Best Estimate berhasil ditolak."
        },
        "err_no_data": {
            "en": "No data available.",
            "id": "Tidak ada data."
        },
        "sum_total": {
            "en": "Total",
            "id": "Total"
        },
        "sum_overall": {
            "en": "Overall Summary",
            "id": "Ringkasan Keseluruhan"
        },
        "confirm_title": {
            "en": "Confirmation",
            "id": "Konfirmasi"
        },
        "btn_yes": {
            "en": "Yes",
            "id": "Ya"
        },
        "btn_cancel": {
            "en": "Cancel",
            "id": "Batal"
        },
        "title_create": {
            "en": "Create Best Estimate",
            "id": "Buat Best Estimate"
        },
        "select_period": {
            "en": "Select Period",
            "id": "Pilih Periode"
        }
    }
    
    for key, trans in translations_data.items():
        tkey, _ = TranslationKey.objects.get_or_create(
            module=module,
            key=key,
            defaults={"default_value": trans["en"]}
        )
        for lang, val in trans.items():
            Translation.objects.get_or_create(
                translation_key=tkey,
                language=lang,
                defaults={"value": val}
            )

def rollback_translations(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationModule.objects.filter(code="best_estimate").delete()

class Migration(migrations.Migration):

    dependencies = [
        ('bom', '0001_initial'),
        ('base', '0091_translationmodule_translationkey_translation'),
    ]

    operations = [
        migrations.RunPython(seed_translations, rollback_translations),
    ]
