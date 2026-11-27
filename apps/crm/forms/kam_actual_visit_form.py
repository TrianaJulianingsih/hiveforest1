from django import forms
from django.db.models import Q
from django.forms import BaseInlineFormSet, inlineformset_factory
from django.utils import timezone

from apps.crm.models.kpdm_models import (
    KAMActualVisit,
    KAMActualVisitItem,
    KAMVisitPlan,
    KAMVisitPlanItem,
    KPDMCompetitor,
    KPDMProgress,
    KPDMTender,
)


def _get_actual_visit_plan_statuses():
    return [KAMVisitPlan.PLAN_APPROVED]


def _available_plan_items(plan, current_instance=None):
    if not plan:
        return KAMVisitPlanItem.objects.none()

    queryset = (
        KAMVisitPlanItem.objects
        .filter(plan=plan)
        .select_related('assignment__customer', 'progress')
        .order_by('week', 'assignment__customer__name')
    )

    realized_planned_item_ids = list(
        KAMActualVisitItem.objects
        .filter(
            plan_item__plan=plan,
            plan_item__visit_type=KAMVisitPlanItem.VISIT_TYPE_PLANNED,
            actual_visit__deleted=False,
        )
        .exclude(pk=getattr(current_instance, 'pk', None))
        .values_list('plan_item_id', flat=True)
    )
    if realized_planned_item_ids:
        queryset = queryset.exclude(pk__in=realized_planned_item_ids)

    return queryset


class KAMActualVisitForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        self.is_reviewer = kwargs.pop('is_reviewer', False)
        super().__init__(*args, **kwargs)

        eligible_plans = KAMVisitPlan.objects.filter(
            deleted=False,
            plan_status__in=_get_actual_visit_plan_statuses(),
        ).select_related('cby')

        if not self.is_reviewer and self.user and getattr(self.user, 'is_authenticated', False):
            eligible_plans = eligible_plans.filter(cby=self.user)

        if not self.instance.pk:
            eligible_plans = eligible_plans.exclude(actual_visits__deleted=False)
        elif self.instance.plan_id:
            eligible_plans = eligible_plans | KAMVisitPlan.objects.filter(pk=self.instance.plan_id)

        self.fields['plan'].queryset = eligible_plans.distinct().order_by('-year', '-month', 'name')
        self.fields['code'].disabled = True
        self.fields['code'].required = False
        self.fields['code'].widget.attrs.update({
            'readonly': True,
            'placeholder': 'Auto-generated when saved',
            'class': 'form-control',
        })
        self.fields['name'].required = False
        self.fields['name'].widget.attrs.update({
            'class': 'form-control',
            'placeholder': 'Auto-filled from plan if left blank',
        })
        self.fields['plan'].widget.attrs.update({'class': 'form-control'})
        self.fields['description'].widget.attrs.update({'class': 'form-control', 'rows': 2})
        self.fields['remark'].widget.attrs.update({'class': 'form-control', 'rows': 2})
        self.fields['status'].widget.attrs.update({'class': 'form-control'})

    def clean(self):
        cleaned_data = super().clean()
        plan = cleaned_data.get('plan')

        if not plan:
            return cleaned_data

        if plan.plan_status not in _get_actual_visit_plan_statuses():
            raise forms.ValidationError('Actual visit hanya dapat dibuat dari plan yang sudah submitted atau approved.')

        duplicate_qs = KAMActualVisit.objects.filter(plan=plan, deleted=False)
        if self.instance.pk:
            duplicate_qs = duplicate_qs.exclude(pk=self.instance.pk)
        if duplicate_qs.exists():
            raise forms.ValidationError('Actual visit untuk plan ini sudah ada.')

        return cleaned_data

    class Meta:
        model = KAMActualVisit
        fields = ['plan', 'code', 'name', 'description', 'remark', 'status']
        widgets = {
            'plan': forms.Select(attrs={'class': 'form-control'}),
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'remark': forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }


class KAMActualVisitItemForm(forms.ModelForm):
    tender_select = forms.ChoiceField(
        choices=[('', '-- Pilih Tender / Non-Tender --')],
        required=False,
        label='Tender',
        widget=forms.Select(attrs={'class': 'form-control form-control-sm'})
    )
    tender_name = forms.CharField(
        required=False,
        label='Nama Tender Baru',
        widget=forms.TextInput(attrs={'class': 'form-control form-control-sm', 'placeholder': 'Contoh: Tender Alkes 2026'})
    )
    tender_status = forms.ChoiceField(
        choices=KPDMTender.TENDER_STATUS_CHOICES,
        required=False,
        label='Status Tender',
        widget=forms.Select(attrs={'class': 'form-control form-control-sm'})
    )
    tender_value = forms.CharField(
        required=False,
        label='Tender Value',
        widget=forms.TextInput(attrs={'class': 'form-control form-control-sm'})
    )
    kompetitor = forms.ModelMultipleChoiceField(
        queryset=KPDMCompetitor.objects.none(),
        required=False,
        label='Kompetitor',
        widget=forms.SelectMultiple(attrs={'class': 'form-control form-control-sm select2-competitor', 'multiple': 'multiple', 'data-placeholder': 'Select Competitor'})
    )
    kompetitor_values = forms.CharField(
        required=False,
        widget=forms.HiddenInput()
    )

    def has_changed(self):
        changed = super().has_changed()
        if not changed:
            return False

        if self.instance.pk:
            return True

        relevant_values = [
            self.data.get(self.add_prefix('plan_item')),
            self.data.get(self.add_prefix('overridden_contact_name')),
            self.data.get(self.add_prefix('visit_date')),
            self.data.get(self.add_prefix('visit_time')),
            self.data.get(self.add_prefix('meeting_place')),
            self.data.get(self.add_prefix('latitude')),
            self.data.get(self.add_prefix('longitude')),
            self.data.get(self.add_prefix('address')),
            self.data.get(self.add_prefix('progress')),
            self.data.get(self.add_prefix('tender_select')),
            self.data.get(self.add_prefix('tender_name')),
            self.data.get(self.add_prefix('tender_status')),
            self.data.get(self.add_prefix('tender_value')),
            self.data.get(self.add_prefix('kompetitor_values')),
            self.data.get(self.add_prefix('remark')),
        ]
        competitor_values = self.data.getlist(self.add_prefix('kompetitor'))
        return any(str(value).strip() for value in relevant_values) or any(str(value).strip() for value in competitor_values)

    def __init__(self, *args, **kwargs):
        plan = kwargs.pop('plan', None)
        super().__init__(*args, **kwargs)

        if not plan and getattr(self.instance, 'actual_visit_id', None):
            plan = self.instance.actual_visit.plan

        self.fields['plan_item'].queryset = _available_plan_items(plan, self.instance)
        self.fields['plan_item'].empty_label = 'Select Plan Item'
        self.fields['plan_item'].widget.attrs.update({'class': 'form-control form-control-sm'})
        self.fields['plan_item'].label_from_instance = lambda obj: (
            f"Week {obj.week} | {obj.get_visit_type_display()} | {obj.assignment}"
        )
        self.fields['overridden_contact_name'].required = False
        self.fields['overridden_contact_name'].widget.attrs.update({
            'class': 'form-control form-control-sm',
            'placeholder': 'Masukkan nama KPDM baru jika kontak dialihkan',
        })

        self.fields['visit_date'].widget = forms.DateInput(attrs={'class': 'form-control form-control-sm', 'type': 'date'})
        self.fields['visit_time'].widget = forms.TimeInput(attrs={'class': 'form-control form-control-sm', 'type': 'time'})
        self.fields['meeting_place'].required = False
        self.fields['meeting_place'].widget.attrs.update({
            'class': 'form-control form-control-sm',
            'placeholder': 'Masukkan nama tempat pertemuan',
        })
        self.fields['latitude'].widget.attrs.update({'class': 'form-control form-control-sm'})
        self.fields['longitude'].widget.attrs.update({'class': 'form-control form-control-sm'})
        self.fields['address'].widget.attrs.update({'class': 'form-control form-control-sm', 'rows': 2})
        progress_queryset = KPDMProgress.objects.filter(deleted=False).order_by('id')
        if self.instance.pk and self.instance.progress_id:
            progress_queryset = progress_queryset | KPDMProgress.objects.filter(pk=self.instance.progress_id)
        self.fields['progress'].queryset = progress_queryset.distinct()
        self.fields['progress'].label_from_instance = lambda obj: (
            f"{obj} (Deleted)" if obj.deleted else str(obj)
        )
        self.fields['progress'].required = False
        self.fields['progress'].widget.attrs.update({'class': 'form-control form-control-sm'})
        self.fields['activity'].widget.attrs.update({'class': 'form-control form-control-sm', 'rows': 2})
        self.fields['feedback'].widget.attrs.update({'class': 'form-control form-control-sm', 'rows': 2})
        self.fields['follow_up'].widget.attrs.update({'class': 'form-control form-control-sm', 'rows': 2})
        
        # Populate tender choices based on the assignment
        choices = [('', '-- Pilih Tender / Non-Tender --')]
        assignment = self.instance.assignment
        if not assignment:
            plan_item_id = self.initial.get('plan_item') or self.data.get(self.add_prefix('plan_item'))
            if plan_item_id:
                try:
                    from apps.crm.models.kpdm_models import KAMVisitPlanItem
                    plan_item = KAMVisitPlanItem.objects.get(pk=int(plan_item_id))
                    assignment = plan_item.assignment
                except (ValueError, TypeError, KAMVisitPlanItem.DoesNotExist):
                    pass

        if assignment:
            tenders = KPDMTender.objects.filter(assignment=assignment, deleted=False)
            ongoing_filter = Q(tender_status=KPDMTender.STATUS_ONGOING)
            if self.instance.tender_id:
                ongoing_filter |= Q(pk=self.instance.tender_id)
            
            for tender in tenders.filter(ongoing_filter).order_by('name'):
                choices.append((str(tender.pk), str(tender.name)))
                
        choices.append(('new', '+ Buat Tender Baru'))
        self.fields['tender_select'].choices = choices

        kompetitor_queryset = KPDMCompetitor.objects.filter(deleted=False, status=1).order_by('market_product__name', 'market_product__market_company__name', 'name')
        if self.instance.pk and self.instance.tender:
            kompetitor_queryset = kompetitor_queryset | self.instance.tender.kompetitor.all()
        self.fields['kompetitor'].queryset = kompetitor_queryset.distinct()
        
        # Populate initial values
        if self.instance.pk and self.instance.tender:
            self.fields['tender_select'].initial = str(self.instance.tender.pk)
            self.fields['tender_value'].initial = self.instance.tender.tender_value
            self.fields['tender_status'].initial = self.instance.tender.tender_status
            self.fields['kompetitor'].initial = self.instance.tender.kompetitor.all()
            
            # Serialize competitor values
            comp_vals = {
                str(tc.competitor_id): str(int(tc.value)) if tc.value is not None else ''
                for tc in self.instance.tender.tender_competitors.all()
            }
            import json
            self.fields['kompetitor_values'].initial = json.dumps(comp_vals)

        self.fields['kompetitor'].label_from_instance = lambda obj: (
            f"{obj} (Deleted)" if obj.deleted else str(obj)
        )
        self.fields['kompetitor'].required = False
        self.fields['kompetitor'].widget.attrs.update({'class': 'form-control form-control-sm select2-competitor', 'multiple': 'multiple', 'data-placeholder': 'Select Competitor'})
        self.fields['remark'].widget.attrs.update({'class': 'form-control form-control-sm'})

        if self.instance.pk and self.instance.is_submitted:
            for field in self.fields.values():
                field.disabled = True

    def save(self, commit=True):
        instance = super().save(commit=commit)
        
        def save_tender_fields():
            tender_sel = self.cleaned_data.get('tender_select')
            if not tender_sel:
                instance.tender = None
                instance.save(update_fields=['tender'])
            elif tender_sel == 'new':
                tender_name = self.cleaned_data.get('tender_name')
                tender_val = self.cleaned_data.get('tender_value')
                tender_status = self.cleaned_data.get('tender_status')
                kompetitor = self.cleaned_data.get('kompetitor')
                
                try:
                    import re
                    clean_val = re.sub(r'[^0-9]', '', str(tender_val))
                    tender_val_numeric = float(clean_val) if clean_val else None
                except ValueError:
                    tender_val_numeric = None
                
                assignment = instance.assignment
                if assignment:
                    cust_name = assignment.customer.name if assignment.customer else "Customer"
                    tender = KPDMTender.objects.create(
                        assignment=assignment,
                        name=tender_name or f"Tender {cust_name} - {timezone.now().year}",
                        tender_value=tender_val_numeric,
                        tender_status=tender_status or KPDMTender.STATUS_ONGOING,
                    )
                    
                    # Parse and save competitor values
                    comp_vals_str = self.cleaned_data.get('kompetitor_values') or '{}'
                    try:
                        import json
                        comp_vals = json.loads(comp_vals_str)
                    except ValueError:
                        comp_vals = {}
                        
                    if kompetitor:
                        from apps.crm.models.kpdm_models import KPDMTenderCompetitor
                        for comp in kompetitor:
                            comp_val = comp_vals.get(str(comp.pk))
                            try:
                                clean_comp_val = re.sub(r'[^0-9]', '', str(comp_val)) if comp_val else ''
                                comp_val_numeric = float(clean_comp_val) if clean_comp_val else None
                            except ValueError:
                                comp_val_numeric = None
                            
                            KPDMTenderCompetitor.objects.create(
                                tender=tender,
                                competitor=comp,
                                value=comp_val_numeric
                            )
                    
                    instance.tender = tender
                    instance.save(update_fields=['tender'])
            else:
                try:
                    tender = KPDMTender.objects.get(pk=int(tender_sel))
                except (ValueError, KPDMTender.DoesNotExist):
                    tender = None
                    
                if tender:
                    tender_val = self.cleaned_data.get('tender_value')
                    tender_status = self.cleaned_data.get('tender_status')
                    kompetitor = self.cleaned_data.get('kompetitor')
                    
                    try:
                        import re
                        clean_val = re.sub(r'[^0-9]', '', str(tender_val))
                        tender.tender_value = float(clean_val) if clean_val else None
                    except ValueError:
                        pass
                    
                    if tender_status:
                        tender.tender_status = int(tender_status)
                        
                    tender.save()
                    
                    # Parse and save competitor values
                    comp_vals_str = self.cleaned_data.get('kompetitor_values') or '{}'
                    try:
                        import json
                        comp_vals = json.loads(comp_vals_str)
                    except ValueError:
                        comp_vals = {}
                        
                    # Recreate relations
                    tender.tender_competitors.all().delete()
                    if kompetitor:
                        from apps.crm.models.kpdm_models import KPDMTenderCompetitor
                        import re
                        for comp in kompetitor:
                            comp_val = comp_vals.get(str(comp.pk))
                            try:
                                clean_comp_val = re.sub(r'[^0-9]', '', str(comp_val)) if comp_val else ''
                                comp_val_numeric = float(clean_comp_val) if clean_comp_val else None
                            except ValueError:
                                comp_val_numeric = None
                            
                            KPDMTenderCompetitor.objects.create(
                                tender=tender,
                                competitor=comp,
                                value=comp_val_numeric
                            )
                            
                    instance.tender = tender
                    instance.save(update_fields=['tender'])

        if commit:
            save_tender_fields()
        else:
            original_save_m2m = self.save_m2m
            def custom_save_m2m():
                original_save_m2m()
                save_tender_fields()
            self.save_m2m = custom_save_m2m
            
        return instance

    class Meta:
        model = KAMActualVisitItem
        fields = [
            'plan_item', 'overridden_contact_name', 'visit_date', 'visit_time', 'meeting_place', 'latitude', 'longitude', 'address',
            'progress', 'activity', 'feedback', 'follow_up', 'remark',
        ]
        widgets = {
            'meeting_place': forms.TextInput(attrs={'class': 'form-control form-control-sm', 'placeholder': 'Masukkan nama tempat pertemuan'}),
            'address': forms.Textarea(attrs={'class': 'form-control form-control-sm', 'rows': 2}),
            'activity': forms.Textarea(attrs={'class': 'form-control form-control-sm', 'rows': 2}),
            'feedback': forms.Textarea(attrs={'class': 'form-control form-control-sm', 'rows': 2}),
            'follow_up': forms.Textarea(attrs={'class': 'form-control form-control-sm', 'rows': 2}),
            'remark': forms.TextInput(attrs={'class': 'form-control form-control-sm'}),
        }


class BaseKAMActualVisitItemFormSet(BaseInlineFormSet):
    def __init__(self, *args, **kwargs):
        self.plan = kwargs.pop('plan', None)
        super().__init__(*args, **kwargs)

    def get_form_kwargs(self, index):
        kwargs = super().get_form_kwargs(index)
        kwargs['plan'] = self.plan
        return kwargs


KAMActualVisitItemFormSet = inlineformset_factory(
    KAMActualVisit,
    KAMActualVisitItem,
    form=KAMActualVisitItemForm,
    formset=BaseKAMActualVisitItemFormSet,
    extra=8,
    can_delete=True,
    min_num=0,
    validate_min=False,
)