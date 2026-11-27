from django import forms
from django.db.models import Q
from django.forms import inlineformset_factory
from django.utils import timezone

from apps.crm.models.kpdm_models import (
    KAMVisitPlan,
    KAMVisitPlanItem,
    KPDMAssignment,
    KPDMProgress,
    KPDMVisitTarget,
)


def _next_period(year, month):
    month += 1
    if month > 12:
        return year + 1, 1
    return year, month


def _get_default_plan_period(user):
    today = timezone.localdate()
    year, month = today.year, today.month

    if not user or not getattr(user, 'is_authenticated', False):
        return year, month

    for _ in range(24):
        if not KAMVisitPlan.objects.filter(
            cby=user,
            year=year,
            month=month,
            deleted=False,
        ).exists():
            return year, month
        year, month = _next_period(year, month)

    return year, month


class KAMVisitPlanForm(forms.ModelForm):
    def clean(self):
        cleaned_data = super().clean()
        year = cleaned_data.get('year')
        month = cleaned_data.get('month')

        if year and month:
            today = timezone.localdate()
            next_year, next_month = _next_period(today.year, today.month)

            # Determine override eligibility (Admin/NKAM)
            is_override = False
            if self.user:
                is_override = self.user.is_superuser or self.user.has_perm('crm.can_approve_kam_visit_plan')

            # 1. Month Restriction Validation
            if not is_override:
                if not self.instance.pk:
                    allowed_periods = [
                        (today.year, today.month),
                        (next_year, next_month),
                    ]
                    if (year, month) not in allowed_periods:
                        from django.core.exceptions import ValidationError
                        raise ValidationError('KAM hanya boleh membuat plan untuk bulan berjalan atau bulan depan.')
                else:
                    is_past = year < today.year or (year == today.year and month < today.month)
                    if is_past:
                        from django.core.exceptions import ValidationError
                        raise ValidationError('KAM tidak boleh mengedit atau mensubmit plan untuk periode yang sudah berlalu.')

            # 2. Duplicate Plan Validation
            owner = self.instance.cby or self.user
            if owner:
                duplicate_qs = KAMVisitPlan.objects.filter(
                    cby=owner,
                    year=year,
                    month=month,
                    deleted=False
                )
                if self.instance.pk:
                    duplicate_qs = duplicate_qs.exclude(pk=self.instance.pk)
                if duplicate_qs.exists():
                    from django.core.exceptions import ValidationError
                    raise ValidationError(f'Plan untuk periode {month:02d}/{year} sudah ada untuk KAM ini.')

        return cleaned_data

    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)

        visit_target_queryset = KPDMVisitTarget.objects.filter(deleted=False, terminated_at__isnull=True)
        if self.instance.pk and self.instance.visit_target_id:
            visit_target_queryset = KPDMVisitTarget.objects.filter(
                Q(pk=self.instance.visit_target_id) |
                Q(deleted=False, terminated_at__isnull=True)
            )
        self.fields['visit_target'].queryset = visit_target_queryset.order_by('-year', '-month')
        self.fields['visit_target'].empty_label = 'Auto-match from year/month'
        self.fields['visit_target'].required = False
        self.fields['code'].disabled = True
        self.fields['code'].required = False
        self.fields['code'].widget.attrs.update({
            'readonly': True,
            'placeholder': 'Auto-generated when saved',
        })
        self.fields['name'].required = False
        self.fields['name'].widget.attrs.update({
            'placeholder': 'Auto-filled from period if left blank',
        })
        self.fields['status'].required = False
        self.fields['status'].initial = KAMVisitPlan._meta.get_field('status').default

        if not self.instance.pk and not self.is_bound:
            default_year, default_month = _get_default_plan_period(self.user)
            self.fields['year'].initial = default_year
            self.fields['month'].initial = default_month

    class Meta:
        model = KAMVisitPlan
        fields = [
            'code', 'year', 'month',
            'visit_target', 'plan_status',
            'name', 'description', 'remark', 'status',
        ]
        widgets = {
            'code': forms.TextInput(attrs={'class': 'form-control'}),
            'year': forms.NumberInput(attrs={'class': 'form-control', 'min': '2020', 'max': '2099'}),
            'month': forms.NumberInput(attrs={'class': 'form-control', 'min': '1', 'max': '12'}),
            'visit_target': forms.Select(attrs={'class': 'form-control'}),
            'plan_status': forms.Select(attrs={'class': 'form-control'}),
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'remark': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }


class KAMVisitPlanItemForm(forms.ModelForm):
    def has_changed(self):
        changed = super().has_changed()
        if not changed:
            return False

        if self.instance.pk:
            return True

        assignment = self.data.get(self.add_prefix('assignment'))
        week = self.data.get(self.add_prefix('week'))
        progress = self.data.get(self.add_prefix('progress'))

        # visit_type is auto-populated by the UI and should not, by itself,
        # make an otherwise empty extra row fail validation.
        return any(str(value).strip() for value in [assignment, week, progress])

    def clean(self):
        cleaned_data = super().clean()
        if self.instance.pk and self.instance.actual_items.exists():
            if self.cleaned_data.get('DELETE'):
                raise forms.ValidationError('Item visit tidak dapat dihapus karena kunjungan aktual telah direalisasikan.')
            if self.has_changed():
                raise forms.ValidationError('Item visit tidak dapat diubah karena kunjungan aktual telah direalisasikan.')
        return cleaned_data

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        assignment_queryset = (
            KPDMAssignment.objects
            .filter(deleted=False, approval_status__in=[KPDMAssignment.APPROVAL_APPROVED, KPDMAssignment.APPROVAL_PENDING])
            .select_related('contact__person', 'customer')
            .order_by('customer__name')
        )
        if self.instance.pk and self.instance.assignment_id:
            assignment_queryset = assignment_queryset | KPDMAssignment.objects.filter(pk=self.instance.assignment_id)
        self.fields['assignment'].queryset = assignment_queryset.distinct()
        
        self.fields['assignment'].label_from_instance = lambda obj: (
            f"{obj} (Deleted)" if obj.deleted else
            (f"{obj} (unverified)" if obj.approval_status == KPDMAssignment.APPROVAL_PENDING else str(obj))
        )
        self.fields['assignment'].empty_label = 'Select Assignment'
        
        progress_queryset = KPDMProgress.objects.filter(deleted=False).order_by('id')
        if self.instance.pk and self.instance.progress_id:
            progress_queryset = progress_queryset | KPDMProgress.objects.filter(pk=self.instance.progress_id)
        self.fields['progress'].queryset = progress_queryset.distinct()
        
        self.fields['progress'].label_from_instance = lambda obj: (
            f"{obj} (Deleted)" if obj.deleted else str(obj)
        )
        self.fields['progress'].empty_label = '---------'
        self.fields['progress'].required = False
        self.fields['visit_type'].choices = KAMVisitPlanItem.VISIT_TYPE_CHOICES
        self.fields['week'].choices = KAMVisitPlanItem.WEEK_CHOICES

        self.is_realized = False
        if self.instance.pk:
            self.is_realized = self.instance.actual_items.exists()

        plan = getattr(self.instance, 'plan', None)
        if (
            self.instance.pk
            and plan
            and plan.allows_only_unplanned_items
            and self.instance.visit_type == KAMVisitPlanItem.VISIT_TYPE_PLANNED
        ) or self.is_realized or (self.instance.pk and self.instance.is_approved):
            self.fields['assignment'].disabled = True
            self.fields['visit_type'].disabled = True
            self.fields['week'].disabled = True
            self.fields['progress'].disabled = True

    class Meta:
        model = KAMVisitPlanItem
        fields = ['assignment', 'visit_type', 'week', 'progress']
        widgets = {
            'assignment': forms.Select(attrs={'class': 'form-control form-control-sm'}),
            'visit_type': forms.Select(attrs={'class': 'form-control form-control-sm'}),
            'week': forms.RadioSelect(),
            'progress': forms.Select(attrs={'class': 'form-control form-control-sm'}),  # ganti dari TextInput
        }


KAMVisitPlanItemFormSet = inlineformset_factory(
    KAMVisitPlan,
    KAMVisitPlanItem,
    form=KAMVisitPlanItemForm,
    extra=0,
    can_delete=True,
    min_num=0,
    validate_min=False,
)
