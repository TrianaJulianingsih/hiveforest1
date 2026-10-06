from django import forms
from dal import autocomplete
from apps.crm.models.market_models import MarketCompany
from apps.base.models import Company
from apps.analytics.models.iqvia_models import IQV_Company

class MarketCompanyForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['status'].required = False
        self.fields['status'].initial = MarketCompany._meta.get_field('status').default
        
        self.fields['base_company'].queryset = Company.objects.filter(deleted=False, status=1).order_by('name')
        self.fields['base_company'].required = False
        
        self.fields['iqvia_company'].queryset = IQV_Company.objects.filter(deleted=False, status=1).order_by('name')
        self.fields['iqvia_company'].required = False

        self.fields['ipmg_company'].required = False
        self.fields['effective_date'].required = False

    class Meta:
        model = MarketCompany
        fields = [
            'name',
            'base_company',
            'iqvia_company',
            'ipmg_company',
            'effective_date',
            'description',
            'status',
            'remark',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'base_company': autocomplete.ModelSelect2(
                url='crm:base-company-autocomplete',
                attrs={
                    'data-placeholder': 'Search for base company...',
                    'data-minimum-input-length': 3,
                    'data-allow-clear': 'true',
                    'data-theme': 'bootstrap4',
                    'class': 'form-control',
                }
            ),
            'iqvia_company': autocomplete.ModelSelect2(
                url='crm:iqvia-company-autocomplete',
                attrs={
                    'data-placeholder': 'Search for IQVIA company...',
                    'data-minimum-input-length': 3,
                    'data-allow-clear': 'true',
                    'data-theme': 'bootstrap4',
                    'class': 'form-control',
                }
            ),
            'ipmg_company': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'IPMG Company ID'}),
            'effective_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'remark': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }
