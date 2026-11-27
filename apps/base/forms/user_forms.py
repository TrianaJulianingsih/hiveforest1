from django import forms
from django.contrib.auth.models import Group, User
from django.contrib.auth.password_validation import validate_password
from apps.base.utils.console_i18n_utils import ct_lazy as _

from apps.base.models import Role
from apps.base.utils.authentication_utils import generate_initial_password


_TW_INPUT = "tw-input uf-input"


class UserAccountForm(forms.ModelForm):
    username = forms.CharField(
        label=_("Username"),
        required=True,
        widget=forms.TextInput(attrs={"class": _TW_INPUT}),
    )
    email = forms.EmailField(
        label=_("Email"),
        required=True,
        widget=forms.EmailInput(attrs={"class": _TW_INPUT}),
    )
    first_name = forms.CharField(
        label=_("First Name"),
        required=True,
        widget=forms.TextInput(attrs={"class": _TW_INPUT}),
    )
    last_name = forms.CharField(
        label=_("Last Name"),
        required=True,
        widget=forms.TextInput(attrs={"class": _TW_INPUT}),
    )
    password = forms.CharField(
        label=_("Password"),
        required=False,
        widget=forms.PasswordInput(attrs={"class": _TW_INPUT, "autocomplete": "new-password"}),
        help_text=_("Leave blank to keep the current password."),
    )
    send_credentials = forms.BooleanField(
        label=_("Email login details to the user"),
        required=False,
        initial=True,
    )
    is_active = forms.TypedChoiceField(
        label=_("Account Status"),
        choices=[("True", _("Active")), ("False", _("Inactive"))],
        coerce=lambda v: v == "True",
        widget=forms.Select(attrs={"class": _TW_INPUT}),
    )

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.is_new = not (self.instance and self.instance.pk)
        self.generated_password = None
        if self.is_new:
            # New accounts get an auto-generated password nobody here ever sees.
            del self.fields["password"]
            self.fields["is_active"].initial = "True"
        else:
            del self.fields["send_credentials"]
            self.fields["is_active"].initial = "True" if self.instance.is_active else "False"

    def clean_username(self):
        username = (self.cleaned_data.get("username") or "").strip()
        qs = User.objects.filter(username__iexact=username)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError(_("A user with this username already exists."))
        return username

    def clean_password(self):
        password = self.cleaned_data.get("password")
        if password:
            validate_password(password, self.instance)  # same rules as the user's own password change
        return password

    def save(self, commit=True):
        user = super().save(commit=False)
        user.is_active = self.cleaned_data["is_active"]
        if self.is_new:
            self.generated_password = generate_initial_password(user)
            user.set_password(self.generated_password)
        else:
            password = self.cleaned_data.get("password")
            if password:
                user.set_password(password)
        if commit:
            user.save()
        return user


class UserAccessForm(forms.Form):
    group = forms.ModelMultipleChoiceField(
        queryset=Group.objects.all(),
        widget=forms.CheckboxSelectMultiple,  # rendered as cards in user_form.html
        required=False,
        label=_("Work Groups"),
    )
    role = forms.ModelMultipleChoiceField(
        queryset=Role.objects.filter(deleted=False, status=1),
        widget=forms.CheckboxSelectMultiple,  # rendered as cards in user_form.html
        required=False,
        label=_("Roles"),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None and user.pk:
            self.fields["group"].initial = user.groups.all()
            self.fields["role"].initial = user.role.all()
