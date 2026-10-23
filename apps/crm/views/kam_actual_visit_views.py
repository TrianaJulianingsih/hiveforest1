import datetime
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.db.models import Case, CharField, Count, DateTimeField, IntegerField, OuterRef, Q, Subquery, Value, When
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.dateformat import format as date_format
from django.views.decorators.http import require_POST
from django.views.generic import DetailView

from apps.base.datatable.views_datatable import AjaxDatatable
from apps.base.mixins import ModelMetadataMixin
from apps.base.models.utils_models import build_or_filter, get_nested_attr, toggle_status
from apps.base.views.generic_views import GenericListView, SoftDelete
from apps.crm.forms.kam_actual_visit_form import KAMActualVisitForm, KAMActualVisitItemFormSet
from apps.crm.models.kpdm_models import KAMActualVisit, KAMActualVisitItem, KAMVisitPlan, KAMVisitPlanItem, KPDMCompetitor, KPDMProgress


def _can_submit_actual_visit(user):
    return user.is_authenticated


def _can_review_actual_visit(user):
    return user.is_authenticated and user.has_perm('crm.can_review_kam_actual_visit')


def _parse_int(value, default, *, min_value=None, max_value=None):
    try:
        parsed_value = int(value)
    except (TypeError, ValueError):
        return default

    if min_value is not None and parsed_value < min_value:
        return default
    if max_value is not None and parsed_value > max_value:
        return default
    return parsed_value


def _get_selected_period(request):
    today = timezone.localdate()
    return (
        _parse_int(request.GET.get('year'), today.year, min_value=2000, max_value=2100),
        _parse_int(request.GET.get('month'), today.month, min_value=1, max_value=12),
    )


def _get_review_target_user(request):
    if not _can_review_actual_visit(request.user):
        return None

    kam_user_id = (request.GET.get('kam_user') or '').strip()
    if not kam_user_id:
        return None

    try:
        return get_user_model().objects.get(pk=int(kam_user_id), is_active=True)
    except (get_user_model().DoesNotExist, TypeError, ValueError):
        return None


def _get_user_display_name(user):
    if not user:
        return '-'
    return user.get_full_name() or user.get_username()


def _get_actual_visit_plan_statuses():
    return [KAMVisitPlan.PLAN_APPROVED]


def _ensure_actual_visit_for_plan(plan):
    if not plan or plan.deleted or plan.plan_status not in _get_actual_visit_plan_statuses():
        return None

    actual_visit = KAMActualVisit.objects.filter(plan=plan, deleted=False).first()
    if actual_visit:
        return actual_visit

    actual_visit = KAMActualVisit(plan=plan, actual_status=KAMActualVisit.ACTUAL_DRAFT)
    actual_visit.save(user=plan.cby)
    return actual_visit


def _sync_missing_actual_visits(user):
    eligible_plans = KAMVisitPlan.objects.filter(
        deleted=False,
        plan_status__in=_get_actual_visit_plan_statuses(),
    ).exclude(
        actual_visits__deleted=False
    ).select_related('cby').distinct()

    if not _can_review_actual_visit(user):
        eligible_plans = eligible_plans.filter(cby=user)

    for plan in eligible_plans:
        _ensure_actual_visit_for_plan(plan)


class This:
    namespace = 'crm'
    model = KAMActualVisit
    list_model = KAMVisitPlanItem
    model_lower = 'kamactualvisit'
    form_template = 'crm/kam_actual_visit/form.html'
    url_edit = f'{namespace}:{model_lower}-edit'
    url_list = f'{namespace}:{model_lower}-list'
    columns = [
        {'index': 1, 'name': 'dinkes', 'label': 'Dinkes', 'field': 'assignment__customer__name', 'type': 'text', 'placeholder': 'Dinkes', 'searchable': True, 'lookup': 'icontains'},
        {'index': 2, 'name': 'department', 'label': 'Department', 'field': 'assignment__department__name', 'type': 'text', 'placeholder': 'Department', 'searchable': True, 'lookup': 'icontains'},
        {'index': 3, 'name': 'kpdm_contact', 'label': 'KPDM Contact', 'field': 'assignment__contact__person__name', 'type': 'text', 'placeholder': 'KPDM Contact', 'searchable': True, 'lookup': 'icontains'},
        {'index': 4, 'name': 'week', 'label': 'Week', 'field': 'week', 'type': 'text', 'placeholder': 'Week', 'searchable': True, 'lookup': 'icontains'},
        {'index': 5, 'name': 'visit_status', 'label': 'Status Visit', 'field': 'visit_type_label', 'type': 'dropdown', 'searchable': True, 'lookup': 'iexact', 'options': [
            {'value': '', 'label': 'All'},
            {'value': 'Planned', 'label': 'Planned'},
            {'value': 'Unplanned', 'label': 'Unplanned'},
        ]},
        {'index': 6, 'name': 'actual_status', 'label': 'Realisasi Status', 'field': 'actual_status_label', 'type': 'dropdown', 'searchable': True, 'lookup': 'iexact', 'options': [
            {'value': '', 'label': 'All'},
            {'value': 'Draft', 'label': 'Draft'},
            {'value': 'Submitted', 'label': 'Submitted'},
        ]},
    ]


class List(ModelMetadataMixin, GenericListView):
    template_name = 'crm/kam_actual_visit/list.html'
    namespace = This.namespace
    model = This.list_model
    columns = This.columns


    def get_context_data(self, **kwargs):
        _sync_missing_actual_visits(self.request.user)
        context = super().get_context_data(**kwargs)
        year, month = _get_selected_period(self.request)
        selected_kam = _get_review_target_user(self.request)
        context['columns'] = self.columns
        context['page_title'] = 'KAM Actual Visit'
        context['card_title'] = 'KAM Actual Visit List'
        context['add_url'] = None
        context['custom_js'] = 'custom/js/kam-actual-visit_list.js'
        context['table_id'] = 'kamactualvisit_table'
        context['tbody_id'] = 'kamactualvisit_tbody'
        context['is_reviewer'] = _can_review_actual_visit(self.request.user)
        context['can_submit'] = _can_submit_actual_visit(self.request.user) and not context['is_reviewer']
        context['current_year'] = year
        context['current_month'] = month
        context['selected_kam'] = selected_kam
        context['selected_kam_display'] = _get_user_display_name(selected_kam)
        context['review_summary_url'] = reverse(f'{This.namespace}:{This.model_lower}-review-summary')
        if selected_kam:
            context['page_title'] = f'Review Actual Visit: {context["selected_kam_display"]}'
            context['card_title'] = f'Actual Visit Items - {context["selected_kam_display"]}'
        return context


class Ajax(AjaxDatatable):
    model = This.list_model
    columns = This.columns
    default_order_column = 4
    default_order_dir = 'asc'
    select = ['plan', 'plan__cby', 'assignment__customer', 'assignment__department', 'assignment__program', 'assignment__contact__person']
    prefetch = ['actual_items__overridden_assignment__customer', 'actual_items__overridden_assignment__department', 'actual_items__overridden_assignment__program', 'actual_items__overridden_assignment__contact__person']
    annotate = {
        'actual_id': Subquery(
            KAMActualVisit.objects.filter(
                plan=OuterRef('plan_id'),
                deleted=False,
            ).values('pk')[:1],
            output_field=IntegerField(),
        ),
        'actual_status_value': Subquery(
            KAMActualVisitItem.objects.filter(
                actual_visit__plan=OuterRef('plan_id'),
                actual_visit__deleted=False,
                plan_item=OuterRef('pk'),
            ).values('item_status')[:1],
            output_field=IntegerField(),
        ),
        'reviewed_at': Subquery(
            KAMActualVisit.objects.filter(
                plan=OuterRef('plan_id'),
                deleted=False,
            ).values('reviewed_at')[:1],
            output_field=DateTimeField(),
        ),
        'visit_type_label': Case(
            When(visit_type=KAMVisitPlanItem.VISIT_TYPE_PLANNED, then=Value('Planned')),
            When(visit_type=KAMVisitPlanItem.VISIT_TYPE_UNPLANNED, then=Value('Unplanned')),
            default=Value(''),
            output_field=CharField(),
        ),
        'actual_status_label': Case(
            When(actual_status_value=KAMActualVisitItem.ITEM_SUBMITTED, then=Value('Submitted')),
            When(actual_status_value=KAMActualVisitItem.ITEM_DRAFT, then=Value('Draft')),
            default=Value(''),
            output_field=CharField(),
        ),
    }

    def dispatch(self, request, *args, **kwargs):
        self.columns = List.columns
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        _sync_missing_actual_visits(self.request.user)
        qs = self.model.objects.all()
        if self.select:
            qs = qs.select_related(*self.select)
        if self.prefetch:
            qs = qs.prefetch_related(*self.prefetch)
        if self.annotate:
            qs = qs.annotate(**self.annotate)

        qs = qs.filter(plan__plan_status__in=_get_actual_visit_plan_statuses(), plan__deleted=False)
        selected_kam = _get_review_target_user(self.request)
        if selected_kam is not None:
            qs = qs.filter(plan__cby=selected_kam)
        elif not _can_review_actual_visit(self.request.user):
            qs = qs.filter(plan__cby=self.request.user)
        year_filter, month_filter = _get_selected_period(self.request)
        qs = qs.filter(plan__year=year_filter, plan__month=month_filter)
        return qs

    def get_search_filter(self, search_value):
        return super().get_search_filter(search_value)

    def get_order_field(self, request):
        col_index = request.GET.get('order[0][column]', self.default_order_column)
        order_dir = request.GET.get('order[0][dir]', 'asc')
        columns = self.columns or This.columns
        try:
            field = columns[int(col_index)]['field']
        except (TypeError, ValueError, IndexError):
            field = columns[self.default_order_column]['field']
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
        row['year'] = str(obj.plan.year) if obj.plan_id else ''
        row['month'] = str(obj.plan.month) if obj.plan_id else ''
        row['week'] = str(obj.week)
        row['dinkes'] = str(getattr(getattr(obj.assignment, 'customer', None), 'name', '') or '-') if obj.assignment_id else '-'
        row['department'] = str(getattr(getattr(obj.assignment, 'department', None), 'name', '') or '-') if obj.assignment_id else '-'
        row['program'] = str(getattr(getattr(obj.assignment, 'program', None), 'name', '') or '-') if obj.assignment_id else '-'
        row['kpdm_contact'] = str(getattr(getattr(getattr(obj.assignment, 'contact', None), 'person', None), 'name', '') or '-') if obj.assignment_id else '-'
        row['actual_id'] = str(obj.actual_id) if getattr(obj, 'actual_id', None) is not None else ''
        row['actual_status'] = str(getattr(obj, 'actual_status_label', '') or '')
        row['name'] = f"{obj.plan.code if obj.plan_id else '-'} | Week {obj.week} | {obj.assignment}"
        row['plan_item_id'] = str(obj.id)
        return row


@login_required
def review_summary(request):
    if not _can_review_actual_visit(request.user):
        raise PermissionDenied

    _sync_missing_actual_visits(request.user)
    year, month = _get_selected_period(request)
    actual_visits = (
        KAMActualVisit.objects
        .filter(
            deleted=False,
            plan__deleted=False,
            plan__plan_status__in=_get_actual_visit_plan_statuses(),
            year=year,
            month=month,
        )
        .select_related('plan__cby', 'submitted_by', 'reviewed_by')
        .annotate(
            plan_item_count=Count('plan__items', distinct=True),
            actual_item_count=Count('items', distinct=True),
        )
        .order_by('plan__cby__first_name', 'plan__cby__last_name', 'plan__cby__username')
    )

    context = {
        'page_title': 'Review Actual Visit',
        'card_title': 'Review Actual Visit by KAM',
        'current_year': year,
        'current_month': month,
        'actual_visits': actual_visits,
    }
    return render(request, 'crm/kam_actual_visit/review_summary.html', context)


@login_required
def review_detail(request, pk):
    if not _can_review_actual_visit(request.user):
        raise PermissionDenied

    actual = get_object_or_404(
        KAMActualVisit.objects.select_related(
            'plan__cby',
            'submitted_by',
            'reviewed_by',
        ),
        pk=pk,
        deleted=False,
        plan__deleted=False,
        plan__plan_status__in=_get_actual_visit_plan_statuses(),
    )
    year = _parse_int(request.GET.get('year'), actual.year, min_value=2000, max_value=2100)
    month = _parse_int(request.GET.get('month'), actual.month, min_value=1, max_value=12)
    item_queryset = actual.items.select_related(
        'plan_item__assignment__customer',
        'plan_item__assignment__department',
        'plan_item__assignment__program',
        'plan_item__assignment__contact__person',
        'progress',
        'reviewed_by',
        'tender',
    ).prefetch_related(
        'tender__kompetitor',
    )
    total_item_count = item_queryset.count()
    submitted_item_count = item_queryset.filter(item_status=KAMActualVisitItem.ITEM_SUBMITTED).count()
    reviewed_item_count = item_queryset.filter(reviewed_at__isnull=False).count()
    target_count = actual.plan.item_count if actual.plan else 0

    context = {
        'page_title': f'Actual Visit Detail: {_get_user_display_name(actual.plan.cby)}',
        'card_title': f'Actual Visit Item Detail - {_get_user_display_name(actual.plan.cby)}',
        'actual': actual,
        'actual_items': item_queryset,
        'submitted_item_count': submitted_item_count,
        'reviewed_item_count': reviewed_item_count,
        'total_item_count': total_item_count,
        'target_count': target_count,
        'kpdm_competitor_options': KPDMCompetitor.objects.filter(deleted=False, status=1).order_by('market_product__name', 'market_product__market_company__name', 'name'),
        'current_year': year,
        'current_month': month,
        'back_url': f'{reverse(f"{This.namespace}:{This.model_lower}-review-summary")}?{urlencode({"year": year, "month": month})}',
    }
    return render(request, 'crm/kam_actual_visit/review_detail.html', context)


def _get_active_item_forms(formset):
    return [form for form in formset.forms if form.cleaned_data and not form.cleaned_data.get('DELETE')]


def _save_active_item_forms(formset, *, actual, user):
    for form in _get_active_item_forms(formset):
        item = form.save(commit=False)
        if not getattr(item, 'pk', None) and not form.has_changed():
            continue

        item.actual_visit = actual
        item.save(user=user)
        form.save_m2m()


def _mark_selected_item_submitted(actual, selected_plan_item, user):
    if not selected_plan_item:
        return None

    item = actual.items.filter(plan_item_id=selected_plan_item.pk).first()
    if not item:
        return None

    item.item_status = KAMActualVisitItem.ITEM_SUBMITTED
    item.submitted_by = user
    item.submitted_at = timezone.now()
    item.save(update_fields=['item_status', 'submitted_by', 'submitted_at'])
    return item


def _get_deleted_item_instances(formset):
    deleted_items = []
    for form in formset.forms:
        if not getattr(form, 'cleaned_data', None):
            continue
        if not form.cleaned_data.get('DELETE'):
            continue

        item = form.instance
        if getattr(item, 'pk', None):
            deleted_items.append(item)

    return deleted_items


def _get_actual_action(request):
    return 'submit' if request.POST.get('action') == 'submit' else 'save'


def _get_selected_plan(request, actual=None):
    if request.method == 'POST':
        plan_id = request.POST.get('plan')
    else:
        plan_id = request.GET.get('plan')

    if actual and actual.plan_id:
        return actual.plan

    if not plan_id:
        selected_plan_item = _get_selected_plan_item(request, actual=actual)
        return selected_plan_item.plan if selected_plan_item else None

    try:
        return KAMVisitPlan.objects.get(pk=int(plan_id), deleted=False)
    except (KAMVisitPlan.DoesNotExist, TypeError, ValueError):
        return None


def _get_selected_plan_item(request, actual=None):
    plan_item_id = request.POST.get('selected_plan_item') if request.method == 'POST' else request.GET.get('plan_item')

    if not plan_item_id:
        return None

    queryset = KAMVisitPlanItem.objects.select_related('plan').filter(
        plan__deleted=False,
        plan__plan_status__in=_get_actual_visit_plan_statuses(),
    )
    if not _can_review_actual_visit(request.user):
        queryset = queryset.filter(plan__cby=request.user)

    try:
        plan_item = queryset.get(pk=int(plan_item_id))
    except (KAMVisitPlanItem.DoesNotExist, TypeError, ValueError):
        return None

    if actual and actual.plan_id and plan_item.plan_id != actual.plan_id:
        return None

    return plan_item


def _build_item_formset(*, plan, instance=None, data=None, selected_plan_item=None):
    formset_kwargs = {
        'plan': plan,
    }
    if instance is not None:
        formset_kwargs['instance'] = instance
    if data is not None:
        formset_kwargs['data'] = data
    elif selected_plan_item is not None:
        has_existing_item = bool(
            instance
            and instance.pk
            and instance.items.filter(plan_item_id=selected_plan_item.pk).exists()
        )
        if not has_existing_item:
            initial_data = {'plan_item': selected_plan_item.pk}
            if selected_plan_item.assignment_id:
                latest_override = (
                    KAMActualVisitItem.objects.filter(
                        plan_item__assignment_id=selected_plan_item.assignment_id,
                        actual_visit__deleted=False,
                    )
                    .exclude(overridden_contact_name='')
                    .order_by('-pk')
                    .values_list('overridden_contact_name', flat=True)
                    .first()
                )
                if latest_override:
                    initial_data['overridden_contact_name'] = latest_override

            formset_kwargs['initial'] = [initial_data]

    return KAMActualVisitItemFormSet(**formset_kwargs)


def _validate_submission(formset):
    if not _get_active_item_forms(formset):
        return 'Minimal satu actual visit item harus diisi sebelum submit.'
    return None


def _get_selected_item_form(formset, *, selected_plan_item=None, selected_actual_item=None):
    if not formset:
        return None

    selected_plan_item_id = getattr(selected_plan_item, 'pk', None)
    selected_actual_item_id = getattr(selected_actual_item, 'pk', None)

    for form in formset.forms:
        if selected_actual_item_id and getattr(form.instance, 'pk', None) == selected_actual_item_id:
            return form

    if selected_plan_item_id:
        for form in formset.forms:
            if getattr(form.instance, 'plan_item_id', None) == selected_plan_item_id:
                return form

        for form in formset.forms:
            if str(form.initial.get('plan_item') or '') == str(selected_plan_item_id):
                return form

            if form.is_bound and str(form.data.get(form.add_prefix('plan_item')) or '') == str(selected_plan_item_id):
                return form

    return formset.forms[0] if formset.forms else None


def _form_context(mode, form, formset, actual=None, request=None):
    current_actual = actual or getattr(form, 'instance', None)
    is_reviewer = _can_review_actual_visit(request.user) if request else False
    can_submit = _can_submit_actual_visit(request.user) if request else False
    selected_plan = current_actual.plan if current_actual and current_actual.plan_id else _get_selected_plan(request)
    selected_plan_item = _get_selected_plan_item(request, actual=current_actual) if request else None
    selected_actual_item = None
    items_queryset = []
    if current_actual and current_actual.pk:
        items_queryset = current_actual.items.select_related(
            'plan_item__assignment__customer',
            'plan_item__assignment__department',
            'plan_item__assignment__program',
            'plan_item__assignment__contact__person',
            'progress',
            'tender',
        ).prefetch_related(
            'tender__kompetitor',
        )
        if not selected_plan_item:
            selected_actual_item = items_queryset.order_by('visit_date', 'pk').first()
            if selected_actual_item:
                selected_plan_item = selected_actual_item.plan_item
        if selected_plan_item:
            selected_actual_item = selected_actual_item or items_queryset.filter(plan_item_id=selected_plan_item.pk).first()

    selected_item_form = _get_selected_item_form(
        formset,
        selected_plan_item=selected_plan_item,
        selected_actual_item=selected_actual_item,
    )

    selected_kompetitor_ids = []
    selected_kompetitor_values = {}
    if selected_item_form:
        raw_kompetitor_values = selected_item_form['kompetitor'].value() or []
        if hasattr(raw_kompetitor_values, 'values_list'):
            selected_kompetitor_ids = [str(pk) for pk in raw_kompetitor_values.values_list('pk', flat=True)]
        else:
            selected_kompetitor_ids = [
                str(getattr(value, 'pk', value))
                for value in raw_kompetitor_values
            ]

        raw_comp_vals = selected_item_form['kompetitor_values'].value()
        if raw_comp_vals:
            if isinstance(raw_comp_vals, str):
                try:
                    import json
                    selected_kompetitor_values = json.loads(raw_comp_vals)
                except Exception:
                    selected_kompetitor_values = {}
            elif isinstance(raw_comp_vals, dict):
                selected_kompetitor_values = raw_comp_vals

        if not selected_kompetitor_values and selected_actual_item and selected_actual_item.tender:
            selected_kompetitor_values = {
                str(tc.competitor_id): str(int(tc.value)) if tc.value is not None else ''
                for tc in selected_actual_item.tender.tender_competitors.all()
            }
        if not selected_kompetitor_ids and selected_actual_item and selected_actual_item.tender:
            selected_kompetitor_ids = [
                str(cid) for cid in selected_actual_item.tender.kompetitor.values_list('pk', flat=True)
            ]

    import json
    selected_kompetitor_values_json = json.dumps(selected_kompetitor_values)

    department_products = []
    target_assignment = (
        getattr(selected_actual_item, 'overridden_assignment', None)
        or (selected_plan_item.assignment if selected_plan_item else None)
    )
    if target_assignment:
        from apps.sales.models.product_models import Product
        if target_assignment.department:
            department_products = Product.objects.filter(
                kpdm_programs__department=target_assignment.department,
                kpdm_programs__deleted=False,
                kpdm_programs__status=1,
                deleted=False,
                status=1
            ).distinct().order_by('name')
        if not department_products and target_assignment.program:
            department_products = target_assignment.program.products.filter(
                deleted=False,
                status=1
            ).distinct().order_by('name')

    return {
        'department_products': department_products,
        'department_subgroups': department_products,
        'mode': mode,
        'form': form,
        'item_formset': formset,
        'selected_item_form': selected_item_form,
        'kamactualvisit': current_actual,
        'selected_plan': selected_plan,
        'selected_plan_item': selected_plan_item,
        'selected_actual_item': selected_actual_item,
        'items_queryset': items_queryset,
        'kpdm_progress_options': KPDMProgress.objects.filter(deleted=False, status=1).order_by('name'),
        'kpdm_competitor_options': KPDMCompetitor.objects.filter(deleted=False, status=1).order_by('market_product__name', 'market_product__market_company__name', 'name'),
        'selected_kompetitor_ids': selected_kompetitor_ids,
        'selected_kompetitor_values_json': selected_kompetitor_values_json,
        'page_title': 'Edit KAM Actual Visit' if mode == 'edit' else 'Create KAM Actual Visit',
        'card_title': 'Edit KAM Actual Visit' if mode == 'edit' else 'Create KAM Actual Visit',
        'list_url': reverse_lazy(This.url_list),
        'is_reviewer': is_reviewer,
        'can_submit': can_submit and not is_reviewer,
        'is_submitted': bool(current_actual and current_actual.is_submitted),
        'actual_status_label': current_actual.get_actual_status_display() if current_actual and current_actual.pk else 'Draft',
        'selected_item_is_submitted': bool(selected_actual_item and selected_actual_item.is_submitted),
        'selected_item_status_label': selected_actual_item.get_item_status_display() if selected_actual_item and selected_actual_item.pk else 'Draft',
        'review_url': reverse_lazy(f'{This.namespace}:{This.model_lower}-review', args=[current_actual.pk]) if current_actual and current_actual.pk else None,
        'plan_items_url': reverse_lazy(f'{This.namespace}:{This.model_lower}-plan-items'),
    }


@login_required
def actual_add(request):
    if not _can_submit_actual_visit(request.user) or _can_review_actual_visit(request.user):
        raise PermissionDenied

    selected_plan = _get_selected_plan(request)
    selected_plan_item = _get_selected_plan_item(request)
    if request.method == 'POST':
        post_data = request.POST.copy()
        for key in list(post_data.keys()):
            if key.startswith('items-') and key.endswith('-tender_value'):
                val = post_data[key]
                if val:
                    post_data[key] = ''.join(c for c in val if c.isdigit())

        form = KAMActualVisitForm(post_data, user=request.user, is_reviewer=False)
        formset = _build_item_formset(data=post_data, plan=selected_plan, selected_plan_item=selected_plan_item)
        if form.is_valid() and formset.is_valid():
            actual = form.save(commit=False)
            action = _get_actual_action(request)
            submit_error = _validate_submission(formset) if action == 'submit' else None
            if submit_error:
                messages.error(request, submit_error)
                return render(request, This.form_template, _form_context('add', form, formset, actual=actual, request=request))

            actual.actual_status = KAMActualVisit.ACTUAL_DRAFT
            actual.submitted_by = None
            actual.submitted_at = None

            try:
                actual.save(user=request.user)
            except IntegrityError:
                form.add_error('plan', 'Actual visit untuk plan ini sudah ada.')
                return render(request, This.form_template, _form_context('add', form, formset, actual=actual, request=request))

            formset.instance = actual
            _save_active_item_forms(formset, actual=actual, user=request.user)
            if action == 'submit':
                selected_item = _mark_selected_item_submitted(actual, selected_plan_item, request.user)
                if not selected_item:
                    messages.error(request, 'Pilih item yang ingin disubmit terlebih dahulu.')
                    return render(request, This.form_template, _form_context('add', form, formset, actual=actual, request=request))
            actual.sync_submission_state()

            messages.success(request, 'KAM Actual Visit berhasil disubmit.' if action == 'submit' else 'KAM Actual Visit berhasil disimpan sebagai draft.')
            return redirect(reverse(This.url_list))
        return render(request, This.form_template, _form_context('add', form, formset, actual=form.instance, request=request))

    form = KAMActualVisitForm(user=request.user, is_reviewer=False, initial={'plan': selected_plan.pk} if selected_plan else None)
    formset = _build_item_formset(plan=selected_plan, selected_plan_item=selected_plan_item)
    return render(request, This.form_template, _form_context('add', form, formset, request=request))


@login_required
def actual_edit(request, pk):
    if not _can_submit_actual_visit(request.user) or _can_review_actual_visit(request.user):
        raise PermissionDenied

    actual = get_object_or_404(This.model, pk=pk, deleted=False)
    if actual.cby_id != request.user.id:
        raise PermissionDenied

    if actual.actual_status == KAMActualVisit.ACTUAL_DONE:
        messages.error(request, 'Actual Visit ini sudah selesai direview oleh NKAM dan tidak dapat diubah lagi.')
        return redirect(reverse(This.url_list))

    selected_plan_item = _get_selected_plan_item(request, actual=actual)
    if request.method == 'POST':
        post_data = request.POST.copy()
        for key in list(post_data.keys()):
            if key.startswith('items-') and key.endswith('-tender_value'):
                val = post_data[key]
                if val:
                    post_data[key] = ''.join(c for c in val if c.isdigit())

        form = KAMActualVisitForm(post_data, instance=actual, user=request.user, is_reviewer=False)
        formset = _build_item_formset(
            data=post_data,
            instance=actual,
            plan=actual.plan,
            selected_plan_item=selected_plan_item,
        )
        if form.is_valid() and formset.is_valid():
            actual = form.save(commit=False)
            action = _get_actual_action(request)
            submit_error = _validate_submission(formset) if action == 'submit' else None
            if submit_error:
                messages.error(request, submit_error)
                return render(request, This.form_template, _form_context('edit', form, formset, actual=actual, request=request))

            actual.actual_status = KAMActualVisit.ACTUAL_DRAFT
            actual.submitted_by = None
            actual.submitted_at = None

            try:
                actual.save(user=request.user)
            except IntegrityError:
                form.add_error('plan', 'Actual visit untuk plan ini sudah ada.')
                return render(request, This.form_template, _form_context('edit', form, formset, actual=actual, request=request))

            _save_active_item_forms(formset, actual=actual, user=request.user)
            for item in _get_deleted_item_instances(formset):
                item.delete()
            if action == 'submit':
                selected_item = _mark_selected_item_submitted(actual, selected_plan_item, request.user)
                if not selected_item:
                    messages.error(request, 'Pilih item yang ingin disubmit terlebih dahulu.')
                    return render(request, This.form_template, _form_context('edit', form, formset, actual=actual, request=request))
            actual.sync_submission_state()

            messages.success(request, 'KAM Actual Visit berhasil disubmit.' if action == 'submit' else 'Perubahan actual visit berhasil disimpan.')
            return redirect(reverse(This.url_list))
        return render(request, This.form_template, _form_context('edit', form, formset, actual=actual, request=request))

    form = KAMActualVisitForm(instance=actual, user=request.user, is_reviewer=False)
    formset = _build_item_formset(instance=actual, plan=actual.plan, selected_plan_item=selected_plan_item)
    return render(request, This.form_template, _form_context('edit', form, formset, actual=actual, request=request))


class Detail(DetailView):
    model = This.model
    template_name = This.form_template

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        actual = self.object
        is_reviewer = _can_review_actual_visit(self.request.user)
        if not is_reviewer and actual.cby_id != self.request.user.id:
            raise PermissionDenied

        form = KAMActualVisitForm(instance=actual, user=self.request.user, is_reviewer=is_reviewer)
        for field in form.fields.values():
            field.disabled = True

        formset = _build_item_formset(instance=actual, plan=actual.plan)
        context.update(_form_context('view', form, formset, actual=actual, request=self.request))
        context['page_title'] = f'View KAM Actual Visit: {actual.name}'
        context['card_title'] = 'View KAM Actual Visit'
        return context


@login_required
@require_POST
def review(request, pk):
    if not _can_review_actual_visit(request.user):
        raise PermissionDenied

    actual = get_object_or_404(This.model, pk=pk, deleted=False)
    actual.review_note = request.POST.get('review_note', '').strip()
    actual.reviewed_by = request.user
    actual.reviewed_at = timezone.now()
    actual.save(update_fields=['review_note', 'reviewed_by', 'reviewed_at'])
    messages.success(request, 'Review actual visit berhasil disimpan.')
    year = actual.year
    month = actual.month
    return redirect(
        f'{reverse(f"{This.namespace}:{This.model_lower}-review-detail", args=[actual.pk])}?{urlencode({"year": year, "month": month})}'
    )


@login_required
@require_POST
def review_finalize_nkam(request, pk):
    if not _can_review_actual_visit(request.user):
        raise PermissionDenied

    actual = get_object_or_404(This.model, pk=pk, deleted=False)

    items = actual.items.all()
    if not items.exists():
        return JsonResponse({'ok': False, 'error': 'Tidak ada item visit.'}, status=400)

    unreviewed = items.filter(item_status=KAMActualVisitItem.ITEM_SUBMITTED, reviewed_at__isnull=True)
    if unreviewed.exists():
        count = unreviewed.count()
        return JsonResponse(
            {'ok': False, 'error': f'Masih ada {count} item yang belum direview NKAM.'},
            status=400,
        )

    actual.actual_status = KAMActualVisit.ACTUAL_DONE
    actual.reviewed_by = request.user
    actual.reviewed_at = timezone.now()
    actual.save(update_fields=['actual_status', 'reviewed_by', 'reviewed_at'])

    return JsonResponse({'ok': True, 'message': 'Semua item telah direview. Finalisasi review NKAM berhasil dan status diubah menjadi Review NKAM Selesai.'})


@login_required
@require_POST
def review_item_edit(request, pk):
    if not _can_review_actual_visit(request.user):
        raise PermissionDenied

    item = get_object_or_404(
        KAMActualVisitItem.objects.select_related('actual_visit'),
        pk=pk,
        actual_visit__deleted=False,
    )
    actual = item.actual_visit

    if item.item_status != KAMActualVisitItem.ITEM_SUBMITTED:
        messages.error(request, 'Item belum disubmit oleh KAM dan belum bisa direview oleh NKAM.')
        year = actual.year
        month = actual.month
        return redirect(
            f'{reverse(f"{This.namespace}:{This.model_lower}-review-detail", args=[actual.pk])}?{urlencode({"year": year, "month": month})}'
        )

    item.activity = request.POST.get('activity', '').strip()
    item.feedback = request.POST.get('feedback', '').strip()
    item.follow_up = request.POST.get('follow_up', '').strip()
    item.reviewed_by = request.user
    item.reviewed_at = timezone.now()
    item.save(update_fields=['activity', 'feedback', 'follow_up', 'reviewed_by', 'reviewed_at'])

    messages.success(request, f'Item #{pk} berhasil diperbarui.')
    year = actual.year
    month = actual.month
    return redirect(
        f'{reverse(f"{This.namespace}:{This.model_lower}-review-detail", args=[actual.pk])}?{urlencode({"year": year, "month": month})}'
    )


@login_required
def get_plan_items(request):
    plan_id = request.GET.get('plan_id')
    if not plan_id:
        return JsonResponse({'items': []})

    plan = get_object_or_404(KAMVisitPlan, pk=plan_id, deleted=False, plan_status__in=_get_actual_visit_plan_statuses())
    if not _can_review_actual_visit(request.user) and plan.cby_id != request.user.id:
        raise PermissionDenied

    current_actual_id = request.GET.get('actual_id')
    current_actual_item_ids = []
    if current_actual_id:
        current_actual_item_ids = list(
            KAMActualVisitItem.objects.filter(actual_visit_id=current_actual_id).values_list('plan_item_id', flat=True)
        )

    realized_planned_item_ids = list(
        KAMActualVisitItem.objects
        .filter(
            plan_item__plan=plan,
            plan_item__visit_type=KAMVisitPlanItem.VISIT_TYPE_PLANNED,
            actual_visit__deleted=False,
        )
        .exclude(actual_visit_id=current_actual_id)
        .values_list('plan_item_id', flat=True)
    )

    queryset = (
        KAMVisitPlanItem.objects
        .filter(plan=plan)
        .exclude(pk__in=realized_planned_item_ids)
        .select_related('assignment__customer')
        .order_by('week', 'assignment__customer__name')
    )
    data = [
        {
            'id': item.id,
            'label': f'Week {item.week} | {item.get_visit_type_display()} | {item.assignment}',
            'selected': item.id in current_actual_item_ids,
        }
        for item in queryset
    ]
    return JsonResponse({'items': data})


@login_required
def get_location_detail(request):
    lat = request.GET.get('lat')
    lon = request.GET.get('lon')

    if not lat or not lon:
        return JsonResponse({'error': 'lat dan lon wajib diisi.'}, status=400)

    params = urlencode({
        'lat': lat,
        'lon': lon,
        'format': 'jsonv2',
        'addressdetails': 1,
        'zoom': 18,
    })
    url = f'https://nominatim.openstreetmap.org/reverse?{params}'
    request_headers = Request(
        url,
        headers={
            'User-Agent': 'Hiveforest/1.0',
        },
    )

    try:
        with urlopen(request_headers, timeout=8) as response:
            payload = json.loads(response.read().decode('utf-8'))
    except Exception as exc:
        return JsonResponse(
            {
                'error': 'Gagal mengambil detail lokasi.',
                'detail': str(exc),
            },
            status=502,
        )

    address = payload.get('address', {})
    return JsonResponse({
        'display_name': payload.get('display_name') or '-',
        'road': address.get('road') or address.get('pedestrian') or '-',
        'neighbourhood': (
            address.get('neighbourhood')
            or address.get('suburb')
            or address.get('quarter')
            or address.get('village')
            or '-'
        ),
        'city': (
            address.get('city')
            or address.get('town')
            or address.get('county')
            or address.get('municipality')
            or '-'
        ),
        'state': address.get('state') or '-',
        'postcode': address.get('postcode') or '-',
        'country': address.get('country') or '-',
    })


@login_required
@require_POST
def change_status(request, pk):
    obj = get_object_or_404(This.model, pk=pk, deleted=False)
    if _can_review_actual_visit(request.user) or obj.cby_id != request.user.id:
        raise PermissionDenied

    _, label = toggle_status(obj, request.user)
    messages.success(request, f"{This.model.__name__} '{obj.name}' has been {label}.")
    return redirect(
        request.GET.get('next')
        or request.POST.get('next')
        or reverse(This.url_edit, args=[obj.pk])
    )


class SoftDel(SoftDelete):
    model = This.model
    namespace = This.namespace
    url_list = This.url_list
    cascade = ['items']

    def dispatch(self, request, *args, **kwargs):
        obj = get_object_or_404(This.model, pk=kwargs['pk'], deleted=False)
        if _can_review_actual_visit(request.user) or obj.cby_id != request.user.id or obj.is_submitted:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)