from django import forms

from apps.supplychain.services.qad_sync_service import QAD_DATASET_CHOICES


class QadSyncForm(forms.Form):
    dataset = forms.ChoiceField(
        choices=QAD_DATASET_CHOICES,
        required=False,
        widget=forms.Select(attrs={"class": "form-control form-control-sm"}),
    )
    sync_date = forms.DateField(
        required=False,
        help_text="Leave empty to use the latest sync date of each dataset.",
        widget=forms.DateInput(
            attrs={"type": "date", "class": "form-control form-control-sm"}
        ),
    )
    source_file = forms.CharField(
        required=False,
        max_length=255,
        widget=forms.TextInput(
            attrs={
                "class": "form-control form-control-sm",
                "placeholder": "Source QAD contains...",
            }
        ),
    )
