from django import forms
from django.contrib.auth.models import Group, User
from apps.base.utils.console_i18n_utils import ct_lazy as _

from apps.base.choices import STATUS_CHOICES
from apps.base.models import GroupProfile, Role

_TW_INPUT = "uf-input"


class GroupForm(forms.ModelForm):
    name = forms.CharField(
        label=_("Group Name"),
        required=True,
        widget=forms.TextInput(attrs={"class": "uf-input"}),
    )
    department = forms.CharField(
        label=_("Department"),
        required=False,
        widget=forms.TextInput(attrs={"class": _TW_INPUT}),
    )
    status = forms.ChoiceField(
        label=_("Status"),
        choices=STATUS_CHOICES,
        widget=forms.Select(attrs={"class": "hidden"}),
    )
    user = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(is_active=True).order_by("first_name", "last_name", "username"),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label=_("Members"),
    )
    role = forms.ModelMultipleChoiceField(
        queryset=Role.objects.filter(deleted=False, status=1).order_by("name"),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label=_("Linked Roles"),
    )

    class Meta:
        model = Group
        fields = ("name",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["user"].initial = self.instance.user_set.all()
            self.fields["role"].initial = self.instance.role.all()
            profile = getattr(self.instance, "profile", None)
            if profile:
                self.fields["department"].initial = profile.department
                self.fields["status"].initial = profile.status

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()
        qs = Group.objects.filter(name__iexact=name)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError(_("A group with this name already exists."))
        return name

    def save(self, commit=True, user=None):
        group = super().save(commit=commit)
        if commit:
            group.user_set.set(self.cleaned_data["user"])
            group.role.set(self.cleaned_data["role"])
            GroupProfile.objects.update_or_create(
                group=group,
                defaults={
                    "department": self.cleaned_data.get("department", ""),
                    "status": self.cleaned_data["status"],
                    "uby": user,
                },
            )
        return group
