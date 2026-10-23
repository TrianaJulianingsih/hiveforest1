from django.views.generic import TemplateView

from apps.base.mixins import ConsoleStaffRequiredMixin
from apps.base.models import CMSPermission, Role
from apps.base.utils.console_i18n_utils import ct
from apps.cms.models import ApplicationList, MenuItem, ModuleList


class AccessMatrix(ConsoleStaffRequiredMixin, TemplateView):
    """Read-only Application -> Module -> Menu tree showing which active
    roles currently grant each menu. Editing access still happens on the
    Role screen (Role.save -> RoleAccessForm) — this is an audit/overview
    view only, since the schema has no per-action (CRUD) granularity to edit.
    """

    template_name = "base/access/access_matrix.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # One query for every (menu, role) grant instead of one per permission.
        grants = CMSPermission.menu.through.objects.filter(
            cmspermission__deleted=False,
            cmspermission__apps_state="allow",
            cmspermission__mods_state="allow",
            cmspermission__menu_state="allow",
            cmspermission__role__deleted=False,
            cmspermission__role__status=1,
        ).values_list("menuitem_id", "cmspermission__role__name")
        menu_roles = {}
        for menu_id, role_name in grants:
            menu_roles.setdefault(menu_id, set()).add(role_name)

        # Only the columns the tree shows; MenuItem rows carry large text fields.
        applications = list(
            ApplicationList.objects.filter(deleted=False, status=1).only("pk", "name", "code").order_by("order", "name")
        )
        modules = list(
            ModuleList.objects.filter(deleted=False, status=1).only("pk", "name", "code", "application_id").order_by("order", "name")
        )
        menus = list(
            MenuItem.objects.filter(deleted=False, status=1)
            .only("pk", "name", "code", "application_id", "module_id").order_by("order", "name")
        )

        modules_by_app = {}
        for mod in modules:
            modules_by_app.setdefault(mod.application_id, []).append(mod)

        menus_by_module = {}
        menus_by_app_no_module = {}
        for menu in menus:
            if menu.module_id:
                menus_by_module.setdefault(menu.module_id, []).append(menu)
            else:
                menus_by_app_no_module.setdefault(menu.application_id, []).append(menu)

        def build_menu_entry(menu):
            roles = sorted(menu_roles.get(menu.id, []))
            return {"menu": menu, "roles": roles, "role_count": len(roles)}

        tree = []
        total_granted = 0
        for app in applications:
            app_modules = []
            app_menu_count = 0
            app_granted_count = 0
            for mod in modules_by_app.get(app.id, []):
                mod_menu_entries = [build_menu_entry(m) for m in menus_by_module.get(mod.id, [])]
                app_menu_count += len(mod_menu_entries)
                app_granted_count += sum(1 for e in mod_menu_entries if e["role_count"])
                app_modules.append({"module": mod, "menus": mod_menu_entries})

            ungrouped_entries = [build_menu_entry(m) for m in menus_by_app_no_module.get(app.id, [])]
            app_menu_count += len(ungrouped_entries)
            app_granted_count += sum(1 for e in ungrouped_entries if e["role_count"])

            tree.append({
                "application": app,
                "modules": app_modules,
                "ungrouped_menus": ungrouped_entries,
                "menu_count": app_menu_count,
                "granted_count": app_granted_count,
            })
            total_granted += app_granted_count

        total_menus = len(menus)

        context.update({
            "page_title": "HiveForest | " + ct("Access Matrix"),
            "tree": tree,
            "total_applications": len(applications),
            "total_modules": len(modules),
            "total_menus": total_menus,
            "unassigned_menus": total_menus - total_granted,
            "active_roles_count": Role.objects.filter(deleted=False, status=1).count(),
        })
        return context
