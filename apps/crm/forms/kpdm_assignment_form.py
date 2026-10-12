from django import forms
from django.db.models import Q
from django.utils import timezone

from apps.crm.models.kpdm_models import (
    KPDMAssignment,
    KPDMContact,
    KPDMProgram,
    KPDMDepartment,
    KPDMTitle,
)
from apps.sales.models.customer_models import Customer


def get_program_subgroup_summary(instance):
    if not instance:
        return ''
    if instance.sub_group and instance.sub_group.name:
        return instance.sub_group.name
    if instance.group and instance.group.name:
        return instance.group.name
    return ''


def get_program_product_summary(instance):
    if not instance:
        return ''
    if instance.pk and instance.products.exists():
        return "|".join(instance.products.values_list('name', flat=True))
    return ''


class ProgramSelect(forms.Select):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex=subindex, attrs=attrs)
        instance = getattr(value, 'instance', None)

        if instance is not None:
            option['attrs']['data-department-id'] = instance.department_id or ''
            option['attrs']['data-subgroup-name'] = get_program_subgroup_summary(instance)
            option['attrs']['data-product-name'] = get_program_product_summary(instance)

        return option


class KPDMAssignmentForm(forms.ModelForm):
    ALLOWED_CUSTOMER_TYPE_IDS = [1, 2, 6]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        program_queryset = KPDMProgram.objects.filter(
            Q(deleted=False, status=1)
            | Q(pk=getattr(self.instance, 'program_id', None))
        ).select_related('department', 'group', 'sub_group').prefetch_related('products').order_by('name')
        selected_department_id = self.data.get(self.add_prefix('department')) or getattr(self.instance.department, 'pk', None)
        customer_queryset = Customer.objects.filter(
            Q(deleted=False, status=1, custtype_id__in=self.ALLOWED_CUSTOMER_TYPE_IDS)
            | Q(pk=getattr(self.instance, 'customer_id', None))
        ).distinct().order_by('name')

        self.fields['code'].disabled = True
        self.fields['code'].required = False
        self.fields['customer'].required = True
        self.fields['contact'].required = True
        self.fields['title_structural'].required = False
        self.fields['title_functional'].required = False
        self.fields['department'].required = True
        self.fields['program'].required = True
        self.fields['status'].required = False
        self.fields['status'].initial = KPDMAssignment._meta.get_field('status').default
        self.fields['name'].required = False
        self.fields['code'].widget.attrs.update({
            'readonly': True,
            'placeholder': 'Auto-generated when saved, e.g. KAS0000001',
        })
        self.fields['name'].widget.attrs.update({
            'placeholder': 'Auto-filled from contact and customer if left blank',
        })
        self.fields['customer'].queryset = customer_queryset
        self.fields['contact'].queryset = KPDMContact.objects.filter(
            Q(deleted=False, status=1)
            | Q(pk=getattr(self.instance, 'contact_id', None))
        ).order_by('name')
        self.fields['title_structural'].queryset = KPDMTitle.objects.filter(
            Q(deleted=False, status=1, type=KPDMTitle.TYPE_STRUCTURAL)
            | Q(pk=getattr(self.instance, 'title_structural_id', None))
        ).order_by('name')
        self.fields['title_functional'].queryset = KPDMTitle.objects.filter(
            Q(deleted=False, status=1, type=KPDMTitle.TYPE_FUNCTIONAL)
            | Q(pk=getattr(self.instance, 'title_functional_id', None))
        ).order_by('name')
        self.fields['department'].queryset = KPDMDepartment.objects.filter(
            Q(deleted=False, status=1)
            | Q(pk=getattr(self.instance, 'department_id', None))
        ).order_by('name')
        self.fields['program'].queryset = program_queryset
        self.fields['program'].label_from_instance = self.get_program_label
        self.fields['customer'].empty_label = 'Select Customer'
        self.fields['contact'].empty_label = 'Select Contact'
        self.fields['title_structural'].empty_label = 'Select Structural Title'
        self.fields['title_functional'].empty_label = 'Select Functional Title'
        self.fields['department'].empty_label = 'Select Department'
        self.fields['program'].empty_label = 'Select Program'

        if self.is_bound and selected_department_id:
            self.fields['program'].queryset = program_queryset.filter(department_id=selected_department_id)

    @staticmethod
    def get_program_label(obj):
        return obj.name

    def clean(self):
        cleaned_data = super().clean()
        department = cleaned_data.get('department')
        program = cleaned_data.get('program')
        effective_at = cleaned_data.get('effective_at')
        terminated_at = cleaned_data.get('terminated_at')

        if not effective_at:
            effective_at = timezone.localdate()
            cleaned_data['effective_at'] = effective_at

        if department and program and program.department_id != department.id:
            self.add_error('program', 'Selected program does not belong to the chosen department.')

        if effective_at and terminated_at and terminated_at < effective_at:
            self.add_error('terminated_at', 'Terminated date cannot be earlier than effective date.')

        if not effective_at and terminated_at and self.instance and self.instance.assigned_at:
            assigned_date = timezone.localtime(self.instance.assigned_at).date() if timezone.is_aware(self.instance.assigned_at) else self.instance.assigned_at.date()
            if terminated_at < assigned_date:
                self.add_error('terminated_at', 'Terminated date cannot be earlier than assigned date.')

        if not cleaned_data.get('title_structural') and not cleaned_data.get('title_functional'):
            self.add_error('title_structural', 'At least one title (Structural or Functional) must be specified.')

        customer = cleaned_data.get('customer')
        contact = cleaned_data.get('contact')
        program = cleaned_data.get('program')
        if customer and contact and program:
            duplicate_qs = KPDMAssignment.objects.filter(
                customer=customer,
                contact=contact,
                program=program,
                deleted=False
            )
            if self.instance and self.instance.pk:
                duplicate_qs = duplicate_qs.exclude(pk=self.instance.pk)
            if duplicate_qs.exists():
                self.add_error('program', 'Assignment dengan KPDM, Customer, dan Program yang sama sudah ada.')

        return cleaned_data

    class Meta:
        model = KPDMAssignment
        fields = [
            'code',
            'customer',
            'contact',
            'title_structural',
            'title_functional',
            'department',
            'program',
            'effective_at',
            'short_name',
            'initial',
            'name',
            'description',
            'status',
            'remark',
        ]
        widgets = {
            'code': forms.TextInput(attrs={'class': 'form-control'}),
            'customer': forms.Select(attrs={'class': 'form-control select2'}),
            'contact': forms.Select(attrs={'class': 'form-control select2'}),
            'title_structural': forms.Select(attrs={'class': 'form-control select2'}),
            'title_functional': forms.Select(attrs={'class': 'form-control select2'}),
            'department': forms.Select(attrs={'class': 'form-control select2'}),
            'program': ProgramSelect(attrs={'class': 'form-control select2'}),
            'effective_at': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'short_name': forms.TextInput(attrs={'class': 'form-control'}),
            'initial': forms.TextInput(attrs={'class': 'form-control'}),
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'remark': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }