import logging

from django.contrib import messages
from django.contrib.auth.models import Group, User
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, IntegerField, OuterRef, Prefetch, Q, Subquery, Value
from django.db.models.functions import Coalesce, Concat, Lower, NullIf, Trim
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from apps.base.utils.console_i18n_utils import ct_lazy as _
from django.views import View
from django.views.generic import TemplateView

from apps.base.utils.console_nav_utils import safe_next
from apps.base.datatable.views_datatable import AjaxDatatable, ordered_by_column
from apps.base.forms.user_forms import UserAccessForm, UserAccountForm
from apps.base.mixins import ConsoleStaffRequiredMixin, SystemLogMixin
from apps.base.models import CMSPermission, Role
from apps.base.models.system_log_models import LogAction
from apps.base.services.security_notification_service import send_user_created_notification
from apps.base.services.system_log_service import get_changes
from apps.base.user_models import ForcePasswordStatus
from apps.base.utils.authentication_utils import generate_initial_password
from apps.cms.models import MenuItem

logger = logging.getLogger(__name__)

LOG_MODULE = "BASE"  # same module name SystemLogMiddleware gives /base/ pages


def user_log_data(user):
    """What the activity log records about a user (never the password)."""
    return {
        "username": user.username, "email": user.email, "first_name": user.first_name,
        "last_name": user.last_name, "is_active": user.is_active,
        "groups": sorted(user.groups.values_list("name", flat=True)),
        "roles": sorted(user.role.values_list("code", flat=True)),
    }


def account_lock_reason(request, target, own_account=True):
    """Why the signed-in user may not change this account (None if they may): never a superuser account
    unless they are one, and (own_account) never their own account, so nobody locks themselves out."""
    if target.is_superuser and not request.user.is_superuser:
        return _("Only a superuser can change a superuser account.")
    if own_account and target.pk == request.user.pk:
        return _("You can't do this to your own account.")
    return None


class UserList(ConsoleStaffRequiredMixin, TemplateView):
    template_name = "base/user/user_list.html"
    login_url = reverse_lazy("login")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        users = User.objects.all()
        context.update({
            "page_title": "HiveForest | " + _("Users"),
            "add_url": reverse_lazy("user_create"),
            "total_users": users.count(),
            "active_users": users.filter(is_active=True).count(),
            "groups_assigned": users.filter(groups__isnull=False).distinct().count(),
            # Direct or through a work group: the same roles the Roles column shows.
            "roles_assigned": users.filter(Q(role__deleted=False) | Q(groups__role__deleted=False)).distinct().count(),
        })
        return context


class UserAjax(ConsoleStaffRequiredMixin, AjaxDatatable):
    login_url = reverse_lazy("login")
    model = User

    def get_search_filter(self, search_value):
        return (
            Q(username__icontains=search_value)
            | Q(email__icontains=search_value)
            | Q(first_name__icontains=search_value)
            | Q(last_name__icontains=search_value)
        )

    def apply_column_filters(self, qs, request):
        status_val = request.GET.get("columns[3][search][value]", "").strip()
        if status_val == "Active":
            qs = qs.filter(is_active=True)
        elif status_val == "Inactive":
            qs = qs.filter(is_active=False)
        if request.GET.get("never_logged_in") == "1":
            qs = qs.filter(last_login__isnull=True)
        return qs

    # Name & Email | Work Groups | Roles | Status | Date Joined | Last Login | Actions
    order_columns = ["display_name", "first_group", ["role_count", "display_name"], "is_active", "date_joined", "last_login", None]

    def get_queryset(self):
        full_name = Trim(Concat("first_name", Value(" "), "last_name"))
        # Effective roles (direct + via work groups), counted once each - what the Roles column lists.
        effective_roles = (
            Role.objects.filter(deleted=False).filter(Q(user=OuterRef("pk")) | Q(group__user=OuterRef("pk")))
            .order_by().values("deleted").annotate(n=Count("pk", distinct=True)).values("n")
        )
        return User.objects.annotate(
            # Same text the Name column shows: full name, else username.
            display_name=Lower(Coalesce(NullIf(full_name, Value("")), "username")),
            # Sub-query, not Min() over a JOIN: no GROUP BY, so role_count runs for the listed page only.
            first_group=Subquery(Group.objects.filter(user=OuterRef("pk")).order_by("name").values("name")[:1]),
            role_count=Coalesce(Subquery(effective_roles, output_field=IntegerField()), 0),
        ).prefetch_related(
            Prefetch("groups", queryset=Group.objects.order_by("name").only("pk", "name").prefetch_related(
                Prefetch("role", queryset=Role.objects.filter(deleted=False).order_by("name").only("pk", "name"))
            )),
            Prefetch("role", queryset=Role.objects.filter(deleted=False).order_by("name").only("pk", "name")),
        )

    def get_order_field(self, request):
        return ordered_by_column(request, self.order_columns, "display_name")

    @staticmethod
    def effective_roles(user):
        """Direct roles first, then roles inherited from work groups (same rule as CMSPermission.has_permission)."""
        roles = {r.pk: {"id": r.pk, "name": r.name, "direct": True, "via": []} for r in user.role.all()}
        for group in user.groups.all():
            for r in group.role.all():
                roles.setdefault(r.pk, {"id": r.pk, "name": r.name, "direct": False, "via": []})["via"].append(group.name)
        return sorted(roles.values(), key=lambda r: (not r["direct"], r["name"].lower()))

    def format_row(self, obj):
        all_groups = [{"id": g.pk, "name": g.name} for g in obj.groups.all()]
        all_roles = self.effective_roles(obj)
        groups = [g["name"] for g in all_groups[:2]]
        roles = all_roles[:2]
        full_name = obj.get_full_name() or obj.username
        return {
            "id": obj.id,
            "username": obj.username,
            "full_name": full_name,
            "email": obj.email,
            "groups": groups,
            "group_total": len(all_groups),
            "groups_all": all_groups,
            "roles": roles,
            "role_total": len(all_roles),
            "roles_all": all_roles,
            "status": "Active" if obj.is_active else "Inactive",
            "is_superuser": obj.is_superuser,
            "date_joined": obj.date_joined.strftime("%b %d, %Y") if obj.date_joined else "",
            "last_login": obj.last_login.strftime("%b %d, %Y, %H:%M") if obj.last_login else "",
        }


def build_role_cards(selected_role_ids=()):
    """Role cards for the user form's Roles section, with real per-role app/menu/user counts."""
    selected_role_ids = set(selected_role_ids)
    roles = list(
        Role.objects.filter(deleted=False, status=1)
        .annotate(users_count=Count("user", distinct=True))
        .prefetch_related(Prefetch("group", queryset=Group.objects.order_by("pk")))
        .order_by("name")
    )
    # First (lowest pk) live permission per role, with its app/menu counts, in one query.
    perm_counts = {}
    perms = (
        CMSPermission.objects.filter(role__in=roles, deleted=False)
        .annotate(apps_n=Count("application", distinct=True), menu_n=Count("menu", distinct=True))
        .order_by("role_id", "pk").values("role_id", "apps_n", "menu_n")
    )
    for p in perms:
        perm_counts.setdefault(p["role_id"], (p["apps_n"], p["menu_n"]))
    cards = []
    for role in roles:
        apps_count, menu_count = perm_counts.get(role.pk, (0, 0))
        first_group = next(iter(role.group.all()), None)
        cards.append({
            "role": role,
            "checked": role.id in selected_role_ids,
            "group_name": first_group.name if first_group else "",
            "apps_count": apps_count,
            "menu_count": menu_count,
            "users_count": role.users_count,
        })
    return cards


def build_group_cards(selected_group_ids=()):
    """Work-group cards for the user form, with member/role counts in one query."""
    selected_group_ids = set(selected_group_ids)
    groups = (
        Group.objects.select_related("profile")
        .annotate(
            member_total=Count("user", distinct=True),
            role_total=Count("role", filter=Q(role__deleted=False), distinct=True),
        )
        .order_by("name")
    )
    cards = []
    for g in groups:
        profile = getattr(g, "profile", None)
        cards.append({
            "group": g,
            "checked": g.pk in selected_group_ids,
            "department": profile.department if profile else "",
            "active": not profile or profile.status == 1,
            "member_total": g.member_total,
            "role_total": g.role_total,
        })
    return cards


class UserConsoleFormView(ConsoleStaffRequiredMixin, SystemLogMixin, View):
    """Single-page Add/Edit User form (Account, Work Groups, Roles) for the
    Console Access UI. Distinct from the account-settings password-change
    views in user_views.py — kept in its own module to avoid clobbering
    that unrelated file again.
    """

    template_name = "base/user/user_form.html"
    login_url = reverse_lazy("login")
    log_module, log_feature = LOG_MODULE, "Users"

    def _get_user(self, pk):
        if pk is None:
            return None
        user = get_object_or_404(User, pk=pk)
        if account_lock_reason(self.request, user, own_account=False):
            raise PermissionDenied
        return user

    def get(self, request, pk=None):
        user = self._get_user(pk)
        account_form = UserAccountForm(instance=user)
        access_form = UserAccessForm(user=user)
        selected_role_ids = user.role.values_list("id", flat=True) if user else []
        selected_group_ids = user.groups.values_list("id", flat=True) if user else []
        return render(request, self.template_name, {
            "back_url": safe_next(request, reverse_lazy("user_list")),
            "mode": "edit" if user else "add",
            "target_user": user,
            "account_form": account_form,
            "access_form": access_form,
            "combined_media": account_form.media + access_form.media,
            "role_cards": build_role_cards(selected_role_ids),
            "group_cards": build_group_cards(selected_group_ids),
        })

    def post(self, request, pk=None):
        user = self._get_user(pk)
        old_data = user_log_data(user) if user else None  # before validation copies the posted values onto user
        account_form = UserAccountForm(request.POST, instance=user)
        access_form = UserAccessForm(request.POST, user=user)

        if account_form.is_valid() and access_form.is_valid():
            is_new = account_form.is_new
            send_email = False
            # Inactive/deleted roles aren't offered on the form; keep the ones the user already has.
            kept_roles = list(user.role.exclude(pk__in=access_form.fields["role"].queryset)) if user else []
            with transaction.atomic():
                user = account_form.save()
                user.groups.set(access_form.cleaned_data["group"])
                user.role.set(list(access_form.cleaned_data["role"]) + kept_roles)
                if is_new:
                    # Auto-generated password: make the user pick their own on first login.
                    ForcePasswordStatus.objects.update_or_create(user=user, defaults={"must_change_password": True})
                    send_email = account_form.cleaned_data.get("send_credentials")
                    if send_email:
                        raw_password = account_form.generated_password
                        transaction.on_commit(lambda: _send_credentials_email(request, user, raw_password))

            new_data = user_log_data(user)
            if old_data and old_data["email"] != new_data["email"]:
                sync_employee_email(user)
            self.log_action(
                LogAction.CREATE if is_new else LogAction.UPDATE,
                description=f"{'Created' if is_new else 'Updated'} user '{user.username}'",
                obj=user, old_data=old_data, new_data=new_data,
                metadata={"changes": get_changes(old_data, new_data)} if old_data else {"credentials_emailed": bool(send_email)},
            )
            if not is_new:
                messages.success(request, _("User saved successfully."))
            elif send_email:
                messages.success(request, _("User created. Login details were emailed to %(email)s.") % {"email": user.email})
            else:
                messages.success(request, _(
                    "User created. No email was sent, so %(name)s will need to use “Forgot password” to sign in."
                ) % {"name": user.get_full_name() or user.username})
            return redirect(safe_next(request, reverse_lazy("user_list")))

        selected_role_ids = [int(v) for v in request.POST.getlist("role") if v.isdigit()]
        selected_group_ids = [int(v) for v in request.POST.getlist("group") if v.isdigit()]
        return render(request, self.template_name, {
            "back_url": safe_next(request, reverse_lazy("user_list")),
            "mode": "edit" if user else "add",
            "target_user": user,
            "account_form": account_form,
            "access_form": access_form,
            "combined_media": account_form.media + access_form.media,
            "role_cards": build_role_cards(selected_role_ids),
            "group_cards": build_group_cards(selected_group_ids),
        })


def sync_employee_email(user):
    """The linked Human Capital employee keeps the login's email (the reverse of Employee._move_login_email)."""
    from apps.humancapital.models.employee_models import Employee
    employee = Employee.objects.filter(user=user, deleted=False).first()
    if employee and (employee.email or "").lower() != (user.email or "").lower():
        employee.email = user.email
        employee._save_fields(["email"])  # logged by the model like any employee edit


class UserQuickCreate(ConsoleStaffRequiredMixin, SystemLogMixin, View):
    """JSON create used by the "New user" popup on the role form."""
    login_url = reverse_lazy("login")
    log_module, log_feature = LOG_MODULE, "Users"

    def post(self, request):
        data = {k: request.POST.get(k, "") for k in ("username", "email", "first_name", "last_name")}
        data.update(is_active="True", send_credentials=request.POST.get("send_credentials", ""))
        form = UserAccountForm(data=data)
        if not form.is_valid():
            errors = [f"{form.fields[f].label}: {e}" if f in form.fields else str(e)
                      for f, errs in form.errors.items() for e in errs]
            return JsonResponse({"ok": False, "error": " ".join(errors)}, status=400)
        emailed = bool(form.cleaned_data.get("send_credentials"))
        with transaction.atomic():
            user = form.save()
            ForcePasswordStatus.objects.update_or_create(user=user, defaults={"must_change_password": True})
            if emailed:
                raw_password = form.generated_password
                transaction.on_commit(lambda: _send_credentials_email(request, user, raw_password))
        self.log_action(LogAction.CREATE, description=f"Created user '{user.username}' (quick create)", obj=user,
                        new_data=user_log_data(user), metadata={"credentials_emailed": emailed})
        return JsonResponse({
            "ok": True, "id": user.pk, "username": user.username, "email": user.email,
            "name": user.get_full_name() or user.username, "emailed": emailed,
        })


def _send_credentials_email(request, user, raw_password):
    """Same welcome email the Employee admin sends (security_notification_service)."""
    try:
        send_user_created_notification(request, user, raw_password=raw_password)
    except Exception:
        logger.exception("Failed to send account creation email to %s", user.email)


class UserDelete(ConsoleStaffRequiredMixin, SystemLogMixin, View):
    """Hard-deletes the Django auth User row. Safe to hard-delete: every
    GenericAbstract audit FK (cby/uby/dby) is on_delete=SET_NULL, so this
    can't cascade-destroy unrelated business records; it only removes the
    account itself and its group/role membership rows."""
    login_url = reverse_lazy("login")
    log_module, log_feature = LOG_MODULE, "Users"

    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        if reason := account_lock_reason(request, user):
            messages.error(request, reason)
            return redirect(reverse_lazy("user_list"))
        name = user.get_full_name() or user.username
        old_data = user_log_data(user)
        user.delete()
        self.log_action(LogAction.DELETE, description=f"Deleted user '{old_data['username']}'",
                        old_data=old_data, metadata={"object_id": pk})
        messages.success(request, _("User '%(name)s' was deleted.") % {"name": name})
        return redirect(reverse_lazy("user_list"))


class UserToggleActive(ConsoleStaffRequiredMixin, SystemLogMixin, View):
    """Deactivate/reactivate a user. Users are never hard-deleted — they're
    referenced everywhere (audit fields, ownership FKs), so real deletion
    would orphan data across the app."""
    login_url = reverse_lazy("login")
    log_module, log_feature = LOG_MODULE, "Users"

    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        if reason := account_lock_reason(request, user):
            messages.error(request, reason)
            return redirect(reverse_lazy("user_list"))
        user.is_active = not user.is_active
        user.save(update_fields=["is_active"])
        self.log_action(LogAction.UPDATE, description=f"{'Activated' if user.is_active else 'Deactivated'} user '{user.username}'",
                        obj=user, old_data={"is_active": not user.is_active}, new_data={"is_active": user.is_active})
        state = _("activated") if user.is_active else _("deactivated")
        messages.success(request, _("User '%(name)s' was %(state)s.") % {"name": user.username, "state": state})
        return redirect(reverse_lazy("user_list"))


class UserSendCredentials(ConsoleStaffRequiredMixin, SystemLogMixin, View):
    """Re-issue login details: passwords are only stored hashed, so set a fresh generated one,
    force a change at next login, and send the same welcome email as user creation."""
    login_url = reverse_lazy("login")
    log_module, log_feature = LOG_MODULE, "Users"

    def post(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        if reason := account_lock_reason(request, user, own_account=False):
            messages.error(request, reason)
            return redirect(reverse_lazy("user_list"))
        name = user.get_full_name() or user.username
        if not user.email:
            messages.error(request, _("%(name)s has no email address, so login details can't be sent.") % {"name": name})
            return redirect(reverse_lazy("user_list"))

        raw_password = generate_initial_password(user)
        with transaction.atomic():
            user.set_password(raw_password)
            user.save(update_fields=["password"])
            ForcePasswordStatus.objects.update_or_create(user=user, defaults={"must_change_password": True})

        sent = send_user_created_notification(request, user, raw_password=raw_password)
        self.log_action(LogAction.UPDATE, description=f"Reset password and sent login details for user '{user.username}'",
                        obj=user, status="SUCCESS" if sent else "ERROR", metadata={"email_sent": bool(sent)},
                        error_message=None if sent else "Login details email failed to send")
        if sent:
            messages.success(request, _("New login details were emailed to %(email)s.") % {"email": user.email})
        else:
            messages.error(request, _(
                "The password for %(name)s was reset, but the email to %(email)s failed to send. Please try again."
            ) % {"name": name, "email": user.email})
        return redirect(reverse_lazy("user_list"))


class RoleAccessPreview(ConsoleStaffRequiredMixin, View):
    """Aggregates the effective Application/Module/Menu access granted by a
    set of roles (union, matching CMSPermission.has_permission semantics),
    used to power the live "Preview Hak Akses" panel on the Add User wizard.
    """
    login_url = reverse_lazy("login")

    def get(self, request):
        roles = Role.objects.filter(pk__in=request.GET.getlist("role"), deleted=False)
        return JsonResponse(summarize_role_access(roles))


def summarize_role_access(roles):
    """Union of the Application/Module/Menu access granted by `roles`."""
    role_ids = [getattr(r, "pk", r) for r in roles]  # accepts Role objects, a queryset or pks
    # Single query: menus reachable through the roles' live "allow" permissions.
    menu_ids = CMSPermission.menu.through.objects.filter(
        cmspermission__role__in=role_ids, cmspermission__apps_state="allow", cmspermission__mods_state="allow",
        cmspermission__menu_state="allow", cmspermission__deleted=False,
    ).values("menuitem_id")
    menus = list(
        MenuItem.objects.filter(pk__in=menu_ids, deleted=False, status=1)
        .select_related("application", "module").only("pk", "application__name", "module__name")
    )

    apps = {}
    for menu in menus:
        app_name = menu.application.name if menu.application else str(_("Unassigned"))
        mod_name = menu.module.name if menu.module else str(_("Unassigned"))
        bucket = apps.setdefault(app_name, {"menu_count": 0, "modules": {}})
        bucket["menu_count"] += 1
        bucket["modules"][mod_name] = bucket["modules"].get(mod_name, 0) + 1

    applications = [
        {
            "name": name,
            "menu_count": data["menu_count"],
            "modules": [{"name": mod_name, "count": count} for mod_name, count in data["modules"].items()],
        }
        for name, data in sorted(apps.items())
    ]
    return {
        "menu_total": len(menus),
        "application_total": len(applications),
        "applications": applications,
    }


class UserDetailView(ConsoleStaffRequiredMixin, View):
    template_name = "base/user/user_detail.html"
    login_url = reverse_lazy("login")

    def get(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        # Filter by pk subquery so the member count isn't narrowed to this user's own join row.
        groups = list(
            Group.objects.filter(pk__in=target.groups.values("pk")).select_related("profile")
            .annotate(member_total=Count("user", distinct=True))
            .prefetch_related("role").order_by("name")
        )
        direct_ids = set(target.role.filter(deleted=False).values_list("pk", flat=True))
        # Effective roles = direct + inherited from the user's groups (same as CMSPermission.has_permission).
        roles = (
            Role.objects.filter(deleted=False)
            .filter(Q(pk__in=direct_ids) | Q(group__in=groups)).distinct()
            .annotate(user_total=Count("user", distinct=True)).order_by("name")
        )
        group_names_by_role = {}
        for g in groups:
            for r in g.role.all():
                group_names_by_role.setdefault(r.pk, []).append(g.name)
        role_rows = [
            {"role": r, "direct": r.pk in direct_ids, "via": group_names_by_role.get(r.pk, [])}
            for r in roles
        ]
        return render(request, self.template_name, {
            "target_user": target,
            "groups": [
                {"group": g, "roles": [r for r in g.role.all() if not r.deleted]}
                for g in groups
            ],
            "role_rows": role_rows,
            "direct_count": sum(1 for r in role_rows if r["direct"]),
            "via_count": sum(1 for r in role_rows if r["via"]),
            "access": summarize_role_access([r["role"].pk for r in role_rows]),
        })
