import datetime

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Case, CharField, Value, When
from django.db.models.functions import Concat
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.dateformat import format as date_format
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required
from django.views.generic import DetailView

from apps.base.datatable.views_datatable import AjaxDatatable
from apps.base.mixins import ModelMetadataMixin
from apps.base.models.utils_models import get_nested_attr
from apps.base.views.generic_views import GenericListView
from apps.crm.models.kpdm_models import KPDMAssignment


class This:
    namespace = 'crm'
    module = 'kpdm_validation'
    model = KPDMAssignment
    model_lower = 'kpdmvalidation'
    detail_template = 'crm/kpdm_validation/detail.html'
    url_list = f'{namespace}:{model_lower}-list'
    ph_1 = 'Use | splitter'
    columns = [
        {'index': 1, 'name': 'id', 'label': 'ID', 'field': 'id', 'type': 'text', 'placeholder': ph_1, 'searchable': True, 'lookup': 'icontains'},
        {'index': 2, 'name': 'customer_name', 'label': 'Customer', 'field': 'customer__name', 'type': 'text', 'placeholder': 'Customer', 'searchable': True, 'lookup': 'icontains'},
        {'index': 3, 'name': 'contact_name', 'label': 'Contact', 'field': 'contact__name', 'type': 'text', 'placeholder': 'Contact', 'searchable': True, 'lookup': 'icontains'},
        {'index': 4, 'name': 'title_structural_name', 'label': 'Title Structural', 'field': 'title_structural__name', 'type': 'text', 'placeholder': 'Title Structural', 'searchable': True, 'lookup': 'icontains'},
        {'index': 5, 'name': 'title_functional_name', 'label': 'Title Functional', 'field': 'title_functional__name', 'type': 'text', 'placeholder': 'Title Functional', 'searchable': True, 'lookup': 'icontains'},
        {'index': 6, 'name': 'department_name', 'label': 'Department', 'field': 'department__name', 'type': 'text', 'placeholder': 'Department', 'searchable': True, 'lookup': 'icontains'},
        {'index': 7, 'name': 'program_name', 'label': 'Program', 'field': 'program__name', 'type': 'text', 'placeholder': 'Program', 'searchable': True, 'lookup': 'icontains'},
        {'index': 8, 'name': 'effective_at', 'label': 'Effective', 'field': 'effective_at', 'type': 'text', 'placeholder': 'YYYY-MM-DD', 'searchable': True, 'lookup': 'icontains'},
        {'index': 9, 'name': 'terminated_at', 'label': 'Terminated', 'field': 'terminated_at', 'type': 'text', 'placeholder': 'YYYY-MM-DD', 'searchable': True, 'lookup': 'icontains'},
        {'index': 10, 'name': 'submitted_by_name', 'label': 'Submitted By', 'field': 'submitted_by_name', 'type': 'text', 'placeholder': 'Submitted by', 'searchable': True, 'lookup': 'icontains'},
        {'index': 11, 'name': 'approval_status', 'label': 'Approval', 'field': 'approval_status_label', 'type': 'dropdown', 'searchable': True, 'lookup': 'iexact', 'options': [
            {'value': 'Pending', 'label': 'Pending'},
            {'value': 'Approved', 'label': 'Approved'},
            {'value': 'Rejected', 'label': 'Rejected'},
        ]},
    ]


def _require_nkam(request):
    if not request.user.is_authenticated or not request.user.has_perm('crm.can_approve_kpdm'):
        raise PermissionDenied


class List(ModelMetadataMixin, GenericListView):
    template_name = 'crm/kpdm_validation/list.html'
    namespace = This.namespace
    model = This.model
    columns = This.columns

    def dispatch(self, request, *args, **kwargs):
        _require_nkam(request)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['columns'] = self.columns
        context['page_title'] = 'KPDM Validation'
        context['card_title'] = 'KPDM Validation List'
        context['custom_js'] = 'custom/js/kpdm-validation_list.js'
        context['table_id'] = 'kpdmvalidation_table'
        context['tbody_id'] = 'kpdmvalidation_tbody'
        return context


class Ajax(AjaxDatatable):
    model = This.model
    default_order_column = 1
    default_order_dir = 'asc'
    select = ['customer', 'contact', 'title_structural', 'title_functional', 'department', 'program', 'submitted_by']
    annotate = {
        'submitted_by_name': Concat('submitted_by__first_name', Value(' '), 'submitted_by__last_name'),
        'approval_status_label': Case(
            When(approval_status=KPDMAssignment.APPROVAL_PENDING, then=Value('Pending')),
            When(approval_status=KPDMAssignment.APPROVAL_APPROVED, then=Value('Approved')),
            When(approval_status=KPDMAssignment.APPROVAL_REJECTED, then=Value('Rejected')),
            When(approval_status=KPDMAssignment.APPROVAL_TERMINATED, then=Value('Terminated')),
            default=Value(''),
            output_field=CharField(),
        ),
    }

    def dispatch(self, request, *args, **kwargs):
        _require_nkam(request)
        self.columns = List.columns
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        qs = super().get_queryset()
        # Default filter: pending only (overridden by approval_status column filter)
        approval_filter = self.request.GET.get('columns[10][search][value]', '')
        if not approval_filter:
            qs = qs.filter(approval_status=KPDMAssignment.APPROVAL_PENDING)
        return qs

    def get_order_field(self, request):
        col_index = request.GET.get('order[0][column]')
        order_dir = request.GET.get('order[0][dir]', 'asc')
        try:
            metadata_index = int(col_index) + 1
            field = self.columns[metadata_index]['field']
        except (TypeError, ValueError, IndexError):
            field = self.columns[1]['field']
        return f'-{field}' if order_dir == 'desc' else field

    def format_row(self, obj):
        row = {'id': str(obj.id)}
        for col in self.columns:
            field = col['field']
            key = col.get('name', field)
            if key == 'submitted_by_name':
                value = (obj.submitted_by.get_full_name() or obj.submitted_by.username) if obj.submitted_by else '-'
            else:
                try:
                    value = get_nested_attr(obj, field, '')
                except Exception:
                    value = ''
            if isinstance(value, (datetime.date, datetime.datetime)):
                value = date_format(value, 'Y-m-d')
            row[key] = str(value) if value is not None else ''
        row['name'] = str(obj.name) if obj.name is not None else ''
        row['approval_note'] = obj.approval_note or ''
        return row


class Detail(LoginRequiredMixin, DetailView):
    model = This.model
    template_name = This.detail_template

    def dispatch(self, request, *args, **kwargs):
        _require_nkam(request)
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        obj = self.object
        context['page_title'] = f'Validate KPDM Assignment: {obj.name}'
        context['card_title'] = 'KPDM Validation Detail'
        context['list_url'] = reverse_lazy(This.url_list)
        context['kpdmassignment'] = obj

        program_names = []
        subgroup_names = []
        product_names = []
        if obj.department:
            programs = obj.department.programs.filter(deleted=False).prefetch_related('products').select_related('sub_group', 'group')
            for prog in programs:
                program_names.append(prog.name)
                if prog.sub_group and prog.sub_group.name:
                    if prog.sub_group.name not in subgroup_names:
                        subgroup_names.append(prog.sub_group.name)
                elif prog.group and prog.group.name:
                    if prog.group.name not in subgroup_names:
                        subgroup_names.append(prog.group.name)
                
                if prog.products.exists():
                    for prod in prog.products.all():
                        if prod.name not in product_names:
                            product_names.append(prod.name)
        
        context['programs'] = program_names
        context['subgroups'] = subgroup_names
        context['products'] = product_names
        return context


@login_required
@require_POST
def approve(request, pk):
    _require_nkam(request)
    obj = get_object_or_404(KPDMAssignment, pk=pk)
    obj.approval_status = KPDMAssignment.APPROVAL_APPROVED
    obj.approved_by = request.user
    obj.approved_at = timezone.now()
    obj.rejected_by = None
    obj.rejected_at = None
    obj.approval_note = ''
    obj.save(update_fields=['approval_status', 'approved_by', 'approved_at', 'rejected_by', 'rejected_at', 'approval_note'])
    messages.success(request, f"KPDM Assignment '{obj.name}' has been approved.")
    return redirect(
        request.POST.get('next') or This.url_list
    )


@login_required
@require_POST
def reject(request, pk):
    _require_nkam(request)
    obj = get_object_or_404(KPDMAssignment, pk=pk)
    note = request.POST.get('approval_note', '').strip()
    
    if not note:
        messages.error(request, "Rejection note is required.")
        return redirect('crm:kpdmvalidation-detail', pk=pk)
        
    obj.approval_status = KPDMAssignment.APPROVAL_REJECTED
    obj.rejected_by = request.user
    obj.rejected_at = timezone.now()
    obj.approval_note = note
    obj.save(update_fields=['approval_status', 'rejected_by', 'rejected_at', 'approval_note'])
    messages.warning(request, f"KPDM Assignment '{obj.name}' has been rejected.")
    return redirect(
        request.POST.get('next') or This.url_list
    )

