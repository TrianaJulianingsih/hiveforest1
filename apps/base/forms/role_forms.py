from dal import autocomplete
from django import forms
from django.contrib.auth.models import Group, User
from django.db import connection, transaction
from django.utils import timezone
from apps.base.utils.console_i18n_utils import ct_lazy as _

from apps.base.choices import STATUS_CHOICES
from apps.base.models import CMSPermission, Role
from apps.cms.models import ApplicationList, MenuItem, ModuleList


def _select2_multiple_widget(url, placeholder):
    return autocomplete.ModelSelect2Multiple(
        url=url,
        attrs={
            "data-placeholder": placeholder,
            "data-minimum-input-length": 0,
            "data-theme": "bootstrap4",
            "data-width": "100%",
            # Keep the dropdown open across picks and show a checkbox per option
            # (see .hv-select2-checklist-dropdown in console_access.css) instead of
            # the default "pick one, dropdown closes" single-shot behavior. The
            # dropdown itself is portaled to <body>, hence dropdownCssClass rather
            # than a scoped selector under .hf-console.
            "data-close-on-select": "false",
            "data-dropdown-css-class": "hv-select2-checklist-dropdown",
            "class": "form-control form-control-sm hv-select2-multiple",
        },
    )


_TW_INPUT = "w-full px-3 py-2 bg-[#F6F7F9] border border-[#D4D6DA] rounded text-sm focus:outline-none input-focus-ring"
_TW_INPUT_MONO = _TW_INPUT + " mono"


ROLE_CODE_LOCK_ID = 726_001  # pg advisory lock key for role-code numbering


def next_role_code():
    """"R<yy><n>": n is this role's overall position (all roles ever created, deleted included),
    e.g. the 38th role created in 2026 is R26038. Call inside a transaction."""
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [ROLE_CODE_LOCK_ID])
    # Never go below an R-number already handed out, so codes can't repeat.
    r_numbers = Role.objects.filter(code__regex=r"^R[0-9]{2}[0-9]{3,}$").values_list("code", flat=True)
    highest = max((int(c[3:]) for c in r_numbers), default=0)
    number = max(Role.objects.count(), highest) + 1
    return f"R{timezone.localdate():%y}{number:03d}"


class RoleForm(forms.ModelForm):
    name = forms.CharField(
        label=_("Role Name"),
        required=True,
        widget=forms.TextInput(attrs={"class": _TW_INPUT}),
    )
    initial = forms.CharField(
        label=_("Initial"),
        required=True,
        widget=forms.TextInput(attrs={"class": _TW_INPUT_MONO}),
    )
    shortname = forms.CharField(
        label=_("Shortname"),
        required=True,
        widget=forms.TextInput(attrs={"class": _TW_INPUT}),
    )
    description = forms.CharField(
        label=_("Description"),
        required=False,
        widget=forms.Textarea(
            attrs={"class": _TW_INPUT + " resize-none", "placeholder": _("Short description"), "rows": 3}
        ),
    )
    status = forms.ChoiceField(
        label=_("Status"),
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={"class": "hidden"}),
    )
    # Both rendered as searchable checklist tables in role_form.html.
    group = forms.ModelMultipleChoiceField(
        queryset=Group.objects.order_by("name"),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label=_("Functional Group"),
    )
    user = forms.ModelMultipleChoiceField(
        queryset=User.objects.order_by("-is_active", "first_name", "last_name", "username")
        .only("pk", "username", "first_name", "last_name", "email", "is_active"),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label=_("Users with this role"),
    )

    class Meta:
        model = Role
        # Code is system-assigned (see next_role_code), never typed in.
        fields = ("name", "initial", "shortname", "description", "status", "group", "user")

    def save(self, commit=True):
        role = super().save(commit=False)
        if commit:
            with transaction.atomic():
                if not role.code:
                    role.code = next_role_code()
                role.save()
                self._save_m2m()
        return role


class RoleAccessForm(forms.ModelForm):
    application = forms.ModelMultipleChoiceField(
        queryset=ApplicationList.objects.filter(status=1),
        widget=_select2_multiple_widget("application-autocomplete", _("Search applications...")),
        required=False,
        label=_("Applications"),
    )
    module = forms.ModelMultipleChoiceField(
        queryset=ModuleList.objects.filter(status=1),
        widget=_select2_multiple_widget("module-autocomplete", _("Search modules...")),
        required=False,
        label=_("Modules"),
    )
    menu = forms.ModelMultipleChoiceField(
        queryset=MenuItem.objects.filter(status=1),
        widget=_select2_multiple_widget("menu-autocomplete", _("Search menus...")),
        required=False,
        label=_("Menus"),
    )

    class Meta:
        model = CMSPermission
        fields = ("application", "module", "menu")

    def save(self, role, commit=True):
        # v1: single "allow" access bucket per role — no per-verb granularity yet,
        # matching what CMSPermission.has_permission actually enforces.
        instance = CMSPermission.objects.filter(
            role=role, apps_state="allow", mods_state="allow", menu_state="allow",
        ).first()
        if instance is None:
            instance = CMSPermission.objects.create(
                role=role, apps_state="allow", mods_state="allow", menu_state="allow",
                name=f"{role.name} Access",
            )
        elif instance.deleted:
            instance.deleted = False
            instance.dat = None
            instance.dby = None
            instance.save()
        if commit:
            instance.application.set(self.cleaned_data["application"])
            instance.module.set(self.cleaned_data["module"])
            instance.menu.set(self.cleaned_data["menu"])
        return instance
