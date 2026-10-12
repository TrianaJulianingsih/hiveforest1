from django import forms
from apps.bom.models import BestEstimate


class BestEstimateForm(forms.ModelForm):

    class Meta:
        model = BestEstimate

        fields = [
            "period",
        ]

        widgets = {
            "period": forms.DateInput(
                attrs={
                    "type": "month",
                    "class": "form-control",
                }
            ),
        }
