from django import forms

from apps.crm.models.kpdm_models import KPDMProgram, KPDMDepartment
from apps.sales.models import ProductSubgroup, ProductGroup, Product


class KPDMProgramForm(forms.ModelForm):
    group = forms.ModelChoiceField(
        queryset=ProductGroup.objects.filter(deleted=False, status=1).order_by('name'),
        required=True,
        label='Group',
        widget=forms.Select(attrs={'class': 'form-control'})
    )
    products = forms.ModelMultipleChoiceField(
        queryset=Product.objects.filter(deleted=False, status=1).order_by('name'),
        required=False,
        label='Products',
        widget=forms.SelectMultiple(attrs={'class': 'form-control select2', 'multiple': 'multiple'})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['code'].disabled = True
        self.fields['code'].required = False
        self.fields['name'].required = True
        self.fields['status'].required = False
        self.fields['status'].initial = KPDMProgram._meta.get_field('status').default
        
        # Querysets filtering
        self.fields['department'].queryset = KPDMDepartment.objects.filter(deleted=False, status=1).order_by('name')
        self.fields['sub_group'].queryset = ProductSubgroup.objects.filter(deleted=False, status=1).order_by('name')
        
        # Placeholders/Empty labels
        self.fields['group'].empty_label = 'Select Group'
        self.fields['department'].empty_label = 'Select Department'
        self.fields['sub_group'].empty_label = 'Select Subgroup'
        self.fields['sub_group'].label = 'Subgroup'
        
        self.fields['code'].widget.attrs.update({
            'readonly': True,
            'placeholder': 'Auto-generated when saved, e.g. KPR0000001',
        })
        
        # Prepopulate helper fields on edit
        if self.instance and self.instance.pk:
            if self.instance.sub_group:
                self.fields['group'].initial = self.instance.sub_group.group_id
            elif self.instance.products.exists():
                first_product = self.instance.products.first()
                if first_product.subgroup:
                    self.fields['group'].initial = first_product.subgroup.group_id

    def clean(self):
        cleaned_data = super().clean()
        group = cleaned_data.get('group')
        sub_group = cleaned_data.get('sub_group')
        products = cleaned_data.get('products')

        if group and not sub_group and not products:
            subgroups = ProductSubgroup.objects.filter(group=group, deleted=False, status=1)
            all_products = Product.objects.filter(subgroup__in=subgroups, deleted=False, status=1)
            cleaned_data['products'] = all_products
        return cleaned_data

    class Meta:
        model = KPDMProgram
        fields = [
            'code',
            'department',
            'group',
            'sub_group',
            'products',
            'short_name',
            'initial',
            'name',
            'description',
            'status',
            'remark',
        ]
        widgets = {
            'code': forms.TextInput(attrs={'class': 'form-control'}),
            'department': forms.Select(attrs={'class': 'form-control'}),
            'sub_group': forms.Select(attrs={'class': 'form-control'}),
            'short_name': forms.TextInput(attrs={'class': 'form-control'}),
            'initial': forms.TextInput(attrs={'class': 'form-control'}),
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'remark': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }