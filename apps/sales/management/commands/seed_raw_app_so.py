# ╔════════════════════════════════════════════════════════════╗
# ║  Name: seed_raw_app_so                                      ║
# ║  Type: Command                                             ║
# ║  Purpose: Seed CMS Menu, Permissions, & Translations       ║
# ║           for Raw APP-SO in Sales Module                   ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/sales/management/commands/seed_raw_app_so.py    ║
# ║  Created: 2026-10-15 by Antigravity                        ║
# ║  Updates: Initial creation                                 ║
# ╚════════════════════════════════════════════════════════════╝
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.cms.models.app_managers_models import ApplicationList
from apps.cms.models.module_managers_models import ModuleList
from apps.cms.models.menu_system_models import MenuItem
from apps.base.models.permission_models import CMSPermission, Role
from apps.base.models.translation_models import (
    TranslationModule,
    TranslationKey,
    Translation,
)
from apps.base.utils.translation_utils import clear_translation_cache


RAW_APP_SO_TRANSLATIONS = {
    "page_title": ("Raw APP-SO", "Raw APP-SO"),
    "col_name": ("Invoice / Code", "No. Faktur / Kode"),
    "col_tanggal": ("Date", "Tanggal"),
    "col_kode_produk": ("Product Code", "Kode Produk"),
    "col_produk": ("Product Name", "Nama Produk"),
    "col_branch": ("Branch", "Cabang"),
    "col_outlet": ("Outlet", "Outlet"),
    "col_alamat_outlet": ("Outlet Address", "Alamat Outlet"),
    "col_qty": ("QTY", "QTY"),
    "col_faktor_kali": ("X Factor", "Faktor Kali"),
    "col_hjp": ("HJP", "HJP"),
    "col_hna": ("HNA", "HNA"),
    "col_harga": ("Price", "Harga"),
    "col_whse": ("WHSE", "Gudang (WHSE)"),
    "col_tanggal_expired": ("Expired Date", "Tanggal Kadaluarsa"),
    "col_sector": ("Sector", "Sektor"),
}


class Command(BaseCommand):
    help = "Seed CMS Menu, Permissions, and Multi-language Translations for Raw APP-SO"

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Force update existing menu items and translations.",
        )

    def handle(self, *args, **options):
        force = options.get("force", False)
        self.stdout.write(self.style.NOTICE("=== Seeding Raw APP-SO Menu & Translations ==="))

        with transaction.atomic():
            # 1. CMS Application & Module Lookup
            app = (
                ApplicationList.objects.filter(code="SM").first()
                or ApplicationList.objects.filter(name__icontains="Sales").first()
            )
            if not app:
                self.stdout.write(self.style.ERROR("[-] Sales application not found."))
                return

            module = (
                ModuleList.objects.filter(application=app, code="SM-Sales").first()
                or ModuleList.objects.filter(application=app, name__icontains="Sales Module").first()
            )
            if not module:
                self.stdout.write(self.style.ERROR("[-] Sales Module not found."))
                return

            # 2. Seed MenuItem
            menu_code = "SM905"
            menu_url = "/sales/sales-module/raw-app-so"
            menu, created = MenuItem.objects.get_or_create(
                code=menu_code,
                defaults={
                    "name": "Raw APP-SO",
                    "shortname": "Raw APP-SO",
                    "initial": "RawAPPSO",
                    "application": app,
                    "module": module,
                    "icon": "fas fa-server module-icon",
                    "url": menu_url,
                    "order": 4,
                    "status": 1,
                    "deleted": False,
                },
            )

            if created:
                self.stdout.write(self.style.SUCCESS(f"  [+] Menu Item created: {menu.name} ({menu_url})"))
            else:
                if force or menu.deleted or menu.status != 1 or menu.url != menu_url:
                    menu.name = "Raw APP-SO"
                    menu.shortname = "Raw APP-SO"
                    menu.initial = "RawAPPSO"
                    menu.application = app
                    menu.module = module
                    menu.icon = "fas fa-server module-icon"
                    menu.url = menu_url
                    menu.order = 4
                    menu.status = 1
                    menu.deleted = False
                    menu.save()
                    self.stdout.write(self.style.SUCCESS(f"  [*] Menu Item updated: {menu.name}"))
                else:
                    self.stdout.write(self.style.NOTICE(f"  [-] Menu Item already exists: {menu.name}"))

            # 3. Assign to CMSPermission (copying permissions from Raw APL-SO / SM904)
            ref_menu = MenuItem.objects.filter(code="SM904").first()
            if ref_menu:
                ref_perms = CMSPermission.objects.filter(menu=ref_menu)
                for perm in ref_perms:
                    perm.menu.add(menu)
                    self.stdout.write(self.style.SUCCESS(f"  [+] Added menu to CMSPermission: {perm.name}"))

            # Also ensure System Administrator role has access
            sysadmin_role = Role.objects.filter(name__icontains="System Administrator").first()
            if sysadmin_role:
                admin_perm = CMSPermission.objects.filter(role=sysadmin_role).first()
                if admin_perm:
                    admin_perm.menu.add(menu)

            # 4. Seed Translations
            trans_mod, _ = TranslationModule.objects.get_or_create(
                code="raw_app_so",
                defaults={"name": "Raw APP-SO", "description": "Translations for Raw APP-SO module"},
            )

            created_keys = 0
            updated_trans = 0

            for key, (en_val, id_val) in RAW_APP_SO_TRANSLATIONS.items():
                tkey, tkey_created = TranslationKey.objects.get_or_create(
                    module=trans_mod,
                    key=key,
                    defaults={"name": key, "default_value": en_val},
                )
                if tkey_created:
                    created_keys += 1

                for lang_code, text_val in [("en", en_val), ("id", id_val)]:
                    t_obj, t_created = Translation.objects.get_or_create(
                        translation_key=tkey,
                        language=lang_code,
                        defaults={"name": f"{key} ({lang_code})", "value": text_val},
                    )
                    if not t_created and force:
                        t_obj.value = text_val
                        t_obj.save()
                        updated_trans += 1

            self.stdout.write(self.style.SUCCESS(f"  [+] Translations seeded: {len(RAW_APP_SO_TRANSLATIONS)} keys processed."))

        # Clear cache so changes reflect instantly in portal
        clear_translation_cache("raw_app_so")
        self.stdout.write(self.style.SUCCESS("[✓] Raw APP-SO seeding completed successfully."))
