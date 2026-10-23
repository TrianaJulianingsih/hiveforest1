import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError
from django.db.models import Case, CharField, Count, IntegerField, Q, Value, When
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.dateformat import format as date_format
from django.views.decorators.http import require_POST
from django.views.generic import DetailView

from apps.base.datatable.views_datatable import AjaxDatatable
from apps.base.mixins import ModelMetadataMixin
from apps.base.models.utils_models import build_or_filter, get_nested_attr, toggle_status
from apps.base.views.generic_views import GenericListView, SoftDelete
from apps.crm.forms.kam_visit_plan_form import (
    KAMVisitPlanForm,
    KAMVisitPlanItemFormSet,
)
from apps.crm.models.kpdm_models import KAMVisitPlan, KAMVisitPlanItem, KPDMAssignment


def _count_working_days_in_month(year, month):
    """Count Monday-Friday days in a given month."""
    try:
        year = int(year)
        month = int(month)
        if month < 1 or month > 12:
            return 0
    except (TypeError, ValueError):
        return 0

    first_day = datetime.date(year, month, 1)
    next_month = datetime.date(year + (month // 12), (month % 12) + 1, 1)
    total_days = (next_month - first_day).days
    return sum(
        1
        for day in range(total_days)
        if datetime.date(year, month, day + 1).weekday() < 5
    )


def _get_effective_target_count(visit_target, year, month):
    if not visit_target:
        return None
    working_days = _count_working_days_in_month(year, month)
    return visit_target.target_count * working_days


class This:
    namespace = 'crm'
    model = KAMVisitPlan
    model_lower = 'kamvisitplan'
    form_template = 'crm/kam_visit_plan/form.html'
    form_class = KAMVisitPlanForm
    url_edit = f'{namespace}:{model_lower}-edit'
    url_list = f'{namespace}:{model_lower}-list'
    ph_1 = 'Use | splitter'
    columns = [
        {'index': 1, 'name': 'kam', 'label': 'KAM', 'field': 'cby__username', 'type': 'text', 'placeholder': 'KAM', 'searchable': True, 'lookup': 'icontains'},
        {'index': 2, 'name': 'year', 'label': 'Year', 'field': 'year', 'type': 'text', 'placeholder': 'Year', 'searchable': True, 'lookup': 'icontains'},
        {'index': 3, 'name': 'month', 'label': 'Month', 'field': 'month', 'type': 'text', 'placeholder': 'Month', 'searchable': True, 'lookup': 'icontains'},
        {'index': 4, 'name': 'target_count', 'label': 'Target', 'field': 'visit_target__target_count', 'type': 'text', 'placeholder': '', 'searchable': False, 'lookup': 'icontains'},
        {'index': 5, 'name': 'item_count', 'label': 'Items', 'field': 'item_total', 'type': 'text', 'placeholder': '', 'searchable': False, 'lookup': 'icontains'},
        {'index': 6, 'name': 'plan_status', 'label': 'Plan Status', 'field': 'plan_status_label', 'type': 'dropdown', 'searchable': True, 'lookup': 'iexact', 'options': [
            {'value': '', 'label': 'All'},
            {'value': 'Draft', 'label': 'Draft'},
            {'value': 'Submitted', 'label': 'Submitted'},
            {'value': 'Approved', 'label': 'Approved'},
            {'value': 'Revise', 'label': 'Revise'},
        ]},
        {'index': 7, 'name': 'status', 'label': 'Status', 'field': 'status_label', 'type': 'dropdown', 'searchable': True, 'lookup': 'iexact', 'options': [
            {'value': '', 'label': 'All'},
            {'value': 'Active', 'label': 'Active'},
            {'value': 'Inactive', 'label': 'Inactive'},
        ]},
    ]


class List(ModelMetadataMixin, GenericListView):
    template_name = 'crm/kam_visit_plan/list.html'
    namespace = This.namespace
    model = This.model
    columns = This.columns

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        is_approver = self.request.user.has_perm('crm.can_approve_kam_visit_plan')
        context['is_approver'] = is_approver
        context['columns'] = self.columns
        context['page_title'] = 'KAM Visit Plan'
        context['card_title'] = 'KAM Visit Plan List'
        context['add_url'] = reverse_lazy(f'{This.namespace}:{This.model_lower}-add')
        context['custom_js'] = 'custom/js/kam-visit-plan_list.js'
        context['table_id'] = 'kamvisitplan_table'
        context['tbody_id'] = 'kamvisitplan_tbody'
    
        return context


class Ajax(AjaxDatatable):
    model = This.model
    default_order_column = 0
    default_order_dir = 'asc'
    select = ['visit_target', 'cby']
    annotate = {
        'item_total': Count('items'),
        'status_label': Case(
            When(status=1, then=Value('Active')),
            When(status=0, then=Value('Inactive')),
            default=Value(''),
            output_field=CharField(),
        ),
        'plan_status_label': Case(
            When(plan_status=KAMVisitPlan.PLAN_DRAFT, then=Value('Draft')),
            When(plan_status=KAMVisitPlan.PLAN_SUBMITTED, then=Value('Submitted')),
            When(plan_status=KAMVisitPlan.PLAN_APPROVED, then=Value('Approved')),
            When(plan_status=KAMVisitPlan.PLAN_REVISE, then=Value('Revise')),
            default=Value(''),
            output_field=CharField(),
        ),
    }

    def dispatch(self, request, *args, **kwargs):
        self.columns = List.columns
        return super().dispatch(request, *args, **kwargs)

    def _build_kam_filter(self, value):
        return (
            Q(cby__first_name__icontains=value)
            | Q(cby__last_name__icontains=value)
            | Q(cby__username__icontains=value)
        )

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        # NKAM (approver) can view all plans, while KAM sees only own plans.
        if not user.has_perm('crm.can_approve_kam_visit_plan'):
            qs = qs.filter(cby=user)
        return qs

    def get_search_filter(self, search_value):
        search_q = super().get_search_filter(search_value)
        return search_q | self._build_kam_filter(search_value)

    def apply_column_filters(self, qs, request):
        for idx, col in enumerate(self.columns, start=1):
            val = request.GET.get(f"columns[{idx}][search][value]", "").strip()
            if not val:
                continue

            if col.get('name') == 'kam':
                if '|' in val:
                    kam_q = Q()
                    for part in [item.strip() for item in val.split('|') if item.strip()]:
                        kam_q |= self._build_kam_filter(part)
                    qs = qs.filter(kam_q)
                else:
                    qs = qs.filter(self._build_kam_filter(val))
                continue

            field = col['field']
            lookup = col.get('lookup', 'icontains')
            val_lower = val.lower()

            if val_lower in {'__blank__', 'blank', 'empty', 'null', 'none', 'n/a'}:
                null_field = field[:-6] if field.endswith('__name') else field
                qs = qs.filter(Q(**{f"{null_field}__isnull": True}) | Q(**{f"{null_field}": ''}))
                continue

            full_field = f"{field}__{lookup}"
            try:
                if '|' in val:
                    qs = qs.filter(build_or_filter(full_field, val))
                else:
                    qs = qs.filter(Q(**{full_field: val}))
            except Exception:
                qs = qs.none()
        return qs

    def get_order_field(self, request):
        col_index = request.GET.get('order[0][column]')
        order_dir = request.GET.get('order[0][dir]', 'asc')
        try:
            field = self.columns[int(col_index)]['field']
        except (TypeError, ValueError, IndexError):
            field = self.columns[self.default_order_column]['field']
        return f'-{field}' if order_dir == 'desc' else field

    def format_row(self, obj):
        row = {'id': str(obj.id)}
        for col in self.columns:
            field = col['field']
            key = col.get('name', field)
            try:
                value = get_nested_attr(obj, field, '')
            except Exception:
                value = ''
            if isinstance(value, (datetime.date, datetime.datetime)):
                value = date_format(value, 'Y-m-d')
            row[key] = str(value) if value is not None else ''
        if obj.cby:
            full_name = obj.cby.get_full_name().strip()
            row['kam'] = full_name or obj.cby.username
        else:
            row['kam'] = ''
        row['cby_id'] = str(obj.cby_id) if obj.cby_id is not None else ''
        row['name'] = str(obj.name) if obj.name is not None else ''
        
        return row


def _get_active_item_forms(formset):
    return [form for form in formset.forms if form.cleaned_data and not form.cleaned_data.get('DELETE')]


def _resolve_plan_visit_target(plan):
    if plan.visit_target_id:
        return plan.visit_target
    try:
        plan.visit_target = KAMVisitPlan._meta.get_field('visit_target').related_model.objects.get(
            year=plan.year,
            month=plan.month,
            terminated_at__isnull=True,
            deleted=False,
        )
    except KAMVisitPlan._meta.get_field('visit_target').related_model.DoesNotExist:
        pass
    return plan.visit_target


def _get_plan_status_label(plan):
    return plan.get_plan_status_display()


def _validate_submitted_plan_item_changes(formset):
    is_valid = True
    for form in formset.forms:
        if not hasattr(form, 'cleaned_data') or not form.cleaned_data:
            continue

        visit_type = form.cleaned_data.get('visit_type')
        instance = form.instance

        if instance.pk and instance.visit_type == KAMVisitPlanItem.VISIT_TYPE_PLANNED and form.has_changed():
            form.add_error(None, 'Item planned pada plan yang sudah submitted tidak bisa diubah lagi.')
            is_valid = False
            continue

        if not instance.pk and form.has_changed() and visit_type != KAMVisitPlanItem.VISIT_TYPE_UNPLANNED:
            form.add_error('visit_type', 'Plan yang sudah submitted hanya boleh menambah item unplanned.')
            is_valid = False

    return is_valid


def _get_plan_action(request):
    return 'submit' if request.POST.get('action') == 'submit' else 'save'


def _bind_plan_owner(plan, user):
    if user and user.is_authenticated:
        plan.cby = user
    return plan


def _validate_unique_plan_period(form, plan, user):
    if not user or not user.is_authenticated:
        return True

    duplicate_qs = KAMVisitPlan.objects.filter(
        cby=user,
        year=plan.year,
        month=plan.month,
        deleted=False,
    )
    if plan.pk:
        duplicate_qs = duplicate_qs.exclude(pk=plan.pk)

    if duplicate_qs.exists():
        form.add_error(None, f'Plan untuk periode {plan.month:02d}/{plan.year} sudah ada untuk KAM ini.')
        return False

    return True


def _validate_plan_counts(request, plan, formset, mode):
    # Target count is informational only; do not block save/submit.
    return True


def _get_submit_rejection_message(plan, formset, request):
    # Target count is informational only; submit is not rejected by count.
    return None


def _build_item_form_error_summary(formset):
    error_summary = []
    for index, item_form in enumerate(formset.forms, start=1):
        if not item_form.errors:
            continue
        for field, errors in item_form.errors.items():
            field_label = 'Item' if field == '__all__' else field
            for error in errors:
                error_summary.append(f'Item {index} - {field_label}: {error}')
    return error_summary


def _build_form_error_summary(form):
    error_summary = []
    for field, errors in form.errors.items():
        if field == '__all__':
            field_label = 'Form'
        else:
            bound_field = form[field]
            field_label = bound_field.label or field
        for error in errors:
            error_summary.append(f'{field_label}: {error}')
    return error_summary


def _get_dinkes_customers():
    assignments = (
        KPDMAssignment.objects
        .filter(deleted=False, terminated_at__isnull=True, customer__isnull=False)
        .select_related('customer')
        .order_by('customer__name')
    )
    customers = []
    seen = set()
    for assignment in assignments:
        if assignment.customer_id and assignment.customer_id not in seen:
            seen.add(assignment.customer_id)
            customers.append({'id': assignment.customer_id, 'name': assignment.customer.name})
    return customers


@login_required
def plan_add(request):
    if request.method == 'POST':
        form = KAMVisitPlanForm(request.POST, user=request.user)
        _bind_plan_owner(form.instance, request.user)
        formset = KAMVisitPlanItemFormSet(request.POST)
        if form.is_valid() and formset.is_valid():
            plan = _bind_plan_owner(form.save(commit=False), request.user)
            formset.instance = plan
            if not _validate_unique_plan_period(form, plan, request.user):
                return render(request, This.form_template, _form_context('add', form, formset, plan=plan, request=request))
            if not _validate_plan_counts(request, plan, formset, 'add'):
                return render(request, This.form_template, _form_context('add', form, formset, plan=plan, request=request))

            submit_rejection_message = _get_submit_rejection_message(plan, formset, request)

            plan.plan_status = (
                KAMVisitPlan.PLAN_DRAFT
                if submit_rejection_message
                else KAMVisitPlan.PLAN_SUBMITTED if _get_plan_action(request) == 'submit' else KAMVisitPlan.PLAN_DRAFT
            )
            try:
                plan.save(user=request.user)
            except IntegrityError:
                form.add_error(None, f'Plan untuk periode {plan.month:02d}/{plan.year} sudah ada untuk KAM ini.')
                return render(request, This.form_template, _form_context('add', form, formset, plan=plan, request=request))
            formset.instance = plan
            items = formset.save(commit=False)

            for item in items:
                item.plan = plan
                item.save()
            formset.save_m2m()
            if submit_rejection_message:
                messages.error(request, submit_rejection_message)
            elif plan.plan_status == KAMVisitPlan.PLAN_SUBMITTED:
                messages.success(request, 'KAM Visit Plan berhasil disubmit.')
                from apps.crm.views.kam_actual_visit_views import _ensure_actual_visit_for_plan
                _ensure_actual_visit_for_plan(plan)
            else:
                messages.success(request, 'KAM Visit Plan berhasil disimpan sebagai draft.')
            return redirect(reverse(This.url_list))
        # re-render with errors
        return render(request, This.form_template, _form_context('add', form, formset, plan=form.instance, request=request))
    else:
        form = KAMVisitPlanForm(user=request.user)
        formset = KAMVisitPlanItemFormSet()
    return render(request, This.form_template, _form_context('add', form, formset, request=request))


@login_required
def plan_edit(request, pk):
    plan = get_object_or_404(This.model, pk=pk)
    
    from django.utils import timezone
    current_date = timezone.localdate()
    is_past_period = plan.year < current_date.year or (plan.year == current_date.year and plan.month < current_date.month)
    is_approver = request.user.has_perm('crm.can_approve_kam_visit_plan')
    
    if is_past_period and not is_approver:
        messages.error(request, 'Tidak dapat mengedit atau mensubmit plan untuk periode yang sudah berlalu.')
        return redirect(reverse(This.url_list))

    submitted_plan_mode = plan.allows_only_unplanned_items
    original_plan_status = plan.plan_status
    action = request.POST.get('action')

    if request.method == 'POST' and is_approver and plan.plan_status == KAMVisitPlan.PLAN_SUBMITTED:
        items = plan.items.filter(visit_type=KAMVisitPlanItem.VISIT_TYPE_PLANNED)
        has_revision = False
        for item in items:
            if item.approval_status == KAMVisitPlanItem.ITEM_APPROVED:
                continue
            
            approve_key = f'approve_item_{item.pk}'
            reason_key = f'revise_reason_item_{item.pk}'
            
            is_approved = approve_key in request.POST
            if is_approved:
                item.approval_status = KAMVisitPlanItem.ITEM_APPROVED
                item.revise_reason = None
            else:
                item.approval_status = KAMVisitPlanItem.ITEM_REVISED
                item.revise_reason = request.POST.get(reason_key, '').strip()
                has_revision = True
            item.save()
        
        if has_revision:
            plan.plan_status = KAMVisitPlan.PLAN_REVISE
            messages.success(request, 'Review selesai. Beberapa item direvisi, plan dikembalikan untuk direvisi.')
        else:
            plan.plan_status = KAMVisitPlan.PLAN_APPROVED
            messages.success(request, 'Review selesai. Semua item disetujui.')
            from apps.crm.views.kam_actual_visit_views import _ensure_actual_visit_for_plan
            _ensure_actual_visit_for_plan(plan)
            
        plan.save(user=request.user)
        return redirect(reverse(This.url_list))

    if request.method == 'POST':
        form = KAMVisitPlanForm(request.POST, instance=plan, user=request.user)
        _bind_plan_owner(form.instance, plan.cby or request.user)
        formset = KAMVisitPlanItemFormSet(request.POST, instance=plan)
        if form.is_valid() and formset.is_valid():
            plan = _bind_plan_owner(form.save(commit=False), plan.cby or request.user)
            if not _validate_unique_plan_period(form, plan, plan.cby or request.user):
                return render(request, This.form_template, _form_context('edit', form, formset, plan=plan, request=request))
            if submitted_plan_mode and not _validate_submitted_plan_item_changes(formset):
                return render(request, This.form_template, _form_context('edit', form, formset, plan=plan, request=request))
            if not _validate_plan_counts(request, plan, formset, 'edit'):
                return render(request, This.form_template, _form_context('edit', form, formset, plan=plan, request=request))

            submit_rejection_message = _get_submit_rejection_message(plan, formset, request)

            plan.plan_status = (
                original_plan_status
                if submitted_plan_mode
                else KAMVisitPlan.PLAN_DRAFT
                if submit_rejection_message
                else KAMVisitPlan.PLAN_SUBMITTED if _get_plan_action(request) == 'submit' else KAMVisitPlan.PLAN_DRAFT
            )
            try:
                plan.save(user=request.user)
            except IntegrityError:
                form.add_error(None, f'Plan untuk periode {plan.month:02d}/{plan.year} sudah ada untuk KAM ini.')
                return render(request, This.form_template, _form_context('edit', form, formset, plan=plan, request=request))
            items = formset.save(commit=False)
            for item in items:
                item.plan = plan
                item.save()
            for item in formset.deleted_objects:
                item.delete()
            formset.save_m2m()

            if plan.plan_status == KAMVisitPlan.PLAN_SUBMITTED:
                plan.items.filter(approval_status=KAMVisitPlanItem.ITEM_REVISED).update(
                    approval_status=KAMVisitPlanItem.ITEM_PENDING
                )

            if plan.plan_status in [KAMVisitPlan.PLAN_SUBMITTED, KAMVisitPlan.PLAN_APPROVED]:
                from apps.crm.views.kam_actual_visit_views import _ensure_actual_visit_for_plan
                _ensure_actual_visit_for_plan(plan)

            if submit_rejection_message:
                messages.error(request, submit_rejection_message)
            elif submitted_plan_mode:
                messages.success(request, 'Unplanned visit berhasil diperbarui pada plan ini.')
            elif plan.plan_status == KAMVisitPlan.PLAN_SUBMITTED:
                messages.success(request, 'KAM Visit Plan berhasil disubmit.')
            elif is_approver and plan.plan_status == KAMVisitPlan.PLAN_APPROVED:
                messages.success(request, 'KAM Visit Plan berhasil disetujui.')
            else:
                messages.success(request, 'Perubahan berhasil disimpan sebagai draft.')
            return redirect(reverse(This.url_list))
        messages.error(request, 'Data tidak bisa disimpan. Periksa error validasi pada form dan item visit plan.')
        return render(request, This.form_template, _form_context('edit', form, formset, plan=plan, request=request))
    else:
        form = KAMVisitPlanForm(instance=plan, user=request.user)
        formset = KAMVisitPlanItemFormSet(instance=plan)
    return render(request, This.form_template, _form_context('edit', form, formset, plan=plan, request=request))


def _form_context(mode, form, formset, plan=None, request=None):
    from apps.crm.models.kpdm_models import KPDMVisitTarget
    current_plan = plan or getattr(form, 'instance', None)
    target_count = None
    item_count = 0
    visit_target_label = ''
    is_approver = request.user.has_perm('crm.can_approve_kam_visit_plan') if request else False
    if current_plan and current_plan.visit_target:
        target_count = _get_effective_target_count(current_plan.visit_target, current_plan.year, current_plan.month)
        item_count = current_plan.item_count
        visit_target_label = str(current_plan.visit_target)
    elif mode == 'add':
        # Try to resolve from the current add-mode period.
        year  = form['year'].value()  or form.fields['year'].initial
        month = form['month'].value() or form.fields['month'].initial
        try:
            vt = KPDMVisitTarget.objects.get(
                year=int(year), month=int(month),
                terminated_at__isnull=True, deleted=False,
            )
            visit_target_label = str(vt)
            target_count = _get_effective_target_count(vt, year, month)
        except (KPDMVisitTarget.DoesNotExist, TypeError, ValueError):
            pass
    plan_status_label = (
        _get_plan_status_label(current_plan)
        if current_plan and current_plan.pk else
        'Draft'
    )
    return {
        'mode': mode,
        'form': form,
        'form_error_summary': _build_form_error_summary(form),
        'item_formset': formset,
        'item_form_error_summary': _build_item_form_error_summary(formset),
        'kamvisitplan': plan,
        'is_approver' : is_approver,
        'allow_submit': mode != 'view' and not (current_plan and current_plan.allows_only_unplanned_items),
        'submitted_plan_mode': bool(current_plan and current_plan.allows_only_unplanned_items),
        'planned_visit_type': KAMVisitPlanItem.VISIT_TYPE_PLANNED,
        'unplanned_visit_type': KAMVisitPlanItem.VISIT_TYPE_UNPLANNED,
        'plan_status_label': plan_status_label,
        'target_count': target_count,
        'item_count': item_count,
        'visit_target_label': visit_target_label,
        'page_title': 'Tambah Unplanned Visit' if (mode == 'edit' and bool(current_plan and current_plan.allows_only_unplanned_items)) else ('Edit KAM Visit Plan' if mode == 'edit' else 'Create KAM Visit Plan'),
        'card_title': 'Tambah Unplanned Visit' if (mode == 'edit' and bool(current_plan and current_plan.allows_only_unplanned_items)) else ('Edit KAM Visit Plan' if mode == 'edit' else 'Create KAM Visit Plan'),
        'list_url': reverse_lazy(This.url_list),
        'dinkes_customers': _get_dinkes_customers(),
    }


@login_required
@require_POST
def change_status(request, pk):
    obj = get_object_or_404(This.model, pk=pk)
    _, label = toggle_status(obj, request.user)
    messages.success(request, f"{This.model.__name__} '{obj.name}' has been {label}.")
    return redirect(
        request.GET.get('next')
        or request.POST.get('next')
        or reverse(This.url_edit, args=[obj.pk])
    )


class Detail(DetailView):
    model = This.model
    template_name = This.form_template

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        plan = self.object
        context['is_approver'] = self.request.user.has_perm('crm.can_approve_kam_visit_plan')
        context['mode'] = 'view'
        context['kamvisitplan'] = plan
        context['page_title'] = f'View KAM Visit Plan: {plan.name}'
        context['card_title'] = 'View KAM Visit Plan'
        context['list_url'] = reverse_lazy(This.url_list)
        context['plan_status_label'] = _get_plan_status_label(plan)
        context['allow_submit'] = False
        context['submitted_plan_mode'] = plan.allows_only_unplanned_items
        context['planned_visit_type'] = KAMVisitPlanItem.VISIT_TYPE_PLANNED
        context['unplanned_visit_type'] = KAMVisitPlanItem.VISIT_TYPE_UNPLANNED
        context['target_count'] = _get_effective_target_count(plan.visit_target, plan.year, plan.month)
        context['item_count'] = plan.item_count
        items_queryset = plan.items.select_related(
            'assignment__customer',
            'assignment__department',
            'assignment__program',
            'assignment__contact__person',
            'progress',
        )
        context['planned_items'] = items_queryset.filter(visit_type=KAMVisitPlanItem.VISIT_TYPE_PLANNED)
        context['unplanned_items'] = items_queryset.filter(visit_type=KAMVisitPlanItem.VISIT_TYPE_UNPLANNED)
        context['visit_target_label'] = (
            str(plan.visit_target)
            if plan.visit_target
            else 'Tidak ditemukan untuk periode ini'
        )

        form = KAMVisitPlanForm(instance=plan, user=self.request.user)
        for field in form.fields.values():
            field.widget.attrs['readonly'] = 'readonly'
            field.widget.attrs['disabled'] = 'disabled'
        context['form'] = form
        return context


class SoftDel(SoftDelete):
    model = This.model
    namespace = This.namespace
    url_list = This.url_list


@login_required
def get_customers_for_contact(request):
    """AJAX: returns all customers that have an active KPDMAssignment."""
    return JsonResponse({'customers': _get_dinkes_customers()})


@login_required
def get_assignments_by_customers(request):
    """AJAX: given customer_ids[], return all active KPDMAssignments grouped by customer."""
    customer_ids = request.GET.getlist('customer_ids[]')

    if not customer_ids:
        return JsonResponse({'assignments': []})

    assignments = (
        KPDMAssignment.objects
        .filter(
            customer_id__in=customer_ids,
            deleted=False,
            terminated_at__isnull=True,
            approval_status__in=[KPDMAssignment.APPROVAL_APPROVED, KPDMAssignment.APPROVAL_PENDING],
        )
        .select_related('contact__person', 'customer')
        .order_by('customer__name', 'id')
    )
    data = [
        {
            'id': a.id,
            'label': f"{a} (unverified)" if a.approval_status == KPDMAssignment.APPROVAL_PENDING else str(a),
            'customer_id': a.customer_id,
            'customer_name': a.customer.name if a.customer else '',
        }
        for a in assignments
    ]
    return JsonResponse({'assignments': data})


@login_required
def get_visit_target_for_period(request):
    """AJAX: returns the active KPDMVisitTarget label for the given year/month."""
    from apps.crm.models.kpdm_models import KPDMVisitTarget
    year  = request.GET.get('year')
    month = request.GET.get('month')
    if not year or not month:
        return JsonResponse({'label': None})
    try:
        vt = KPDMVisitTarget.objects.get(
            year=int(year), month=int(month),
            terminated_at__isnull=True, deleted=False,
        )
        effective_target_count = _get_effective_target_count(vt, year, month)
        return JsonResponse({'label': str(vt), 'target_count': effective_target_count})
    except KPDMVisitTarget.DoesNotExist:
        return JsonResponse({'label': None})
