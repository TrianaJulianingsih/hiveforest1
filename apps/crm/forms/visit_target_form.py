from django import forms
from django.utils import timezone


class CreateYearlyVisitTargetForm(forms.Form):
    year = forms.IntegerField(
        label="Year",
        min_value=2000,
        initial=lambda: timezone.now().year,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control form-control-sm",
                "style": "max-width: 220px;",
            }
        ),
    )
    target_count = forms.IntegerField(
        label="Target Count",
        min_value=1,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control form-control-sm",
                "style": "max-width: 220px;",
            }
        ),
    )


class ReviseVisitTargetForm(forms.Form):
    year = forms.IntegerField(
        label="Year",
        min_value=2000,
        initial=lambda: timezone.now().year,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control form-control-sm",
                "style": "max-width: 220px;",
            }
        ),
    )
    target_count = forms.IntegerField(
        label="New Target Count",
        min_value=1,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control form-control-sm",
                "style": "max-width: 220px;",
            }
        ),
    )