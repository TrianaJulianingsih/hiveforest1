import datetime

from django.contrib import messages
from django.contrib.auth.models import Group, User
from django.db import transaction
from django.db.models import Case, CharField, Count, IntegerField, Min, OuterRef, Prefetch, Q, Subquery, Value, When
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.dateformat import format as date_format
from django.utils.http import urlencode
from apps.base.utils.console_i18n_utils import ct_lazy as _
from django.views import View
from django.views.generic import TemplateView

from apps.base.utils.console_nav_utils import safe_next
from apps.base.utils.data_scope_utils import (
    role_scope_log_data, role_scope_summary, role_scopes, save_role_scopes, scope_state_choices,
)
from apps.base.datatable.views_datatable import AjaxDatatable, ordered_by_column
from apps.base.forms.role_forms import RoleAccessForm, RoleForm, next_role_code
from apps.base.mixins import ConsoleStaffRequiredMixin, SystemLogMixin
from apps.base.models import CMSPermission, Role
from apps.base.models.system_log_models import LogAction
from apps.base.models.utils_models import get_nested_attr
from apps.base.views.generic_views import SoftDelete
from apps.base.services.system_log_service import get_changes
from apps.base.views.user_console_views import LOG_MODULE, summarize_role_access
from apps.cms.models import ApplicationList, MenuItem, ModuleList

PH = "Use | splitter"
STATUS_OPTS = [
    {"value": "", "label": "All"},
    {"value": "Active", "label": "Active"},
    {"value": "Inactive", "label": "Inactive"},
    {"value": "__blank__", "label": "Not Set"},
]


class RoleThis:
    namespace = "base"
    model = Role
    url_list = "role_list"
    columns = [
        {"index": 1, "name": "id", "label": "ID", "field": "id", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 2, "name": "code", "label": "Code", "field": "code", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 3, "name": "name", "label": "Role Name", "field": "name", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 4, "name": "initial", "label": "Initial", "field": "initial", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 5, "name": "shortname", "label": "Shortname", "field": "shortname", "type": "text", "placeholder": PH, "searchable": True, "lookup": "icontains"},
        {"index": 6, "name": "status", "label": "Status", "field": "status_label", "type": "dropdown", "searchable": True, "lookup": "iexact", "options": STATUS_OPTS},
    ]


class RoleList(ConsoleStaffRequiredMixin, TemplateView):
    template_name = "base/role/role_list.html"
    login_url = reverse_lazy("login")
    columns = RoleThis.columns

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        roles = Role.objects.filter(deleted=False)
        context.update({
            "page_title": "HiveForest | " + _("Roles"),
            "add_url": reverse_lazy("role_create"),
            "total_roles": roles.count(),
            "active_roles": roles.filter(status=1).count(),
            "users_covered": User.objects.filter(Q(role__in=roles) | Q(groups__role__in=roles)).distinct().count(),
            "groups_linked": Group.objects.filter(role__in=roles).distinct().count(),
        })
        return context


class RoleAjax(ConsoleStaffRequiredMixin, AjaxDatatable):
    login_url = reverse_lazy("login")
    model = RoleThis.model
    prefetch = (Prefetch("group", queryset=Group.objects.order_by("name").only("pk", "name")),)
    annotate = {
        "status_label": Case(
            When(status=1, then=Value("Active")),
            When(status=0, then=Value("Inactive")),
            default=Value(""),
            output_field=CharField(),
        )
    }
    # Matches the rendered <table> columns in role_list.html/role_list.js:
    # Role Name & Code | Initial | Shortname | Functional Group | Linked Users
    # (both unsortable — M2M-derived) | Status | Actions (unsortable).
    js_order_fields = ["name", "initial", "shortname", "first_group", "linked_users", "status_label", None]

    def dispatch(self, request, *args, **kwargs):
        self.columns = RoleList.columns
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        # Effective holders = direct users + members of the role's groups.
        holders = (
            User.objects.filter(Q(role=OuterRef("pk")) | Q(groups__role=OuterRef("pk")))
            .order_by().annotate(_g=Value(1)).values("_g")
            .annotate(n=Count("pk", distinct=True)).values("n")[:1]
        )
        return super().get_queryset().annotate(
            first_group=Min("group__name"),
            linked_users=Coalesce(Subquery(holders, output_field=IntegerField()), Value(0)),
        )

    def get_order_field(self, request):
        return ordered_by_column(request, self.js_order_fields, "name")

    def apply_column_filters(self, qs, request):
        # Status toggle searches table column 5; the base class maps indexes to RoleList.columns, which don't line up.
        status = request.GET.get("columns[5][search][value]", "").strip()
        if status == "Active":
            return qs.filter(status=1)
        if status == "Inactive":
            return qs.filter(status=0)
        return qs

    def format_row(self, obj):
        row = {}
        for col in self.columns:
            field = col["field"]
            key = col.get("name", field)
            try:
                value = get_nested_attr(obj, field, "")
            except Exception:
                value = ""
            if isinstance(value, (datetime.date, datetime.datetime)):
                value = date_format(value, "Y-m-d")
            elif hasattr(obj, f"get_{field}_display"):
                value = getattr(obj, f"get_{field}_display")()
            row[key] = str(value) if value is not None else ""
        groups = [g.name for g in obj.group.all()]
        row["groups"] = groups[:2]
        row["group_total"] = len(groups)
        row["user_count"] = obj.linked_users
        return row


def build_access_tree(selected_apps=(), selected_mods=(), selected_menus=()):
    """Application -> Module -> Menu checkbox tree for the Role form's Access
    panel (matches the Visily role-management mockup's expandable checklist,
    unlike the read-only Access Matrix screen which is a separate view)."""
    selected_apps = set(selected_apps)
    selected_mods = set(selected_mods)
    selected_menus = set(selected_menus)

    # Only the columns the tree renders; these tables carry large text fields.
    applications = ApplicationList.objects.filter(deleted=False, status=1).only("pk", "name", "code").order_by("order", "name")
    modules = ModuleList.objects.filter(deleted=False, status=1).only("pk", "name", "code", "application_id").order_by("order", "name")
    menus = MenuItem.objects.filter(deleted=False, status=1).only("pk", "name", "code", "application_id", "module_id").order_by("order", "name")

    modules_by_app = {}
    for mod in modules:
        modules_by_app.setdefault(mod.application_id, []).append(mod)

    menus_by_module = {}
    menus_by_app_ungrouped = {}
    for menu in menus:
        if menu.module_id:
            menus_by_module.setdefault(menu.module_id, []).append(menu)
        else:
            menus_by_app_ungrouped.setdefault(menu.application_id, []).append(menu)

    def menu_entry(menu):
        return {"menu": menu, "checked": menu.id in selected_menus}

    tree = []
    total_items = 0
    total_checked = 0
    for app in applications:
        app_modules = []
        app_total = 0
        app_checked = 0
        for mod in modules_by_app.get(app.id, []):
            mod_menu_entries = [menu_entry(m) for m in menus_by_module.get(mod.id, [])]
            mod_checked_count = sum(1 for e in mod_menu_entries if e["checked"])
            app_total += len(mod_menu_entries)
            app_checked += mod_checked_count
            app_modules.append({
                "module": mod,
                "checked": mod.id in selected_mods,
                "menus": mod_menu_entries,
                "total": len(mod_menu_entries),
                "checked_count": mod_checked_count,
            })

        ungrouped_entries = [menu_entry(m) for m in menus_by_app_ungrouped.get(app.id, [])]
        app_total += len(ungrouped_entries)
        app_checked += sum(1 for e in ungrouped_entries if e["checked"])

        tree.append({
            "application": app,
            "checked": app.id in selected_apps,
            "modules": app_modules,
            "ungrouped_menus": ungrouped_entries,
            "total": app_total,
            "checked_count": app_checked,
        })
        total_items += app_total
        total_checked += app_checked

    return tree, total_items, total_checked


def role_picklist_rows(role_form):
    """Checklist rows for the Role form's Functional Group and Users tables, keeping ticks on re-render."""
    def selected(field):
        return {str(getattr(v, "pk", v)) for v in (role_form[field].value() or [])}

    group_ids, user_ids = selected("group"), selected("user")
    groups = (
        role_form.fields["group"].queryset.select_related("profile")
        .annotate(member_total=Count("user", distinct=True))
    )
    return {
        "group_rows": [{"obj": g, "checked": str(g.pk) in group_ids} for g in groups],
        "user_rows": [{"obj": u, "checked": str(u.pk) in user_ids} for u in role_form.fields["user"].queryset],
    }


def role_log_data(role, access=None):
    """What the activity log records about a role and its granted access."""
    data = {
        "code": role.code, "name": role.name, "initial": role.initial, "shortname": role.shortname, "status": role.status,
        "users": sorted(role.user.values_list("username", flat=True)),
        "groups": sorted(role.group.values_list("name", flat=True)),
    }
    if access is not None:
        data.update(
            applications=sorted(access.application.values_list("pk", flat=True)),
            modules=sorted(access.module.values_list("pk", flat=True)),
            menus=sorted(access.menu.values_list("pk", flat=True)),
        )
    data["data_scopes"] = role_scope_log_data(role) if role.pk else {}
    return data


class RoleFormView(ConsoleStaffRequiredMixin, SystemLogMixin, View):
    """One combined form: Role fields + its Access tree (Applications/Modules/Menus)."""

    template_name = "base/role/role_form.html"
    login_url = reverse_lazy("login")
    log_module, log_feature = LOG_MODULE, "Roles"

    def _get_role(self, pk):
        if pk is None:
            return None
        return get_object_or_404(Role, pk=pk, deleted=False)

    def _get_access_instance(self, role):
        if role is None:
            return None
        return CMSPermission.objects.filter(
            role=role, apps_state="allow", mods_state="allow", menu_state="allow", deleted=False
        ).first()

    def get(self, request, pk=None):
        role = self._get_role(pk)
        role_form = RoleForm(instance=role)
        access_instance = self._get_access_instance(role)
        access_form = RoleAccessForm(instance=access_instance)

        selected_apps = access_instance.application.values_list("id", flat=True) if access_instance else []
        selected_mods = access_instance.module.values_list("id", flat=True) if access_instance else []
        selected_menus = access_instance.menu.values_list("id", flat=True) if access_instance else []
        access_tree, access_total, access_checked = build_access_tree(selected_apps, selected_mods, selected_menus)

        return render(request, self.template_name, {
            "back_url": safe_next(request, reverse_lazy("role_list")),
            "mode": "edit" if role else "add",
            "role": role,
            "role_form": role_form,
            "code_preview": None if role else next_role_code(),
            **role_picklist_rows(role_form),
            "access_form": access_form,
            "combined_media": role_form.media + access_form.media,
            "access_tree": access_tree,
            "access_total": access_total,
            "access_checked": access_checked,
            "data_scopes": role_scopes(role),
            "scope_state_choices": scope_state_choices(),
        })

    def post(self, request, pk=None):
        role = self._get_role(pk)
        access_instance = self._get_access_instance(role)
        old_data = role_log_data(role, access_instance) if role else None
        role_form = RoleForm(request.POST, instance=role)
        access_form = RoleAccessForm(request.POST, instance=access_instance)

        if role_form.is_valid() and access_form.is_valid():
            with transaction.atomic():
                role = role_form.save()
                access_form.save(role=role)
                save_role_scopes(role, request.POST)
            new_data = role_log_data(role, self._get_access_instance(role))
            self.log_action(
                LogAction.UPDATE if old_data else LogAction.CREATE,
                description=f"{'Updated' if old_data else 'Created'} role '{role.code} - {role.name}'",
                obj=role, old_data=old_data, new_data=new_data,
                metadata={"changes": get_changes(old_data, new_data)} if old_data else None,
            )
            back_url = safe_next(request, reverse_lazy(RoleThis.url_list))
            if request.POST.get("action") == "apply":  # Apply: save and stay on the form
                messages.success(request, _("Changes applied."))
                return redirect(f"{reverse_lazy('role_edit', args=[role.pk])}?{urlencode({'next': back_url})}")
            messages.success(request, _("Role saved successfully."))
            return redirect(back_url)

        selected_apps = [int(v) for v in request.POST.getlist("application") if v.isdigit()]
        selected_mods = [int(v) for v in request.POST.getlist("module") if v.isdigit()]
        selected_menus = [int(v) for v in request.POST.getlist("menu") if v.isdigit()]
        access_tree, access_total, access_checked = build_access_tree(selected_apps, selected_mods, selected_menus)

        return render(request, self.template_name, {
            "back_url": safe_next(request, reverse_lazy("role_list")),
            "mode": "edit" if role else "add",
            "role": role,
            "role_form": role_form,
            "code_preview": None if role else next_role_code(),
            **role_picklist_rows(role_form),
            "access_form": access_form,
            "combined_media": role_form.media + access_form.media,
            "access_tree": access_tree,
            "access_total": access_total,
            "access_checked": access_checked,
            "data_scopes": role_scopes(role, post=request.POST),
            "scope_state_choices": scope_state_choices(),
        })


class RoleSoftDelete(ConsoleStaffRequiredMixin, SoftDelete):
    model = RoleThis.model
    namespace = RoleThis.namespace
    url_list = RoleThis.url_list


class RoleDetailView(ConsoleStaffRequiredMixin, View):
    template_name = "base/role/role_detail.html"
    login_url = reverse_lazy("login")

    def get(self, request, pk):
        role = get_object_or_404(Role, pk=pk, deleted=False)
        groups = list(
            role.group.select_related("profile").annotate(member_total=Count("user", distinct=True))
            .prefetch_related(Prefetch("user_set", queryset=User.objects.order_by("-is_active", "first_name", "username")))
            .order_by("name")
        )
        group_ids = {g.pk for g in groups}
        direct_ids = set(role.user.values_list("pk", flat=True))
        # Effective holders = direct assignees + members of the role's groups (same as CMSPermission.has_permission).
        users = (
            User.objects.filter(Q(pk__in=direct_ids) | Q(groups__in=group_ids)).distinct()
            .order_by("-is_active", "first_name", "last_name", "username").prefetch_related("groups")
        )
        members = []
        for u in users:
            via = [g.name for g in u.groups.all() if g.pk in group_ids]
            members.append({"user": u, "direct": u.pk in direct_ids, "via": via})
        return render(request, self.template_name, {
            "role": role,
            "members": members,
            "direct_count": sum(1 for m in members if m["direct"]),
            "via_count": sum(1 for m in members if m["via"]),
            "groups": groups,
            "access": summarize_role_access([role]),
            "data_scopes": role_scope_summary(role),
        })


class RoleQuickCreate(ConsoleStaffRequiredMixin, SystemLogMixin, View):
    """JSON create used by the "New role" popup on the user form; access is set later on the Role page."""
    login_url = reverse_lazy("login")
    log_module, log_feature = LOG_MODULE, "Roles"

    def post(self, request):
        form = RoleForm(data={
            "name": request.POST.get("name", ""),
            "initial": request.POST.get("initial", ""),
            "shortname": request.POST.get("shortname", ""),
            "description": request.POST.get("description", ""),
            "status": "1",
        })
        if not form.is_valid():
            errors = [f"{form.fields[f].label}: {e}" if f in form.fields else str(e)
                      for f, errs in form.errors.items() for e in errs]
            return JsonResponse({"ok": False, "error": " ".join(errors)}, status=400)
        role = form.save()
        self.log_action(LogAction.CREATE, description=f"Created role '{role.code} - {role.name}' (quick create)",
                        obj=role, new_data=role_log_data(role))
        return JsonResponse({"ok": True, "id": role.pk, "name": role.name, "code": role.code})
