"""
seed_regulatory_masterlist.py
Management command to seed:
1. Master & Lookup Data (Product Types, Dosage Forms, Routes, Statuses, Brands, Sites, MA Holders, etc.)
2. CMS Menu System (ApplicationList, ModuleList, and hierarchical MenuItems)
3. Translation Module, Translation Keys, and Translations (en/id) for Regulatory Affairs
4. Group, Role, and CMS Permissions for Regulatory Affairs

Usage:
    python manage.py seed_regulatory_masterlist
    python manage.py seed_regulatory_masterlist --force
"""

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType

# CMS Models
from apps.cms.models.app_managers_models import ApplicationList
from apps.cms.models.module_managers_models import ModuleList
from apps.cms.models.menu_system_models import MenuItem

# Translation Models
from apps.base.models.translation_models import TranslationModule, TranslationKey, Translation
from apps.base.utils.translation_utils import clear_translation_cache
from apps.base.context_processors import clear_has_access_cache

# Permission Models
from apps.base.models.permission_models import Role, CMSPermission
from apps.base.choices import PermissionState

# Base Models
from apps.base.models.entity_models import Company

# Regulatory Models
from apps.regulatory.models import (
    ProductType,
    ProductBrand,
    DosageForm,
    RouteOfAdministration,
    Substance,
    Strength,
    PackSize,
    ShelfLife,
    StorageCondition,
    CommercialStatus,
    RegulatoryStatus,
    MAHolder,
    ManufacturingSite,
    ProductManufacturer,
    Supplier,
)


TRANSLATION_MODULE_CODE = "regulatory_affairs"
TRANSLATION_MODULE_NAME = "Regulatory Affairs Module"
TRANSLATION_MODULE_DESC = "Translations and localization for Regulatory Affairs Master List"


TRANSLATION_KEYS = {
    # ── Module & Navigation Titles ──────────────────────────────
    "module_title": ("Regulatory Affairs", "Urusan Regulasi"),
    "module_name": ("Regulatory Affairs Master List", "Daftar Utama Urusan Regulasi"),
    "menu_product_master": ("Product Master", "Master Produk"),
    "menu_products": ("Products", "Produk"),
    "menu_product_brands": ("Product Brands", "Merek Produk"),
    "menu_registrations": ("Registrations", "Registrasi"),
    "menu_drug_substances": ("Drug Substances", "Zat Obat (Bahan Aktif)"),
    "menu_suppliers": ("Suppliers", "Pemasok"),
    "menu_manufacturers": ("Drug Product Manufacturers", "Produsen Produk Obat"),
    "menu_sites": ("Manufacturing Sites", "Situs Manufaktur"),
    "menu_ma_holders": ("MA Holders", "Pemegang Izin Edar"),
    "menu_manufacturers_group": ("Manufacturers & Sites", "Produsen & Situs"),
    "menu_lookups_group": ("Master Data & Lookups", "Data Master & Spesifikasi"),
    "menu_dosage_forms": ("Dosage Forms", "Bentuk Sediaan"),
    "menu_product_types": ("Product Types", "Tipe Produk"),
    "menu_routes": ("Routes of Administration", "Rute Pemberian"),
    "menu_strengths": ("Strengths", "Kekuatan / Dosis"),
    "menu_pack_sizes": ("Pack Sizes", "Ukuran Kemasan"),
    "menu_shelf_lives": ("Shelf Lives", "Masa Simpan"),
    "menu_storage_conditions": ("Storage Conditions", "Kondisi Penyimpanan"),
    "menu_substances": ("Substances", "Bahan Aktif"),
    "menu_commercial_statuses": ("Commercial Statuses", "Status Komersial"),
    "menu_regulatory_statuses": ("Regulatory Statuses", "Status Regulasi"),

    # ── Field & Attribute Labels ────────────────────────────────
    "field_product": ("Product", "Produk"),
    "field_product_brand": ("Product Brand", "Merek Produk"),
    "field_brand_name": ("Brand Name", "Nama Merek"),
    "field_generic_name": ("Generic Name", "Nama Generik"),
    "field_license_no": ("License No.", "Nomor Izin Edar (NIE)"),
    "field_registration_no": ("Registration No.", "Nomor Registrasi"),
    "field_ma_holder": ("MA Holder", "Pemegang Izin Edar"),
    "field_regulatory_status": ("Regulatory Status", "Status Regulasi"),
    "field_commercial_status": ("Commercial Status", "Status Komersial"),
    "field_approved_indication": ("Approved Indication", "Indikasi yang Disetujui"),
    "field_initial_approval_date": ("Initial Approval Date", "Tanggal Persetujuan Awal"),
    "field_current_approval_date": ("Current Approval Date", "Tanggal Persetujuan Saat Ini"),
    "field_license_validity": ("License Validity", "Masa Berlaku Izin"),
    "field_strength": ("Strength", "Kekuatan / Dosis"),
    "field_dosage_form": ("Dosage Form", "Bentuk Sediaan"),
    "field_pack_size": ("Pack Size", "Ukuran Kemasan"),
    "field_shelf_life": ("Shelf Life", "Masa Simpan"),
    "field_storage_condition": ("Storage Condition", "Kondisi Penyimpanan"),
    "field_route": ("Route of Administration", "Rute Pemberian"),
    "field_drug_product_manufacturer": ("Drug Product Manufacturer", "Produsen Produk Obat"),
    "field_manufacturing_site": ("Manufacturing Site", "Situs Manufaktur"),
    "field_drug_substance": ("Drug Substance", "Bahan Aktif Obat"),
    "field_substance": ("Substance", "Zat / Bahan"),
    "field_supplier": ("Supplier", "Pemasok"),
    "field_country": ("Country", "Negara"),
    "field_company": ("Company", "Perusahaan"),
    "field_sales_code": ("Sales Product Code", "Kode Produk Penjualan"),
    "field_product_id": ("Product ID", "ID Produk"),

    # ── Statuses ────────────────────────────────────────────────
    "status_commercial": ("Commercial", "Komersial"),
    "status_non_commercial": ("Non-commercial", "Non-komersial"),
    "status_discontinued": ("Discontinued", "Dihentikan"),
    "status_approved": ("Approved", "Disetujui"),
    "status_registered": ("Registered", "Terdaftar"),
    "status_in_process": ("In Process", "Dalam Proses"),
    "status_active": ("Active", "Aktif"),
    "status_inactive": ("Inactive", "Non-aktif"),

    # ── Action Buttons ──────────────────────────────────────────
    "btn_add": ("Add New", "Tambah Baru"),
    "btn_edit": ("Edit", "Ubah"),
    "btn_delete": ("Delete", "Hapus"),
    "btn_save": ("Save", "Simpan"),
    "btn_cancel": ("Cancel", "Batal"),
    "btn_filter": ("Filter", "Saring"),
    "btn_reset": ("Reset", "Reset"),
    "btn_search": ("Search", "Cari"),
    "btn_export": ("Export Data", "Ekspor Data"),
    "btn_import": ("Import Data", "Impor Data"),
    "btn_back": ("Back to List", "Kembali ke Daftar"),
    "btn_detail": ("View Details", "Lihat Rincian"),
    "btn_confirm": ("Confirm", "Terapkan"),
    "btn_select_all": ("Select All", "Pilih Semua"),

    # ── Table Headers & Pagination ──────────────────────────────
    "col_no": ("NO", "NO"),
    "col_brand": ("Product Brand", "Merek Produk"),
    "col_product_id": ("Product ID", "ID Produk"),
    "col_strength": ("Strength", "Kekuatan"),
    "col_pack_size": ("Pack Size", "Ukuran Kemasan"),
    "col_dosage_form": ("Dosage Form", "Bentuk Sediaan"),
    "col_license_no": ("License No. (NIE)", "Nomor Izin Edar (NIE)"),
    "col_regulatory_status": ("Regulatory Status", "Status Regulasi"),
    "col_commercial_status": ("Commercial Status", "Status Komersial"),
    "col_manufacturer": ("Manufacturer & Site", "Produsen & Situs"),
    "col_validity": ("Validity", "Masa Berlaku"),
    "col_status": ("Status", "Status"),
    "col_actions": ("Action", "Aksi"),
    "label_show": ("Show", "Tampilkan"),
    "label_entries": ("entries", "data"),
    "label_to": ("to", "sampai"),
    "label_of": ("of", "dari"),
    "label_results": ("results", "data"),
    "filter_by": ("Filter By", "Saring Berdasarkan"),
    "lbl_selected": ("selected", "dipilih"),
    "empty_state": ("No regulatory records found.", "Tidak ada data regulasi yang ditemukan."),
    "search_placeholder": ("Search by brand, NIE, product ID, manufacturer...", "Cari berdasarkan merek, NIE, ID produk, produsen..."),
    "tab_general": ("Product Identification", "Identifikasi Produk"),
    "tab_registration": ("Registration & Compliance", "Registrasi & Kepatuhan"),
    "tab_manufacturing": ("Manufacturing & Storage", "Manufaktur & Penyimpanan"),
    "tab_substances": ("Active Drug Substances", "Bahan Aktif Obat"),
}


PRODUCT_TYPES = [
    "Enteral Nutrition",
    "Infusion",
    "Injection",
    "Medical Device",
    "Parenteral Nutrition",
    "Therapeutic Drug",
]

COMMERCIAL_STATUSES = [
    "Commercial",
    "Non-commercial",
    "Discontinued",
]

REGULATORY_STATUSES = [
    "Approved",
    "Registered",
    "In Process",
]

ROUTES_OF_ADMINISTRATION = [
    "Inhalation",
    "Injection",
    "Intramuscular Injection",
    "Intravenous",
    "Irrigation",
    "Oral",
]

SHELF_LIVES = [
    "12 Months",
    "24 Months",
    "36 Months",
    "48 Months",
    "60 Months",
]

STORAGE_CONDITIONS = [
    "Store below 25°C",
    "Store below 30°C",
    "Store below 30°C, protect from light",
    "Do not freeze",
    "Store in airtight container",
    "Store in cool and dry place",
]

DOSAGE_FORMS = [
    "Capsule",
    "Extended release injectable suspension",
    "Film Coated Tablet",
    "Film-coated tablet",
    "Infusion",
    "Inhalation Solution",
    "Injection",
    "Irrigation",
    "Oral Powder for Drink",
    "Oral Solution",
    "Orally Disintegrating Tablet",
    "Processed food for medicinal purposes",
    "Sustained-release capsule",
    "Tablet",
    "Vented Wing Spike And Y-Injection Set ; 20 drops/ml",
]

PRODUCT_BRANDS = [
    "ABILIFY",
    "ABILIFY DISCMELT",
    "ABILIFY MAINTENA",
    "ASERING",
    "ASERING-5",
    "BFLUID",
    "BUSULFEX",
    "DELTYBA",
    "ICLUSIG",
    "JINARC",
    "KA-EN 1B",
    "KA-EN 3B",
    "MEPTIN",
    "MEPTIN MINI",
    "MEYLON 84-BP",
    "MUCOSTA",
    "OTSU - D5",
    "OTSU - D40",
    "OTSU - KCL 7,46",
    "OTSU - MANITOL 20",
    "OTSU - MGSO4 20",
    "OTSU - MGSO4 40",
    "OTSU - NS",
    "OTSU - WI",
    "OTSULIP 20%",
    "PARAFUSION",
    "PHYSIO 140",
    "PLETAAL",
    "PLETAAL SR",
    "PRO HES-130",
    "REXULTI",
    "SAMSCA",
    "UBIT",
]

SUBSTANCES = [
    "Acetyl Cysteine",
    "Alanine",
    "Arginine",
    "Arginine hydrochloride",
    "Aripiprazole",
    "Aripiprazole monohydrate, sterile",
    "Aspartic Acid",
    "Brexpiprazole",
    "Busulfan",
    "Cilostazol",
    "Delamanid",
    "Glucose",
    "Glycine",
    "Histidine",
    "Isoleucine",
    "Leucine",
    "Lysine Hydrochloride",
    "Magnesium Sulfate",
    "Methionine",
    "Phenylalanine",
    "Potassium Chloride",
    "Procaterol hydrochloride hydrate",
    "Proline",
    "Rebamipide",
    "Serine",
    "Sodium Chloride",
    "Sodium Lactate",
    "Threonine",
    "Tolvaptan",
    "Tryptophan",
    "Tyrosine",
    "Urea",
    "Valine",
]

KEY_COMPANIES = [
    {"code": "OI", "name": "PT Otsuka Indonesia", "shortname": "Otsuka Indonesia"},
    {"code": "OPF", "name": "Otsuka Pharmaceutical Factory Inc.", "shortname": "OPF"},
    {"code": "OPC", "name": "Otsuka Pharmaceutical Co., Ltd.", "shortname": "Otsuka Japan"},
    {"code": "TOP", "name": "Thai Otsuka Pharmaceutical Co., Ltd.", "shortname": "Thai Otsuka"},
    {"code": "WB", "name": "PT Widatra Bhakti", "shortname": "Widatra Bhakti"},
    {"code": "OPHK", "name": "Otsuka Pharmaceutical (H.K.) Ltd.", "shortname": "Otsuka HK"},
    {"code": "OPI", "name": "Otsuka Pharmaceutical India Pvt., Ltd.", "shortname": "Otsuka India"},
]

KEY_SITES = [
    ("PT Otsuka Indonesia", "Medical Device"),
    ("PT Otsuka Indonesia", "Non-betalactam Large Volume Injection (Plastic Bottle)"),
    ("PT Otsuka Indonesia", "Non-betalactam Tablet"),
    ("PT Otsuka Indonesia", "Plastic Ampoule Production Unit"),
    ("PT Otsuka Indonesia", "Soft Bag I Production Unit"),
    ("PT Otsuka Indonesia", "Soft Bag II Production Unit"),
    ("PT Otsuka Indonesia", "Special Medical Purpose Diet in Powder for Malnutrition"),
    ("Otsuka Pharmaceutical Co., Ltd.", "Saga"),
    ("Otsuka Pharmaceutical Co., Ltd.", "Second Tokushima"),
    ("Otsuka Pharmaceutical Co., Ltd.", "Tokushima Factory"),
    ("Otsuka Pharmaceutical Co., Ltd.", "Tokushima Itano Factory"),
    ("Otsuka Pharmaceutical Co., Ltd.", "Tokushima Wajiki Factory"),
    ("Otsuka Pharmaceutical Co., Ltd.", "Uji"),
    ("PT Widatra Bhakti", "Pabrik 1 - Line 3"),
    ("PT Widatra Bhakti", "Pabrik 2 - Unit 1"),
    ("PT Widatra Bhakti", "Pabrik 2 - Unit 2"),
]

MA_HOLDERS = [
    "PT Otsuka Indonesia",
    "Otsuka Pharmaceutical Factory Inc.",
    "Otsuka Pharmaceutical (H.K.) Ltd.",
    "Otsuka Pharmaceutical India Pvt., Ltd.",
    "Thai Otsuka Pharmaceutical Co., Ltd.",
]


class Command(BaseCommand):
    help = "Seed CMS Menu, Translations, Master Lookups, and Permissions for Regulatory Affairs Master List"

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Force overwrite of existing translation values and menu records",
        )

    def handle(self, *args, **options):
        force = options.get("force", False)

        self.stdout.write(self.style.MIGRATE_HEADING("================================================================================"))
        self.stdout.write(self.style.MIGRATE_HEADING("   SEEDER: REGULATORY AFFAIRS MASTER LIST (MENU, DATA, TRANSLATIONS, ROLES)    "))
        self.stdout.write(self.style.MIGRATE_HEADING("================================================================================"))

        with transaction.atomic():
            # ─────────────────────────────────────────────────────────────
            # 1. SEED MASTER LOOKUP DATA
            # ─────────────────────────────────────────────────────────────
            self.stdout.write(self.style.HTTP_INFO("\n[1/4] Seeding Master Lookups & References..."))

            self._seed_simple_lookup(ProductType, PRODUCT_TYPES, "Product Type", force)
            self._seed_simple_lookup(CommercialStatus, COMMERCIAL_STATUSES, "Commercial Status", force)
            self._seed_simple_lookup(RegulatoryStatus, REGULATORY_STATUSES, "Regulatory Status", force)
            self._seed_simple_lookup(RouteOfAdministration, ROUTES_OF_ADMINISTRATION, "Route of Administration", force)
            self._seed_simple_lookup(ShelfLife, SHELF_LIVES, "Shelf Life", force)
            self._seed_simple_lookup(StorageCondition, STORAGE_CONDITIONS, "Storage Condition", force)
            self._seed_simple_lookup(DosageForm, DOSAGE_FORMS, "Dosage Form", force)
            self._seed_simple_lookup(ProductBrand, PRODUCT_BRANDS, "Product Brand", force)
            self._seed_simple_lookup(Substance, SUBSTANCES, "Substance", force)

            # Key Companies
            comp_created = 0
            for item in KEY_COMPANIES:
                comp, created = Company.objects.get_or_create(
                    code=item["code"],
                    defaults={
                        "name": item["name"],
                        "shortname": item["shortname"],
                        "status": 1,
                        "deleted": False,
                    },
                )
                if created:
                    comp_created += 1
                elif force:
                    comp.name = item["name"]
                    comp.shortname = item["shortname"]
                    comp.status = 1
                    comp.deleted = False
                    comp.save()
            self.stdout.write(self.style.SUCCESS(f"  [+] Companies: {comp_created} created / {len(KEY_COMPANIES)} verified"))

            # Manufacturing Sites
            site_created = 0
            site_objects = {}
            for comp_name, site_name in KEY_SITES:
                site, created = ManufacturingSite.objects.get_or_create(
                    name=site_name,
                    defaults={"status": 1, "deleted": False},
                )
                if created:
                    site_created += 1
                elif force:
                    site.status = 1
                    site.deleted = False
                    site.save()
                site_objects[site_name] = site
            self.stdout.write(self.style.SUCCESS(f"  [+] Manufacturing Sites: {site_created} created / {len(KEY_SITES)} verified"))

            # Drug Product Manufacturers (Company + Site)
            mfr_created = 0
            for comp_name, site_name in KEY_SITES:
                comp = Company.objects.filter(name__iexact=comp_name, deleted=False).first()
                if not comp:
                    comp = Company.objects.filter(shortname__iexact=comp_name, deleted=False).first()
                site = site_objects.get(site_name)
                if comp and site:
                    mfr, created = ProductManufacturer.objects.get_or_create(
                        company=comp,
                        site=site,
                        defaults={"status": 1, "deleted": False},
                    )
                    if created:
                        mfr_created += 1
                    elif force:
                        mfr.status = 1
                        mfr.deleted = False
                        mfr.save()
            self.stdout.write(self.style.SUCCESS(f"  [+] Product Manufacturers: {mfr_created} created / {len(KEY_SITES)} verified"))

            # MA Holders
            mah_created = 0
            for comp_name in MA_HOLDERS:
                comp = Company.objects.filter(name__iexact=comp_name, deleted=False).first()
                if not comp:
                    comp = Company.objects.filter(shortname__iexact=comp_name, deleted=False).first()
                if comp:
                    mah, created = MAHolder.objects.get_or_create(
                        company=comp,
                        defaults={"name": comp.name, "status": 1, "deleted": False},
                    )
                    if created:
                        mah_created += 1
                    elif force:
                        mah.status = 1
                        mah.deleted = False
                        mah.save()
            self.stdout.write(self.style.SUCCESS(f"  [+] MA Holders: {mah_created} created / {len(MA_HOLDERS)} verified"))

            # ─────────────────────────────────────────────────────────────
            # 2. SEED TRANSLATIONS
            # ─────────────────────────────────────────────────────────────
            self.stdout.write(self.style.HTTP_INFO("\n[2/4] Seeding Translations (en / id)..."))

            trans_module, mod_created = TranslationModule.objects.get_or_create(
                code=TRANSLATION_MODULE_CODE,
                defaults={
                    "name": TRANSLATION_MODULE_NAME,
                    "description": TRANSLATION_MODULE_DESC,
                    "status": 1,
                    "deleted": False,
                },
            )
            if mod_created:
                self.stdout.write(self.style.SUCCESS(f"  [+] Created TranslationModule: {trans_module.name}"))
            elif force:
                trans_module.name = TRANSLATION_MODULE_NAME
                trans_module.description = TRANSLATION_MODULE_DESC
                trans_module.status = 1
                trans_module.save()

            keys_created = 0
            translations_updated = 0
            for key_str, (en_val, id_val) in TRANSLATION_KEYS.items():
                trans_key, key_created = TranslationKey.objects.get_or_create(
                    module=trans_module,
                    key=key_str,
                    defaults={
                        "name": en_val[:100],
                        "default_value": en_val,
                        "status": 1,
                        "deleted": False,
                    },
                )
                if key_created:
                    keys_created += 1

                for lang_code, text_val in [("en", en_val), ("id", id_val)]:
                    trans, t_created = Translation.objects.get_or_create(
                        translation_key=trans_key,
                        language=lang_code,
                        defaults={"value": text_val, "status": 1, "deleted": False},
                    )
                    if not t_created and force:
                        trans.value = text_val
                        trans.status = 1
                        trans.deleted = False
                        trans.save()
                        translations_updated += 1

            clear_translation_cache(TRANSLATION_MODULE_CODE)
            self.stdout.write(self.style.SUCCESS(f"  [+] Translations: {keys_created} new keys, {len(TRANSLATION_KEYS)} verified (cache cleared)"))

            # Also seed navigation phrases into 'menu_system' module
            menu_sys_mod, _ = TranslationModule.objects.get_or_create(
                code="menu_system",
                defaults={
                    "name": "Menu & Navigation System",
                    "description": "Translations for CMS and Navigation menus",
                    "status": 1,
                    "deleted": False,
                },
            )
            MENU_SYS_KEYS = {
                "Regulatory_Affair_Management": ("Regulatory Affair Management", "Manajemen Urusan Regulasi"),
                "Regulatory_Affairs": ("Regulatory Affairs", "Urusan Regulasi"),
                "Regulatory_Affairs_Master_List": ("Regulatory Affairs Master List", "Daftar Utama Urusan Regulasi"),
                "Master_List": ("Master List", "Daftar Master"),
                "Product_Master": ("Product Master", "Master Produk"),
                "Products": ("Products", "Produk"),
                "Product_Brands": ("Product Brands", "Merek Produk"),
                "Registrations": ("Registrations", "Registrasi"),
                "Drug_Substances": ("Drug Substances", "Bahan Aktif Obat"),
                "Suppliers": ("Suppliers", "Pemasok"),
                "Manufacturers_Sites": ("Manufacturers & Sites", "Produsen & Situs"),
                "Drug_Product_Manufacturers": ("Drug Product Manufacturers", "Produsen Produk Obat"),
                "Manufacturing_Sites": ("Manufacturing Sites", "Situs Manufaktur"),
                "MA_Holders": ("MA Holders", "Pemegang Izin Edar"),
                "Master_Data_Lookups": ("Master Data & Lookups", "Data Master & Spesifikasi"),
                "Dosage_Forms": ("Dosage Forms", "Bentuk Sediaan"),
                "Product_Types": ("Product Types", "Tipe Produk"),
                "Routes_of_Administration": ("Routes of Administration", "Rute Pemberian"),
                "Strengths": ("Strengths", "Kekuatan"),
                "Pack_Sizes": ("Pack Sizes", "Ukuran Kemasan"),
                "Shelf_Lives": ("Shelf Lives", "Masa Simpan"),
                "Storage_Conditions": ("Storage Conditions", "Kondisi Penyimpanan"),
                "Substances": ("Substances", "Zat Aktif"),
                "Regulatory_Statuses": ("Regulatory Statuses", "Status Regulasi"),
                "Commercial_Statuses": ("Commercial Statuses", "Status Komersial"),
            }
            menu_keys_created = 0
            for key_str, (en_val, id_val) in MENU_SYS_KEYS.items():
                m_key, mk_created = TranslationKey.objects.get_or_create(
                    module=menu_sys_mod,
                    key=key_str,
                    defaults={
                        "name": en_val[:100],
                        "default_value": en_val,
                        "status": 1,
                        "deleted": False,
                    },
                )
                if mk_created:
                    menu_keys_created += 1
                for lang_code, text_val in [("en", en_val), ("id", id_val)]:
                    m_trans, mt_created = Translation.objects.get_or_create(
                        translation_key=m_key,
                        language=lang_code,
                        defaults={"value": text_val, "status": 1, "deleted": False},
                    )
                    if not mt_created and force:
                        m_trans.value = text_val
                        m_trans.status = 1
                        m_trans.deleted = False
                        m_trans.save()
            clear_translation_cache("menu_system")
            self.stdout.write(self.style.SUCCESS(f"  [+] Menu System Translations: {menu_keys_created} new keys, {len(MENU_SYS_KEYS)} verified"))

            # ─────────────────────────────────────────────────────────────
            # 3. SEED CMS MENU SYSTEM
            # ─────────────────────────────────────────────────────────────
            self.stdout.write(self.style.HTTP_INFO("\n[3/4] Seeding CMS Application, Module, and Menu Items..."))

            # ApplicationList (RA)
            app_ra = (
                ApplicationList.objects.filter(code__iexact="RA").first()
                or ApplicationList.objects.filter(id=11).first()
                or ApplicationList.objects.filter(name__icontains="Regulatory").first()
            )
            if not app_ra:
                app_ra = ApplicationList.objects.create(
                    code="RA",
                    initial="RA",
                    name="Regulatory Affair Management",
                    shortname="Regulatory Affairs",
                    icon="nav-icon fas fa-file-medical",
                    order=11,
                    status=1,
                    deleted=False,
                )
                self.stdout.write(self.style.SUCCESS(f"  [+] Created ApplicationList: {app_ra.name} (Code: {app_ra.code})"))
            else:
                app_ra.status = 1
                app_ra.deleted = False
                if force:
                    app_ra.code = "RA"
                    app_ra.initial = "RA"
                    app_ra.name = "Regulatory Affair Management"
                    app_ra.shortname = "Regulatory Affairs"
                    app_ra.icon = "nav-icon fas fa-file-medical"
                app_ra.save()
                self.stdout.write(f"  [=] ApplicationList active: {app_ra.name} (ID: {app_ra.id})")

            # ModuleList (RA-ML)
            mod_ml = (
                ModuleList.objects.filter(application=app_ra, code__iexact="RA-ML").first()
                or ModuleList.objects.filter(application=app_ra, initial__iexact="ML").first()
                or ModuleList.objects.filter(application=app_ra, name__icontains="Master List").first()
            )
            if not mod_ml:
                mod_ml = ModuleList.objects.create(
                    application=app_ra,
                    initial="ML",
                    code="RA-ML",
                    name="Regulatory Affairs Master List",
                    shortname="Master List",
                    icon="nav-icon fas fa-clipboard-list",
                    order=1,
                    status=1,
                    deleted=False,
                )
                self.stdout.write(self.style.SUCCESS(f"  [+] Created ModuleList: {mod_ml.name} (Code: {mod_ml.code})"))
            else:
                mod_ml.status = 1
                mod_ml.deleted = False
                if force:
                    mod_ml.application = app_ra
                    mod_ml.initial = "ML"
                    mod_ml.code = "RA-ML"
                    mod_ml.name = "Regulatory Affairs Master List"
                    mod_ml.shortname = "Master List"
                    mod_ml.icon = "nav-icon fas fa-clipboard-list"
                mod_ml.save()
                self.stdout.write(f"  [=] ModuleList active: {mod_ml.name} (ID: {mod_ml.id})")

            # MenuItems Definition (Native Frontend Routes)
            primary_menus = [
                {
                    "code": "RA100",
                    "name": "Product Master",
                    "shortname": "Product Master",
                    "initial": "PM",
                    "icon": "nav-icon fas fa-file-prescription",
                    "url": "/regulatory/product-masters/",
                    "order": 1,
                },
                {
                    "code": "RA101",
                    "name": "Products",
                    "shortname": "Products",
                    "initial": "PRD",
                    "icon": "nav-icon fas fa-pills",
                    "url": "/regulatory/products/",
                    "order": 2,
                },
                {
                    "code": "RA102",
                    "name": "Product Brands",
                    "shortname": "Product Brands",
                    "initial": "BRD",
                    "icon": "nav-icon fas fa-trademark",
                    "url": "/regulatory/brands/",
                    "order": 3,
                },
                {
                    "code": "RA103",
                    "name": "Registrations",
                    "shortname": "Registrations",
                    "initial": "REG",
                    "icon": "nav-icon fas fa-certificate",
                    "url": "/regulatory/registrations/",
                    "order": 4,
                },
                {
                    "code": "RA104",
                    "name": "Drug Substances",
                    "shortname": "Drug Substances",
                    "initial": "DSUB",
                    "icon": "nav-icon fas fa-flask",
                    "url": "/regulatory/drug-substances/",
                    "order": 5,
                },
                {
                    "code": "RA105",
                    "name": "Suppliers",
                    "shortname": "Suppliers",
                    "initial": "SUP",
                    "icon": "nav-icon fas fa-truck-loading",
                    "url": "/regulatory/suppliers/",
                    "order": 6,
                },
            ]

            # Manufacturers & Sites Group (Parent)
            mfr_group_def = {
                "code": "RA110",
                "name": "Manufacturers & Sites",
                "shortname": "Manufacturers & Sites",
                "initial": "MFRG",
                "icon": "nav-icon fas fa-industry",
                "url": "#",
                "order": 7,
            }
            mfr_children = [
                {
                    "code": "RA111",
                    "name": "Drug Product Manufacturers",
                    "shortname": "Manufacturers",
                    "initial": "MFR",
                    "icon": "nav-icon fas fa-industry",
                    "url": "/regulatory/manufacturers/",
                    "order": 1,
                },
                {
                    "code": "RA112",
                    "name": "Manufacturing Sites",
                    "shortname": "Sites",
                    "initial": "SITE",
                    "icon": "nav-icon fas fa-warehouse",
                    "url": "/regulatory/sites/",
                    "order": 2,
                },
                {
                    "code": "RA113",
                    "name": "MA Holders",
                    "shortname": "MA Holders",
                    "initial": "MAH",
                    "icon": "nav-icon fas fa-id-card",
                    "url": "/regulatory/ma-holders/",
                    "order": 3,
                },
            ]

            # Master Data & Lookups Group (Parent)
            lookup_group_def = {
                "code": "RA120",
                "name": "Master Data & Lookups",
                "shortname": "Master Data & Lookups",
                "initial": "LKPG",
                "icon": "nav-icon fas fa-sliders-h",
                "url": "#",
                "order": 8,
            }
            lookup_children = [
                {
                    "code": "RA121",
                    "name": "Dosage Forms",
                    "shortname": "Dosage Forms",
                    "initial": "DFORM",
                    "icon": "nav-icon fas fa-capsules",
                    "url": "/regulatory/dosage-forms/",
                    "order": 1,
                },
                {
                    "code": "RA122",
                    "name": "Product Types",
                    "shortname": "Product Types",
                    "initial": "PTYPE",
                    "icon": "nav-icon fas fa-shapes",
                    "url": "/regulatory/product-types/",
                    "order": 2,
                },
                {
                    "code": "RA123",
                    "name": "Routes of Administration",
                    "shortname": "Routes",
                    "initial": "ROUTE",
                    "icon": "nav-icon fas fa-route",
                    "url": "/regulatory/routes/",
                    "order": 3,
                },
                {
                    "code": "RA124",
                    "name": "Strengths",
                    "shortname": "Strengths",
                    "initial": "STR",
                    "icon": "nav-icon fas fa-weight-hanging",
                    "url": "/regulatory/strengths/",
                    "order": 4,
                },
                {
                    "code": "RA125",
                    "name": "Pack Sizes",
                    "shortname": "Pack Sizes",
                    "initial": "PSIZE",
                    "icon": "nav-icon fas fa-box",
                    "url": "/regulatory/pack-sizes/",
                    "order": 5,
                },
                {
                    "code": "RA126",
                    "name": "Shelf Lives",
                    "shortname": "Shelf Lives",
                    "initial": "SLIFE",
                    "icon": "nav-icon fas fa-hourglass-half",
                    "url": "/regulatory/shelf-lives/",
                    "order": 6,
                },
                {
                    "code": "RA127",
                    "name": "Storage Conditions",
                    "shortname": "Storage Conditions",
                    "initial": "SCOND",
                    "icon": "nav-icon fas fa-temperature-low",
                    "url": "/regulatory/storage-conditions/",
                    "order": 7,
                },
                {
                    "code": "RA128",
                    "name": "Substances",
                    "shortname": "Substances",
                    "initial": "SUBST",
                    "icon": "nav-icon fas fa-vial",
                    "url": "/regulatory/substances/",
                    "order": 8,
                },
                {
                    "code": "RA129",
                    "name": "Regulatory Statuses",
                    "shortname": "Regulatory Statuses",
                    "initial": "RSTAT",
                    "icon": "nav-icon fas fa-check-circle",
                    "url": "/regulatory/regulatory-statuses/",
                    "order": 9,
                },
                {
                    "code": "RA130",
                    "name": "Commercial Statuses",
                    "shortname": "Commercial Statuses",
                    "initial": "CSTAT",
                    "icon": "nav-icon fas fa-chart-line",
                    "url": "/regulatory/commercial-statuses/",
                    "order": 10,
                },
            ]

            created_menus = []

            # Create Primary Menus
            for item in primary_menus:
                menu_obj = self._upsert_menu(app_ra, mod_ml, None, item, force)
                created_menus.append(menu_obj)

            # Create Manufacturers Group & Children
            mfr_parent = self._upsert_menu(app_ra, mod_ml, None, mfr_group_def, force)
            created_menus.append(mfr_parent)
            for child in mfr_children:
                child_obj = self._upsert_menu(app_ra, mod_ml, mfr_parent, child, force)
                created_menus.append(child_obj)

            # Create Lookups Group & Children
            lookup_parent = self._upsert_menu(app_ra, mod_ml, None, lookup_group_def, force)
            created_menus.append(lookup_parent)
            for child in lookup_children:
                child_obj = self._upsert_menu(app_ra, mod_ml, lookup_parent, child, force)
                created_menus.append(child_obj)

            self.stdout.write(self.style.SUCCESS(f"  [+] CMS Menu Items: {len(created_menus)} verified & active."))

            # ─────────────────────────────────────────────────────────────
            # 4. SEED GROUP, ROLE & PERMISSIONS
            # ─────────────────────────────────────────────────────────────
            self.stdout.write(self.style.HTTP_INFO("\n[4/4] Seeding Regulatory Affairs Group, Role & CMS Permissions..."))

            # Group: "Regulatory Affairs"
            group, grp_created = Group.objects.get_or_create(name="Regulatory Affairs")
            if grp_created:
                self.stdout.write(self.style.SUCCESS(f"  [+] Created Group: {group.name}"))
            else:
                self.stdout.write(f"  [=] Group exists: {group.name}")

            # Assign all regulatory model permissions to the group
            reg_content_types = ContentType.objects.filter(app_label="regulatory")
            reg_perms = Permission.objects.filter(content_type__in=reg_content_types)
            group.permissions.set(reg_perms)
            self.stdout.write(self.style.SUCCESS(f"  [+] Assigned {reg_perms.count()} permissions to Group '{group.name}'"))

            # Role: "Regulatory Affairs"
            role, role_created = Role.objects.get_or_create(
                name="Regulatory Affairs",
                defaults={
                    "code": "ROLE-RA",
                    "initial": "RA",
                    "shortname": "Regulatory Affairs",
                    "status": 1,
                    "deleted": False,
                },
            )
            if role_created:
                self.stdout.write(self.style.SUCCESS(f"  [+] Created Role: {role.name}"))
            else:
                self.stdout.write(f"  [=] Role exists: {role.name}")

            # Connect Role to Group
            role.group.add(group)

            # CMSPermission for Role
            cms_perm, perm_created = CMSPermission.objects.get_or_create(
                role=role,
                status=1,
                defaults={
                    "apps_state": PermissionState.ALLOW,
                    "mods_state": PermissionState.ALLOW,
                    "menu_state": PermissionState.ALLOW,
                },
            )
            cms_perm.apps_state = PermissionState.ALLOW
            cms_perm.mods_state = PermissionState.ALLOW
            cms_perm.menu_state = PermissionState.ALLOW
            cms_perm.status = 1
            cms_perm.deleted = False
            cms_perm.save()

            # Link Application, Module, and Menu items to CMSPermission
            cms_perm.application.add(app_ra)
            cms_perm.module.add(mod_ml)
            for m in created_menus:
                cms_perm.menu.add(m)

            self.stdout.write(self.style.SUCCESS(f"  [+] CMSPermission configured for Role '{role.name}' (App: {app_ra.name}, Mod: {mod_ml.name}, Menus: {len(created_menus)})"))

            clear_has_access_cache()
            self.stdout.write(self.style.SUCCESS("  [+] Cleared sidebar access cache (clear_has_access_cache)"))

        self.stdout.write(self.style.MIGRATE_HEADING("\n================================================================================"))
        self.stdout.write(self.style.SUCCESS("   SUCCESS: REGULATORY AFFAIRS MASTER LIST SEEDING COMPLETED!                  "))
        self.stdout.write(self.style.MIGRATE_HEADING("================================================================================\n"))

    def _seed_simple_lookup(self, model_class, items, label_name, force):
        created_cnt = 0
        for item_name in items:
            obj, created = model_class.objects.get_or_create(
                name=item_name,
                defaults={"status": 1, "deleted": False},
            )
            if created:
                created_cnt += 1
            elif force:
                obj.status = 1
                obj.deleted = False
                obj.save()
        self.stdout.write(self.style.SUCCESS(f"  [+] {label_name}: {created_cnt} created / {len(items)} verified"))

    def _upsert_menu(self, app, mod, parent, menu_dict, force):
        menu, created = MenuItem.objects.get_or_create(
            code=menu_dict["code"],
            defaults={
                "name": menu_dict["name"],
                "shortname": menu_dict["shortname"],
                "initial": menu_dict.get("initial", ""),
                "application": app,
                "module": mod,
                "parent": parent,
                "icon": menu_dict.get("icon", "nav-icon fas fa-circle"),
                "url": menu_dict.get("url", "#"),
                "order": menu_dict.get("order", 0),
                "status": 1,
                "deleted": False,
            },
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f"  [+] Menu Item created : {menu.name} ({menu.url})"))
        else:
            menu.name = menu_dict["name"]
            menu.shortname = menu_dict["shortname"]
            menu.initial = menu_dict.get("initial", "")
            menu.application = app
            menu.module = mod
            menu.parent = parent
            menu.icon = menu_dict.get("icon", "nav-icon fas fa-circle")
            menu.url = menu_dict.get("url", "#")
            menu.order = menu_dict.get("order", 0)
            menu.status = 1
            menu.deleted = False
            menu.save()
            if force:
                self.stdout.write(self.style.SUCCESS(f"  [^] Menu Item synced (force) : {menu.name} ({menu.url})"))
            else:
                self.stdout.write(f"  [=] Menu Item verified & synced: {menu.name} ({menu.url})")
        return menu
