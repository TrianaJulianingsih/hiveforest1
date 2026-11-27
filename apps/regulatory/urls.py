from django.urls import path
from apps.regulatory.views import (
    product_master_list,
    product_master_detail,
    product_master_filter_options,
    product_master_suggest,
    product_master_export_csv,
    product_master_export_excel,
    product_list,
    product_export_csv,
    product_export_excel,
    registration_list,
    registration_export_csv,
    registration_export_excel,
    brand_list,
    drug_substance_list,
    supplier_list,
    manufacturer_list,
    site_list,
    ma_holder_list,
    dosage_form_list,
    product_type_list,
    route_list,
    strength_list,
    pack_size_list,
    shelf_life_list,
    storage_condition_list,
    substance_list,
    commercial_status_list,
    regulatory_status_list,
    generic_master_export_csv,
    generic_master_export_excel,
)

app_name = "regulatory"

urlpatterns = [
    # ── Product Master (Primary Table View) ─────────────────────
    path("", product_master_list, name="product_master_root"),
    path("product-masters/", product_master_list, name="product_master_list"),
    path("product-masters/<int:pk>/detail/", product_master_detail, name="product_master_detail"),
    path("product-masters/suggest/", product_master_suggest, name="product_master_suggest"),
    path("product-masters/filter-options/", product_master_filter_options, name="product_master_filter_options"),
    path("product-masters/export/csv/", product_master_export_csv, name="product_master_export_csv"),
    path("product-masters/export/excel/", product_master_export_excel, name="product_master_export_excel"),

    # ── Products ────────────────────────────────────────────────
    path("products/", product_list, name="product_list"),
    path("products/export/csv/", product_export_csv, name="product_export_csv"),
    path("products/export/excel/", product_export_excel, name="product_export_excel"),

    # ── Registrations ───────────────────────────────────────────
    path("registrations/", registration_list, name="registration_list"),
    path("registrations/export/csv/", registration_export_csv, name="registration_export_csv"),
    path("registrations/export/excel/", registration_export_excel, name="registration_export_excel"),

    # ── Master Entities ─────────────────────────────────────────
    path("brands/", brand_list, name="brand_list"),
    path("drug-substances/", drug_substance_list, name="drug_substance_list"),
    path("suppliers/", supplier_list, name="supplier_list"),

    # ── Manufacturers & Sites ───────────────────────────────────
    path("manufacturers/", manufacturer_list, name="manufacturer_list"),
    path("sites/", site_list, name="site_list"),
    path("ma-holders/", ma_holder_list, name="ma_holder_list"),

    # ── Master Data & Lookups ───────────────────────────────────
    path("dosage-forms/", dosage_form_list, name="dosage_form_list"),
    path("product-types/", product_type_list, name="product_type_list"),
    path("routes/", route_list, name="route_list"),
    path("strengths/", strength_list, name="strength_list"),
    path("pack-sizes/", pack_size_list, name="pack_size_list"),
    path("shelf-lives/", shelf_life_list, name="shelf_life_list"),
    path("storage-conditions/", storage_condition_list, name="storage_condition_list"),
    path("substances/", substance_list, name="substance_list"),
    path("commercial-statuses/", commercial_status_list, name="commercial_status_list"),
    path("regulatory-statuses/", regulatory_status_list, name="regulatory_status_list"),

    # Generic Master Exports
    path("master/<slug:entity>/export/csv/", generic_master_export_csv, name="generic_master_export_csv"),
    path("master/<slug:entity>/export/excel/", generic_master_export_excel, name="generic_master_export_excel"),
]