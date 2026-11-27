from django.db import migrations

# Translations for the Hospital Sales Dashboard page (html_dashboard/hospital_sales_dashboard.html).
# Mirrors the pattern used for hospital_list in 0036_seed_hospital_list_translations.py - most keys
# only need an Indonesian row since English already falls back to default_value.
#
# This module_code must be seeded before the page is usable: the custom translation system's
# SafeTranslationDict (apps/base/utils/translation.py) returns the KEY ITSELF (not blank) for an
# unseeded module, which is truthy and so silently defeats a template `|default:` fallback.
HOSPITAL_SALES_DASHBOARD_KEYS = {
    "page_title": ("Hospital Sales Dashboard", None, "Dasbor Penjualan Rumah Sakit"),
    "btn_export": ("Export", None, "Ekspor"),
    "btn_back": ("Back", None, "Kembali"),
    "export_coming_soon": ("Coming soon", None, "Segera hadir"),
    "kpi_total_products": ("Total Product Sold", None, "Total Produk Terjual"),
    "kpi_ytd_sales": ("Total YTD Sales", None, "Total Penjualan YTD"),
    "kpi_total_gross_value": ("Total Gross Value", None, "Total Nilai Kotor"),
    "kpi_total_quantity": ("Total Product Quantity Sold", None, "Total Kuantitas Produk Terjual"),
    "chart_trend_title": ("Sales Trends", None, "Tren Penjualan"),
    "chart_trend_subtitle": (
        "Annual sales performance and historical revenue trajectory",
        None,
        "Kinerja penjualan tahunan dan lintasan pendapatan historis",
    ),
    "toggle_annual": ("ANNUAL", None, "TAHUNAN"),
    "toggle_quarterly": ("QUARTERLY", None, "TRIWULAN"),
    "toggle_coming_soon": ("Coming soon", None, "Segera hadir"),
    "legend_sales": ("Sales", None, "Penjualan"),
    "chart_growth_title": ("Sales Growth Comparison", None, "Perbandingan Pertumbuhan Penjualan"),
    "chart_growth_subtitle": (
        "Year-over-year sales performance comparison",
        None,
        "Perbandingan kinerja penjualan tahun-ke-tahun",
    ),
    "no_business_access": (
        "You don't have access to any business unit's sales data for this hospital.",
        None,
        "Anda tidak memiliki akses ke data penjualan unit bisnis mana pun untuk rumah sakit ini.",
    ),
    "col_no": ("NO", None, "NO"),
    "col_product": ("PRODUCT", None, "PRODUK"),
    "col_business_unit": ("BUSINESS UNIT", "BUSINESS UNIT", "UNIT BISNIS"),
    "col_quantity": ("QUANTITY SOLD", None, "KUANTITAS TERJUAL"),
    "col_net_value": ("NET VALUE", None, "NILAI BERSIH"),
    "col_gross_value": ("GROSS VALUE", None, "NILAI KOTOR"),
    "col_last_sale": ("LAST SALE", None, "PENJUALAN TERAKHIR"),
    "empty_state": ("No sales data found for this hospital.", None, "Tidak ada data penjualan untuk rumah sakit ini."),
    "label_show": ("Show", None, "Menampilkan"),
    "label_to": ("to", None, "sampai"),
    "label_of": ("of", None, "dari"),
    "label_results": ("results", None, "hasil"),
}

MODULES = {
    "hospital_sales_dashboard": ("Hospital - Sales Dashboard", HOSPITAL_SALES_DASHBOARD_KEYS),
}


def seed_translations(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    for module_code, (module_name, keys) in MODULES.items():
        module, _ = TranslationModule.objects.get_or_create(
            code=module_code, defaults={"name": module_name}
        )
        for key, (default_value, en_value, id_value) in keys.items():
            translation_key, _ = TranslationKey.objects.get_or_create(
                module=module, key=key,
                defaults={"name": key, "default_value": default_value},
            )
            if en_value is not None:
                Translation.objects.get_or_create(
                    translation_key=translation_key, language="en",
                    defaults={"value": en_value, "name": f"{key}_en"},
                )
            Translation.objects.get_or_create(
                translation_key=translation_key, language="id",
                defaults={"value": id_value, "name": f"{key}_id"},
            )


def remove_translations(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationModule.objects.filter(code__in=MODULES.keys()).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0038_rename_hcp_list_page_title_to_doctors"),
        ("base", "0104_merge_20260806_0911"),
    ]

    operations = [
        migrations.RunPython(seed_translations, remove_translations),
    ]
