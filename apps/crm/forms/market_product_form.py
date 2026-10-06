from django import forms
from dal import autocomplete
from apps.crm.models.market_models import MarketCompany, MarketProduct
from apps.sales.models.product_models import Product
from apps.analytics.models.iqvia_models import IQV_Product

class MarketProductForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['status'].required = False
        self.fields['status'].initial = MarketProduct._meta.get_field('status').default
        
        self.fields['market_company'].queryset = MarketCompany.objects.filter(deleted=False).order_by('name')
        self.fields['market_company'].required = False
        
        self.fields['base_product'].queryset = Product.objects.filter(deleted=False, status=1).order_by('name')
        self.fields['base_product'].required = False
        
        self.fields['iqvia_product'].queryset = IQV_Product.objects.filter(deleted=False, status=1).order_by('name')
        self.fields['iqvia_product'].required = False

        self.fields['ipmg_product'].required = False
        self.fields['effective_date'].required = False

    class Meta:
        model = MarketProduct
        fields = [
            'name',
            'market_company',
            'base_product',
            'iqvia_product',
            'ipmg_product',
            'effective_date',
            'description',
            'status',
            'remark',
        ]
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'market_company': forms.Select(attrs={'class': 'form-control select2'}),
            'base_product': autocomplete.ModelSelect2(
                url='crm:base-product-autocomplete',
                attrs={
                    'data-placeholder': 'Search for base product...',
                    'data-minimum-input-length': 3,
                    'data-allow-clear': 'true',
                    'data-theme': 'bootstrap4',
                    'class': 'form-control',
                }
            ),
            'iqvia_product': autocomplete.ModelSelect2(
                url='crm:iqvia-product-autocomplete',
                attrs={
                    'data-placeholder': 'Search for IQVIA product...',
                    'data-minimum-input-length': 3,
                    'data-allow-clear': 'true',
                    'data-theme': 'bootstrap4',
                    'class': 'form-control',
                }
            ),
            'ipmg_product': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': 'IPMG Product ID'}),
            'effective_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'remark': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }
