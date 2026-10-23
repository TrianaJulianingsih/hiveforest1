import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Case, CharField, Q, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.dateformat import format as date_format
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, UpdateView

from apps.base.datatable.views_datatable import AjaxDatatable
from apps.base.mixins import ModelMetadataMixin
from apps.base.models.utils_models import get_nested_attr, toggle_status
from apps.base.views.generic_views import GenericListView, SoftDelete
from apps.crm.forms.kpdm_assignment_form import KPDMAssignmentForm
from apps.crm.forms.kpdm_contact_form import KPDMContactForm
from apps.crm.models.kpdm_models import KPDMAssignment, KPDMContact


class This:
    namespace = 'crm'
    module = 'kpdm_assignment'
    model = KPDMAssignment
    model_lower = 'kpdmassignment'
    form_template = 'crm/kpdm_assignment/form.html'
    form_class = KPDMAssignmentForm
    url_edit = f'{namespace}:{model_lower}-edit'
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
        {'index': 8, 'name': 'product_name', 'label': 'Product', 'field': 'program__sub_group__name', 'type': 'text', 'placeholder': 'Product', 'searchable': True, 'lookup': 'icontains'},
        {'index': 9, 'name': 'effective_at', 'label': 'Effective', 'field': 'effective_at', 'type': 'text', 'placeholder': 'YYYY-MM-DD', 'searchable': True, 'lookup': 'icontains'},
        {'index': 10, 'name': 'terminated_at', 'label': 'Terminated', 'field': 'terminated_at', 'type': 'text', 'placeholder': 'YYYY-MM-DD', 'searchable': True, 'lookup': 'icontains'},
        {'index': 11, 'name': 'status', 'label': 'Status', 'field': 'status_label', 'type': 'dropdown', 'searchable': True, 'lookup': 'iexact', 'options': [
            {'value': '', 'label': 'All'},
            {'value': 'Active', 'label': 'Active'},
            {'value': 'Inactive', 'label': 'Inactive'},
        ]},
        {'index': 12, 'name': 'approval_status', 'label': 'Approval', 'field': 'approval_status_label', 'type': 'dropdown', 'searchable': True, 'lookup': 'iexact', 'options': [
            {'value': '', 'label': 'All'},
            {'value': 'Pending', 'label': 'Pending'},
            {'value': 'Approved', 'label': 'Approved'},
            {'value': 'Rejected', 'label': 'Rejected'},
            {'value': 'Terminated', 'label': 'Terminated'},
        ]},
    ]


class List(ModelMetadataMixin, GenericListView):
    template_name = 'crm/kpdm_assignment/list.html'
    namespace = This.namespace
    model = This.model
    columns = This.columns

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['columns'] = self.columns
        context['page_title'] = 'KPDM Assignment'
        context['card_title'] = 'KPDM Assignment List'
        context['add_url'] = reverse_lazy(f'{This.namespace}:{This.model_lower}-add')
        context['custom_js'] = 'custom/js/kpdm-assignment_list.js'
        context['table_id'] = 'kpdmassignment_table'
        context['tbody_id'] = 'kpdmassignment_tbody'
        context['can_delete_kpdm_assignment'] = self.request.user.has_perm('crm.can_approve_kpdm')
        return context


def get_program_product_display(program):
    if not program:
        return '-'

    if program.pk and program.products.exists():
        product_names = list(program.products.values_list('name', flat=True))
        if len(product_names) > 3:
            first_three = ", ".join(product_names[:3])
            remaining = len(product_names) - 3
            return f"{first_three}, +{remaining} product lainnya"
        elif product_names:
            return ", ".join(product_names)

    if program.sub_group and program.sub_group.name:
        return program.sub_group.name
    elif program.group and program.group.name:
        return program.group.name
    return '-'


class Ajax(AjaxDatatable):
    model = This.model
    default_order_column = 0
    default_order_dir = 'asc'
    select = [
        'customer',
        'contact',
        'contact__person',
        'title_structural',
        'title_functional',
        'department',
        'program',
        'program__group',
        'program__sub_group',
    ]
    annotate = {
        'status_label': Case(
            When(status=1, then=Value('Active')),
            When(status=0, then=Value('Inactive')),
            default=Value(''),
            output_field=CharField(),
        ),
        'approval_status_label': Case(
            When(approval_status=KPDMAssignment.APPROVAL_PENDING, then=Value('Pending')),
            When(approval_status=KPDMAssignment.APPROVAL_APPROVED, then=Value('Approved')),
            When(approval_status=KPDMAssignment.APPROVAL_REJECTED, then=Value('Rejected')),
            When(approval_status=KPDMAssignment.APPROVAL_TERMINATED, then=Value('Terminated')),
            default=Value(''),
            output_field=CharField(),
        ),
    }

    ORDER_COLUMN_MAP = {
        0: 'customer__name',
        1: 'contact__name',
        2: 'department__name',
        3: 'program__sub_group__name',
        4: 'effective_at',
        5: 'terminated_at',
        6: 'status',
        7: 'approval_status',
    }

    def dispatch(self, request, *args, **kwargs):
        self.columns = List.columns
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return super().get_queryset().prefetch_related('program__products')

    def get_search_filter(self, search_value):
        return (
            Q(customer__name__icontains=search_value)
            | Q(contact__name__icontains=search_value)
            | Q(contact__person__name__icontains=search_value)
            | Q(title_structural__name__icontains=search_value)
            | Q(title_structural__short_name__icontains=search_value)
            | Q(title_functional__name__icontains=search_value)
            | Q(title_functional__short_name__icontains=search_value)
            | Q(department__name__icontains=search_value)
            | Q(department__short_name__icontains=search_value)
            | Q(program__name__icontains=search_value)
            | Q(program__products__name__icontains=search_value)
            | Q(program__sub_group__name__icontains=search_value)
        )

    def get_order_field(self, request):
        col_index = request.GET.get('order[0][column]')
        order_dir = request.GET.get('order[0][dir]', 'asc')

        try:
            col_idx = int(col_index)
            field = self.ORDER_COLUMN_MAP.get(col_idx, 'customer__name')
        except (TypeError, ValueError):
            field = 'customer__name'

        return f'-{field}' if order_dir == 'desc' else field

    def apply_column_filters(self, qs, request):
        # 1. Customer
        customer_val = request.GET.get('columns[2][search][value]', '').strip()
        if customer_val:
            qs = qs.filter(customer__name__icontains=customer_val)

        # 2. Contact & Title (searches contact name, person name, structural title, or functional title)
        contact_val = request.GET.get('columns[3][search][value]', '').strip()
        if contact_val:
            qs = qs.filter(
                Q(contact__name__icontains=contact_val)
                | Q(contact__person__name__icontains=contact_val)
                | Q(title_structural__name__icontains=contact_val)
                | Q(title_structural__short_name__icontains=contact_val)
                | Q(title_functional__name__icontains=contact_val)
                | Q(title_functional__short_name__icontains=contact_val)
            )

        # 3. Department & Program
        dept_val = request.GET.get('columns[6][search][value]', '').strip()
        if dept_val:
            qs = qs.filter(
                Q(department__name__icontains=dept_val)
                | Q(department__short_name__icontains=dept_val)
                | Q(program__name__icontains=dept_val)
            )

        # 4. Product
        prod_val = request.GET.get('columns[8][search][value]', '').strip()
        if prod_val:
            qs = qs.filter(
                Q(program__products__name__icontains=prod_val)
                | Q(program__sub_group__name__icontains=prod_val)
                | Q(program__group__name__icontains=prod_val)
            ).distinct()

        # 5. Effective date
        eff_val = request.GET.get('columns[9][search][value]', '').strip()
        if eff_val:
            qs = qs.filter(effective_at__icontains=eff_val)

        # 6. Terminated date
        term_val = request.GET.get('columns[10][search][value]', '').strip()
        if term_val:
            qs = qs.filter(terminated_at__icontains=term_val)

        # 7. Status
        status_val = request.GET.get('columns[11][search][value]', '').strip()
        if status_val:
            if status_val.lower() == 'active':
                qs = qs.filter(status=1)
            elif status_val.lower() == 'inactive':
                qs = qs.filter(status=0)

        # 8. Approval status
        approval_val = request.GET.get('columns[12][search][value]', '').strip()
        if approval_val:
            map_status = {
                'pending': KPDMAssignment.APPROVAL_PENDING,
                'approved': KPDMAssignment.APPROVAL_APPROVED,
                'rejected': KPDMAssignment.APPROVAL_REJECTED,
                'terminated': KPDMAssignment.APPROVAL_TERMINATED,
            }
            if approval_val.lower() in map_status:
                qs = qs.filter(approval_status=map_status[approval_val.lower()])

        return qs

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
            elif hasattr(obj, f'get_{field}_display'):
                value = getattr(obj, f'get_{field}_display')()

            row[key] = str(value) if value is not None else ''
        row['name'] = str(obj.name) if obj.name is not None else ''
        if obj.contact:
            row['contact_name'] = obj.contact.full_name
        if obj.title_structural:
            row['title_structural_name'] = obj.title_structural.name
        if obj.title_functional:
            row['title_functional_name'] = obj.title_functional.name
        if obj.department:
            row['department_name'] = obj.department.name
        if obj.program:
            row['program_name'] = str(obj.program.name)
            row['product_name'] = get_program_product_display(obj.program)
        else:
            row['program_name'] = '-'
            row['product_name'] = '-'
        return row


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


@login_required
@require_POST
def terminate(request, pk):
    obj = get_object_or_404(This.model, pk=pk)
    term_date_str = request.POST.get('terminated_at', '').strip()
    if term_date_str:
        try:
            term_date = datetime.date.fromisoformat(term_date_str)
        except ValueError:
            term_date = timezone.localdate()
    else:
        term_date = timezone.localdate()

    obj.terminated_at = term_date
    obj.status = 0  # Inactive
    obj.approval_status = This.model.APPROVAL_TERMINATED
    obj.save(update_fields=['terminated_at', 'status', 'approval_status'])
    messages.success(request, f"KPDM Assignment '{obj.name}' has been terminated (Date: {term_date}).")
    return redirect(reverse(This.url_list))


class Create(LoginRequiredMixin, CreateView):
    model = This.model
    form_class = This.form_class
    template_name = This.form_template

    def dispatch(self, request, *args, **kwargs):
        if not (request.user.has_perm('crm.can_approve_kpdm') or request.user.has_perm('crm.can_submit_kpdm')):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        return reverse_lazy(This.url_list)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['mode'] = 'add'
        context['page_title'] = 'Create KPDM Assignment'
        context['card_title'] = 'Create KPDM Assignment'
        context['list_url'] = reverse_lazy(This.url_list)
        return context

    def form_valid(self, form):
        base_obj = form.save(commit=False)
        if self.request.user.has_perm('crm.can_approve_kpdm'):
            base_obj.approval_status = KPDMAssignment.APPROVAL_APPROVED
            base_obj.approved_by = self.request.user
            base_obj.approved_at = timezone.now()
        else:
            base_obj.approval_status = KPDMAssignment.APPROVAL_PENDING
            base_obj.submitted_by = self.request.user
        base_obj.save()

        messages.success(self.request, 'KPDM Assignment created successfully.')
        return redirect(self.get_success_url())


EDITABLE_STATUSES = [KPDMAssignment.APPROVAL_PENDING, KPDMAssignment.APPROVAL_REJECTED]


class Update(LoginRequiredMixin, UpdateView):
    model = This.model
    form_class = This.form_class
    template_name = This.form_template
    success_url = reverse_lazy(This.url_list)

    def dispatch(self, request, *args, **kwargs):
        if not (request.user.has_perm('crm.can_approve_kpdm') or request.user.has_perm('crm.can_submit_kpdm')):
            raise PermissionDenied
        obj = This.model.objects.get(pk=kwargs['pk'])
        if obj.approval_status not in EDITABLE_STATUSES:
            messages.error(request, 'Assignment yang sudah Approved tidak dapat diedit. Lakukan Terminate jika perlu membuat assignment baru.')
            return redirect(reverse_lazy(This.url_list))
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['mode'] = 'edit'
        context[This.model.__name__.lower()] = self.object
        context['selected_product_name'] = get_program_product_display(self.object.program)
        context['selected_effective_at'] = self.object.effective_at.strftime('%Y-%m-%d') if self.object.effective_at else ''
        context['selected_terminated_at'] = self.object.terminated_at.strftime('%Y-%m-%d') if self.object.terminated_at else ''
        context['page_title'] = f'Edit KPDM Assignment: {self.object.name}'
        context['card_title'] = 'Edit KPDM Assignment'
        context['list_url'] = reverse_lazy(This.url_list)
        context['approval_note'] = self.object.approval_note or ''
        context['is_rejected'] = self.object.approval_status == KPDMAssignment.APPROVAL_REJECTED
        return context

    def form_valid(self, form):
        obj = form.save(commit=False)
        if self.request.user.has_perm('crm.can_approve_kpdm'):
            obj.approval_status = KPDMAssignment.APPROVAL_APPROVED
            obj.approved_by = self.request.user
            obj.approved_at = timezone.now()
        else:
            # KAM: reset approval to pending on resubmit
            obj.approval_status = KPDMAssignment.APPROVAL_PENDING
            obj.submitted_by = self.request.user
            obj.approved_by = None
            obj.approved_at = None
            obj.approval_note = ''
        obj.save()
        messages.success(self.request, 'Changes saved. Assignment has been resubmitted for approval.')
        return redirect(self.success_url)


class Detail(DetailView):
    model = This.model
    form_class = This.form_class
    template_name = This.form_template

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['mode'] = 'view'
        context[This.model.__name__.lower()] = self.object
        context['selected_product_name'] = get_program_product_display(self.object.program)
        context['selected_effective_at'] = self.object.effective_at.strftime('%Y-%m-%d') if self.object.effective_at else ''
        context['selected_terminated_at'] = self.object.terminated_at.strftime('%Y-%m-%d') if self.object.terminated_at else ''
        context['page_title'] = f'View KPDM Assignment: {self.object.name}'
        context['card_title'] = 'View KPDM Assignment'
        context['list_url'] = reverse_lazy(This.url_list)

        form = This.form_class(instance=self.object)
        for name, field in form.fields.items():
            field.widget.attrs['readonly'] = 'readonly'
            field.widget.attrs['class'] = field.widget.attrs.get('class', '') + ' form-control-plaintext'
        form.fields['status'].disabled = True
        form.fields['customer'].disabled = True
        form.fields['contact'].disabled = True
        form.fields['title_structural'].disabled = True
        form.fields['title_functional'].disabled = True
        form.fields['department'].disabled = True
        form.fields['program'].disabled = True

        context['form'] = form
        return context


class SoftDel(SoftDelete):
    model = This.model
    namespace = This.namespace
    url_list = This.url_list


class ContactPopupCreateView(LoginRequiredMixin, CreateView):
    model = KPDMContact
    form_class = KPDMContactForm
    template_name = 'crm/kpdm_contact/contact_popup_form.html'

    def form_valid(self, form):
        contact = form.save()

        return render(
            self.request,
            'crm/kpdm_contact/contact_popup_success.html',
            {
                'contact': contact,
            }
        )

    def dispatch(self, request, *args, **kwargs):
        if not (request.user.has_perm('crm.can_approve_kpdm') or request.user.has_perm('crm.can_submit_kpdm')):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)
