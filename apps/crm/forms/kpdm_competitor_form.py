from django import forms
from dal import autocomplete

from apps.crm.models.kpdm_models import KPDMCompetitor
from apps.crm.models.market_models import MarketProduct
from apps.base.models import Company


class CompanyForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['code'].disabled = True
        self.fields['code'].required = False
        self.fields['name'].required = True
        self.fields['status'].required = False

        self.fields['code'].widget.attrs.update({
            'readonly': True,
            'placeholder': 'Auto-generated when saved, e.g. COM0000001',
        })

    def _generate_code(self):
        prefix = "COM"
        next_number = 1
        existing_codes = Company.objects.filter(code__startswith=prefix).exclude(pk=self.instance.pk).values_list("code", flat=True)
        for existing_code in existing_codes:
            numeric_part = existing_code[len(prefix):]
            if numeric_part.isdigit():
                next_number = max(next_number, int(numeric_part) + 1)
        return f"{prefix}{next_number:07d}"

    def save(self, commit=True):
        instance = super().save(commit=False)
        if not instance.code:
            instance.code = self._generate_code()
        if instance.status is None:
            instance.status = 1
        if commit:
            instance.save()
        return instance

    class Meta:
        model = Company
        fields = ['code', 'name', 'initial', 'shortname', 'description', 'remark', 'status']
        widgets = {
            'code': forms.TextInput(attrs={'class': 'form-control'}),
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'initial': forms.TextInput(attrs={'class': 'form-control'}),
            'shortname': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'remark': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }


class KPDMCompetitorForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['code'].disabled = True
        self.fields['code'].required = False
        self.fields['name'].required = False
        self.fields['market_product'].queryset = MarketProduct.objects.filter(deleted=False, status=1).order_by('name')
        self.fields['market_product'].required = True
        self.fields['status'].required = False
        self.fields['status'].initial = KPDMCompetitor._meta.get_field('status').default
        self.fields['code'].widget.attrs.update({
            'readonly': True,
            'placeholder': 'Auto-generated when saved, e.g. KPC0000001',
        })

    def clean(self):
        cleaned_data = super().clean()
        market_product = cleaned_data.get('market_product')
        if market_product:
            cleaned_data['name'] = market_product.name[:100]
        if cleaned_data.get('status') is None:
            cleaned_data['status'] = 1
        return cleaned_data

    class Meta:
        model = KPDMCompetitor
        fields = [
            'code',
            'name',
            'market_product',
            'description',
            'status',
            'remark',
        ]
        widgets = {
            'code': forms.TextInput(attrs={'class': 'form-control'}),
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'market_product': autocomplete.ModelSelect2(
                url='crm:market-product-autocomplete',
                attrs={
                    'data-placeholder': 'Search for competitor product...',
                    'data-minimum-input-length': 1,
                    'data-allow-clear': 'true',
                    'data-theme': 'bootstrap4',
                    'class': 'form-control',
                }
            ),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'remark': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }