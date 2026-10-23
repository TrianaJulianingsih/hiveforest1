from django.contrib import messages
from django.contrib.auth.models import Group, User
from django.db import transaction
from django.db.models import Count, Prefetch, Q, Value
from django.db.models.functions import Coalesce
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from apps.base.utils.console_i18n_utils import ct_lazy as _
from django.views import View
from django.views.generic import TemplateView

from apps.base.utils.console_nav_utils import safe_next
from apps.base.datatable.views_datatable import AjaxDatatable, ordered_by_column
from apps.base.forms.group_forms import GroupForm
from apps.base.mixins import ConsoleStaffRequiredMixin, SystemLogMixin
from apps.base.models import GroupProfile, Role
from apps.base.models.system_log_models import LogAction
from apps.base.services.system_log_service import get_changes
from apps.base.views.user_console_views import LOG_MODULE, summarize_role_access


class GroupList(ConsoleStaffRequiredMixin, TemplateView):
    template_name = "base/group/group_list.html"
    login_url = reverse_lazy("login")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        groups = Group.objects.all()
        context.update({
            "page_title": "HiveForest | " + _("Groups"),
            "add_url": reverse_lazy("group_create"),
            "total_groups": groups.count(),
            "distributed_users": User.objects.filter(groups__isnull=False).distinct().count(),
            "role_relations": Role.objects.filter(deleted=False, group__isnull=False).distinct().count(),
            "empty_groups": groups.annotate(member_count=Count("user")).filter(member_count=0).count(),
        })
        return context


class GroupAjax(ConsoleStaffRequiredMixin, AjaxDatatable):
    login_url = reverse_lazy("login")
    model = Group

    def get_queryset(self):
        return Group.objects.annotate(
            member_count=Count("user", distinct=True),
            role_count=Count("role", filter=Q(role__deleted=False), distinct=True),
            status_sort=Coalesce("profile__status", Value(1)),
        ).select_related("profile", "profile__uby").prefetch_related(
            Prefetch("role", queryset=Role.objects.filter(deleted=False).order_by("name").only("pk", "name")),
            Prefetch("user_set", queryset=User.objects.order_by("pk").only("pk", "first_name", "username")),
        )

    def get_search_filter(self, search_value):
        return Q(name__icontains=search_value)

    def apply_column_filters(self, qs, request):
        # Groups without a profile row are shown as Active.
        status = request.GET.get("status_filter")
        if status == "active":
            return qs.filter(Q(profile__isnull=True) | Q(profile__status=1))
        if status == "inactive":
            return qs.filter(profile__status=0)
        return qs

    # Group Name | Department | Members | Linked Roles | Status | Last Updated | Actions
    order_columns = ["name", "profile__department", "member_count", "role_count", "status_sort", "profile__uat", None]

    def get_order_field(self, request):
        return ordered_by_column(request, self.order_columns, "name")

    def format_row(self, obj):
        roles = [r.name for r in obj.role.all()][:3]
        role_total = obj.role_count
        members = list(obj.user_set.all())[:3]
        member_initials = [(u.first_name[:1] or u.username[:1]).upper() for u in members]
        profile = getattr(obj, "profile", None)
        return {
            "id": obj.id,
            "name": obj.name,
            "member_count": obj.member_count,
            "member_initials": member_initials,
            "roles": roles,
            "role_total": role_total,
            "department": profile.department if profile else "",
            "status": "Active" if not profile or profile.status == 1 else "Inactive",
            "updated_at": profile.uat.strftime("%b %d, %Y, %H:%M") if profile and profile.uat else None,
            "updated_by": (profile.uby.get_full_name() or profile.uby.username) if profile and profile.uby else None,
        }


def group_log_data(group):
    """What the activity log records about a group."""
    profile = GroupProfile.objects.filter(group=group).first()
    return {
        "name": group.name,
        "department": profile.department if profile else "",
        "status": profile.status if profile else None,
        "users": sorted(group.user_set.values_list("username", flat=True)),
        "roles": sorted(group.role.values_list("code", flat=True)),
    }


class GroupFormView(ConsoleStaffRequiredMixin, SystemLogMixin, View):
    template_name = "base/group/group_form.html"
    login_url = reverse_lazy("login")
    log_module, log_feature = LOG_MODULE, "Groups"

    def _get_group(self, pk):
        if pk is None:
            return None
        return get_object_or_404(Group, pk=pk)

    def get(self, request, pk=None):
        group = self._get_group(pk)
        form = GroupForm(instance=group)
        return render(request, self.template_name, self._context(request, form, group))

    def post(self, request, pk=None):
        group = self._get_group(pk)
        old_data = group_log_data(group) if group else None
        form = GroupForm(request.POST, instance=group)

        if form.is_valid():
            group = form.save(user=request.user)
            new_data = group_log_data(group)
            self.log_action(
                LogAction.UPDATE if old_data else LogAction.CREATE,
                description=f"{'Updated' if old_data else 'Created'} group '{group.name}'",
                obj=group, old_data=old_data, new_data=new_data,
                metadata={"changes": get_changes(old_data, new_data)} if old_data else None,
            )
            messages.success(request, _("Group saved successfully."))
            return redirect(safe_next(request, reverse_lazy("group_list")))

        return render(request, self.template_name, self._context(request, form, group))

    @staticmethod
    def _selected_ids(bound_field):
        return {str(getattr(v, "pk", v)) for v in (bound_field.value() or [])}

    def _context(self, request, form, group):
        member_ids = self._selected_ids(form["user"])
        role_ids = self._selected_ids(form["role"])
        members = [
            {"obj": u, "checked": str(u.pk) in member_ids}
            for u in form.fields["user"].queryset
        ]
        roles = [
            {"obj": r, "checked": str(r.pk) in role_ids}
            for r in form.fields["role"].queryset.annotate(user_total=Count("user", distinct=True))
        ]
        return {
            "back_url": safe_next(request, reverse_lazy("group_list")),
            "mode": "edit" if group else "add",
            "group": group,
            "form": form,
            "member_rows": members,
            "role_rows": roles,
        }


class GroupToggleActive(ConsoleStaffRequiredMixin, SystemLogMixin, View):
    login_url = reverse_lazy("login")
    log_module, log_feature = LOG_MODULE, "Groups"

    def post(self, request, pk):
        group = get_object_or_404(Group, pk=pk)
        profile, _created = GroupProfile.objects.get_or_create(group=group)
        profile.status = 0 if profile.status == 1 else 1
        profile.uby = request.user
        profile.save()
        self.log_action(LogAction.UPDATE, description=f"{'Activated' if profile.status == 1 else 'Deactivated'} group '{group.name}'",
                        obj=group, old_data={"status": 1 - profile.status}, new_data={"status": profile.status})
        state = _("activated") if profile.status == 1 else _("deactivated")
        messages.success(request, _("Group '%(name)s' was %(state)s.") % {"name": group.name, "state": state})
        return redirect(reverse_lazy("group_list"))


class GroupDelete(ConsoleStaffRequiredMixin, SystemLogMixin, View):
    login_url = reverse_lazy("login")
    log_module, log_feature = LOG_MODULE, "Groups"

    def post(self, request, pk):
        group = get_object_or_404(Group, pk=pk)
        name = group.name
        old_data = group_log_data(group)
        group.delete()
        self.log_action(LogAction.DELETE, description=f"Deleted group '{name}'", old_data=old_data, metadata={"object_id": pk})
        messages.success(request, _("Group '%(name)s' was deleted.") % {"name": name})
        return redirect(reverse_lazy("group_list"))


class GroupDetailView(ConsoleStaffRequiredMixin, View):
    template_name = "base/group/group_detail.html"
    login_url = reverse_lazy("login")

    def get(self, request, pk):
        group = get_object_or_404(Group.objects.select_related("profile", "profile__uby"), pk=pk)
        members = (
            group.user_set.order_by("-is_active", "first_name", "last_name", "username")
            .prefetch_related("role")
        )
        roles = group.role.filter(deleted=False).annotate(user_total=Count("user", distinct=True)).order_by("name")
        access = summarize_role_access(roles)
        member_ids = {u.pk for u in members}
        return render(request, self.template_name, {
            "group": group,
            "profile": getattr(group, "profile", None),
            "members": members,
            "active_member_count": sum(1 for u in members if u.is_active),
            "roles": roles,
            "access": access,
            "member_ids": member_ids,
            # Current members first in the "Manage members" popup.
            "all_users": sorted(
                User.objects.order_by("-is_active", "first_name", "last_name", "username")
                .only("pk", "first_name", "last_name", "username", "email", "is_active"),
                key=lambda u: u.pk not in member_ids,
            ),
        })


class GroupMembersUpdate(ConsoleStaffRequiredMixin, SystemLogMixin, View):
    """JSON save for the "Manage members" popup on the group detail page."""
    login_url = reverse_lazy("login")
    log_module, log_feature = LOG_MODULE, "Groups"

    def post(self, request, pk):
        group = get_object_or_404(Group, pk=pk)
        ids = [int(v) for v in request.POST.getlist("user") if v.isdigit()]
        users = list(User.objects.filter(pk__in=ids))
        if len(users) != len(set(ids)):
            return JsonResponse({"ok": False, "error": str(_("Some selected users no longer exist. Reload and try again."))}, status=400)
        old_users = sorted(group.user_set.values_list("username", flat=True))
        with transaction.atomic():
            group.user_set.set(users)
            GroupProfile.objects.update_or_create(group=group, defaults={"uby": request.user})
        new_users = sorted(u.username for u in users)
        self.log_action(LogAction.UPDATE, description=f"Updated members of group '{group.name}'", obj=group,
                        old_data={"users": old_users}, new_data={"users": new_users},
                        metadata={"added": sorted(set(new_users) - set(old_users)), "removed": sorted(set(old_users) - set(new_users))})
        return JsonResponse({"ok": True, "count": len(users)})


class GroupQuickCreate(ConsoleStaffRequiredMixin, SystemLogMixin, View):
    """JSON create used by the "New group" popup on the user form."""
    login_url = reverse_lazy("login")
    log_module, log_feature = LOG_MODULE, "Groups"

    def post(self, request):
        form = GroupForm(data={
            "name": request.POST.get("name", ""),
            "department": request.POST.get("department", ""),
            "status": "1",
        })
        if not form.is_valid():
            errors = [str(e) for errs in form.errors.values() for e in errs]
            return JsonResponse({"ok": False, "error": " ".join(errors)}, status=400)
        group = form.save(user=request.user)
        self.log_action(LogAction.CREATE, description=f"Created group '{group.name}' (quick create)", obj=group, new_data=group_log_data(group))
        return JsonResponse({"ok": True, "id": group.pk, "name": group.name, "department": form.cleaned_data.get("department", "")})
