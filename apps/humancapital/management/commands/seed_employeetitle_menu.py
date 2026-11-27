# ╔════════════════════════════════════════════════════════════╗
# ║  Name: seed_employeetitle_menu.py                          ║
# ║  Type: Management Command                                  ║
# ║  Purpose: Seed CMS Menu structure & navigation for         ║
# ║           Human Capital -> HR Core -> Employee Level       ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/management/commands/              ║
# ║        seed_employeetitle_menu.py                          ║
# ║  Created: 2026-10-20 by HiveForest                         ║
# ║  Updates: 2026-10-20 - Initial implementation              ║
# ╚════════════════════════════════════════════════════════════╝

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from apps.cms.models import ApplicationList, ModuleList, MenuItem
from apps.base.models.permission_models import CMSPermission
from apps.base.models.translation_models import TranslationModule, TranslationKey, Translation
from apps.base.utils.translation_utils import clear_translation_cache
from apps.base.context_processors import clear_has_access_cache


class Command(BaseCommand):
    help = "Seed CMS Menu structure for Human Capital -> HR Core -> Employee Level"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding Employee Level Menu & Navigation..."))

        with transaction.atomic():
            # ── 1. Application: Human Capital Development (HC) ─────────────
            app_hc = ApplicationList.objects.filter(code="HC", deleted=False).first()
            if not app_hc:
                app_hc = ApplicationList.objects.filter(name__icontains="Human Capital", deleted=False).first()
            if not app_hc:
                self.stdout.write(self.style.ERROR("[-] Application 'Human Capital Development' (HC) not found!"))
                return

            self.stdout.write(self.style.SUCCESS(f"[+] Found Application: {app_hc.name} (ID: {app_hc.id}, Code: {app_hc.code})"))

            # ── 2. Module: HR Core ─────────────────────────────────────────
            mod_core, created_mod = ModuleList.objects.get_or_create(
                application=app_hc,
                code="HC-CORE",
                defaults={
                    "name": "HR Core",
                    "shortname": "HR Core",
                    "initial": "CORE",
                    "icon": "fas fa-users-cog",
                    "order": 5,
                    "status": 1,
                    "deleted": False,
                }
            )
            if not created_mod:
                mod_core.name = "HR Core"
                mod_core.shortname = "HR Core"
                mod_core.initial = "CORE"
                mod_core.icon = "fas fa-users-cog"
                mod_core.status = 1
                mod_core.deleted = False
                mod_core.save()
                self.stdout.write(f"[=] Updated Module: {mod_core.name} ({mod_core.code})")
            else:
                self.stdout.write(self.style.SUCCESS(f"[+] Created Module: {mod_core.name} ({mod_core.code})"))

            # ── 3. MenuItem: Employee Level ────────────────────────────────
            menu_item, created_menu = MenuItem.objects.get_or_create(
                url="/humancapital/employeetitle/",
                defaults={
                    "application": app_hc,
                    "module": mod_core,
                    "code": "HC-CORE-EMPLVL",
                    "name": "Employee Level",
                    "shortname": "Employee Level",
                    "initial": "EMPLVL",
                    "icon": "fas fa-layer-group",
                    "order": 1,
                    "status": 1,
                    "deleted": False,
                }
            )
            if not created_menu:
                menu_item.application = app_hc
                menu_item.module = mod_core
                menu_item.code = "HC-CORE-EMPLVL"
                menu_item.name = "Employee Level"
                menu_item.shortname = "Employee Level"
                menu_item.initial = "EMPLVL"
                menu_item.icon = "fas fa-layer-group"
                menu_item.status = 1
                menu_item.deleted = False
                menu_item.save()
                self.stdout.write(f"[=] Updated Menu: {menu_item.name} -> {menu_item.url}")
            else:
                self.stdout.write(self.style.SUCCESS(f"[+] Created Menu: {menu_item.name} -> {menu_item.url}"))

            # ── 4. Seed Navigation Translations into 'menu_system' ─────────
            menu_sys_mod, _ = TranslationModule.objects.get_or_create(
                code="menu_system",
                defaults={
                    "name": "Menu & Navigation System",
                    "description": "Translations for CMS and Navigation menus",
                    "status": 1,
                    "deleted": False,
                }
            )
            MENU_SYS_KEYS = {
                "Human_Capital": ("Human Capital", "Modal Insani"),
                "Human_Capital_Development": ("Human Capital Development", "Pengembangan Modal Insani"),
                "HR_Core": ("HR Core", "SDM Inti"),
                "Employee_Level": ("Employee Level", "Level Karyawan"),
                "Employee_Title": ("Employee Title", "Jabatan Karyawan"),
            }
            for key_str, (en_val, id_val) in MENU_SYS_KEYS.items():
                m_key, _ = TranslationKey.objects.get_or_create(
                    module=menu_sys_mod,
                    key=key_str,
                    defaults={
                        "default_value": en_val,
                        "status": 1,
                        "deleted": False,
                    }
                )
                Translation.objects.update_or_create(
                    translation_key=m_key,
                    language="en",
                    defaults={"value": en_val, "status": 1, "deleted": False}
                )
                Translation.objects.update_or_create(
                    translation_key=m_key,
                    language="id",
                    defaults={"value": id_val, "status": 1, "deleted": False}
                )
            clear_translation_cache("menu_system")
            self.stdout.write(self.style.SUCCESS("[+] Seeded menu translations into 'menu_system' module."))

            # ── 5. Attach to CMSPermission Roles ───────────────────────────
            hc_perms = CMSPermission.objects.filter(
                Q(application=app_hc) |
                Q(role__name__icontains="Administrator") |
                Q(role__name__icontains="Human Capital"),
                deleted=False
            ).distinct()

            perm_count = 0
            for perm in hc_perms:
                perm.module.add(mod_core)
                perm.menu.add(menu_item)
                perm_count += 1

            self.stdout.write(self.style.SUCCESS(f"[+] Granted CMSPermission access to {perm_count} roles/permissions."))

            # ── 6. Invalidate Sidebar Access Cache ─────────────────────────
            clear_has_access_cache()
            self.stdout.write(self.style.SUCCESS("[+] Cleared sidebar access cache (clear_has_access_cache)."))

        self.stdout.write(self.style.SUCCESS("Employee Level menu seeding completed successfully!"))
