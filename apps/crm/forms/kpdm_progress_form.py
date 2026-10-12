from django import forms

from apps.crm.models.kpdm_models import KPDMProgress


class KPDMProgressForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['code'].disabled = True
        self.fields['code'].required = False
        self.fields['name'].required = True
        self.fields['status'].required = False
        self.fields['status'].initial = KPDMProgress._meta.get_field('status').default
        self.fields['code'].widget.attrs.update({
            'readonly': True,
            'placeholder': 'Auto-generated when saved, e.g. KPP0000001',
        })

    class Meta:
        model = KPDMProgress
        fields = [
            'code',
            'short_name',
            'initial',
            'name',
            'description',
            'status',
            'remark',
        ]
        widgets = {
            'code': forms.TextInput(attrs={'class': 'form-control'}),
            'short_name': forms.TextInput(attrs={'class': 'form-control'}),
            'initial': forms.TextInput(attrs={'class': 'form-control'}),
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'remark': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }