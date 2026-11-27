import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Case, CharField, Value, When
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils.dateformat import format as date_format
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, UpdateView

from apps.base.datatable.views_datatable import AjaxDatatable
from apps.base.mixins import ModelMetadataMixin
from apps.base.models.utils_models import get_nested_attr, toggle_status
from apps.base.views.generic_views import GenericListView, SoftDelete
from apps.crm.forms.kpdm_program_form import KPDMProgramForm
from apps.crm.models.kpdm_models import KPDMProgram


class This:
    namespace = 'crm'
    module = 'kpdm_program'
    model = KPDMProgram
    model_lower = 'kpdmprogram'
    form_template = 'crm/kpdm_program/form.html'
    form_class = KPDMProgramForm
    url_edit = f'{namespace}:{model_lower}-edit'
    url_list = f'{namespace}:{model_lower}-list'
    ph_1 = 'Use | splitter'
    columns = [
        {'index': 1, 'name': 'id', 'label': 'ID', 'field': 'id', 'type': 'text', 'placeholder': ph_1, 'searchable': True, 'lookup': 'icontains'},
        {'index': 2, 'name': 'code', 'label': 'Code', 'field': 'code', 'type': 'text', 'placeholder': 'Code', 'searchable': True, 'lookup': 'icontains'},
        {'index': 3, 'name': 'short_name', 'label': 'Short Name', 'field': 'short_name', 'type': 'text', 'placeholder': 'Short Name', 'searchable': True, 'lookup': 'icontains'},
        {'index': 4, 'name': 'initial', 'label': 'Initial', 'field': 'initial', 'type': 'text', 'placeholder': 'Initial', 'searchable': True, 'lookup': 'icontains'},
        {'index': 5, 'name': 'name', 'label': 'Name', 'field': 'name', 'type': 'text', 'placeholder': 'Name', 'searchable': True, 'lookup': 'icontains'},
        {'index': 6, 'name': 'department_name', 'label': 'Department', 'field': 'department__name', 'type': 'text', 'placeholder': 'Department', 'searchable': True, 'lookup': 'icontains'},
        {'index': 7, 'name': 'group_name', 'label': 'Product Group', 'field': 'group__name', 'type': 'text', 'placeholder': 'Product Group', 'searchable': True, 'lookup': 'icontains'},
        {'index': 8, 'name': 'sub_group_name', 'label': 'Sub Group', 'field': 'sub_group__name', 'type': 'text', 'placeholder': 'Sub Group', 'searchable': True, 'lookup': 'icontains'},
        {'index': 9, 'name': 'description', 'label': 'Description', 'field': 'description', 'type': 'text', 'placeholder': 'Description', 'searchable': True, 'lookup': 'icontains'},
        {'index': 10, 'name': 'remark', 'label': 'Remark', 'field': 'remark', 'type': 'text', 'placeholder': 'Remark', 'searchable': True, 'lookup': 'icontains'},
        {'index': 11, 'name': 'status', 'label': 'Status', 'field': 'status_label', 'type': 'dropdown', 'searchable': True, 'lookup': 'iexact', 'options': [
            {'value': '', 'label': 'All'},
            {'value': 'Active', 'label': 'Active'},
            {'value': 'Inactive', 'label': 'Inactive'},
        ]},
    ]


class List(ModelMetadataMixin, GenericListView):
    template_name = 'crm/kpdm_program/list.html'
    namespace = This.namespace
    model = This.model
    columns = This.columns

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['columns'] = self.columns
        context['page_title'] = 'KPDM Program'
        context['card_title'] = 'KPDM Program List'
        context['add_url'] = reverse_lazy(f'{This.namespace}:{This.model_lower}-add')
        context['custom_js'] = 'custom/js/kpdm-program_list.js'
        context['table_id'] = 'kpdmprogram_table'
        context['tbody_id'] = 'kpdmprogram_tbody'
        return context


class Ajax(AjaxDatatable):
    model = This.model
    default_order_column = 1
    default_order_dir = 'asc'
    select = ['department', 'group', 'sub_group']
    annotate = {
        'status_label': Case(
            When(status=1, then=Value('Active')),
            When(status=0, then=Value('Inactive')),
            default=Value(''),
            output_field=CharField(),
        )
    }

    def dispatch(self, request, *args, **kwargs):
        self.columns = List.columns
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return super().get_queryset()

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
            try:
                value = get_nested_attr(obj, field, '')
            except Exception:
                value = ''
            if isinstance(value, (datetime.date, datetime.datetime)):
                value = date_format(value, 'Y-m-d')
            elif hasattr(obj, f'get_{field}_display'):
                value = getattr(obj, f'get_{field}_display')()

            row[key] = str(value) if value is not None else ''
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


class Create(CreateView):
    model = This.model
    form_class = This.form_class
    template_name = This.form_template

    def get_success_url(self):
        return reverse_lazy(This.url_list)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['mode'] = 'add'
        context['page_title'] = 'Create KPDM Program'
        context['card_title'] = 'Create KPDM Program'
        context['list_url'] = reverse_lazy(This.url_list)
        return context


class Update(UpdateView):
    model = This.model
    form_class = This.form_class
    template_name = This.form_template
    success_url = reverse_lazy(This.url_list)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['mode'] = 'edit'
        context[This.model.__name__.lower()] = self.object
        context['page_title'] = f'Edit KPDM Program: {self.object.name}'
        context['card_title'] = 'Edit KPDM Program'
        context['list_url'] = reverse_lazy(This.url_list)
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, 'Changes saved successfully.')
        return response


class Detail(DetailView):
    model = This.model
    form_class = This.form_class
    template_name = This.form_template

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['mode'] = 'view'
        context[This.model.__name__.lower()] = self.object
        context['page_title'] = f'View KPDM Program: {self.object.name}'
        context['card_title'] = 'View KPDM Program'
        context['list_url'] = reverse_lazy(This.url_list)

        form = This.form_class(instance=self.object)
        for name, field in form.fields.items():
            field.widget.attrs['readonly'] = 'readonly'
            field.widget.attrs['class'] = field.widget.attrs.get('class', '') + ' form-control-plaintext'
        form.fields['status'].disabled = True
        form.fields['department'].disabled = True
        form.fields['sub_group'].disabled = True

        context['form'] = form
        return context


class SoftDel(SoftDelete):
    model = This.model
    namespace = This.namespace
    url_list = This.url_list


from django.http import JsonResponse
from django.views import View
from apps.sales.models import Product, ProductSubgroup, ProductGroup
from apps.humancapital.models.structure_models import Organization

class CascadeFilterView(View):
    def get(self, request, *args, **kwargs):
        action = request.GET.get('action')
        
        if action == 'get_groups':
            subgroups = ProductSubgroup.objects.filter(deleted=False, status=1)
            group_ids = subgroups.values_list('group_id', flat=True).distinct()
            groups = ProductGroup.objects.filter(id__in=group_ids, deleted=False, status=1).order_by('name')
            data = [{'id': g.id, 'name': g.name} for g in groups]
            return JsonResponse({'results': data})
            
        elif action == 'get_subgroups':
            group_id = request.GET.get('group_id')
            if not group_id:
                return JsonResponse({'results': []})
            subgroups = ProductSubgroup.objects.filter(group_id=group_id, deleted=False, status=1).order_by('name')
            data = [{'id': sg.id, 'name': sg.name} for sg in subgroups]
            return JsonResponse({'results': data})
            
        elif action == 'get_products':
            subgroup_id = request.GET.get('subgroup_id')
            group_id = request.GET.get('group_id')
            if subgroup_id:
                products = Product.objects.filter(subgroup_id=subgroup_id, deleted=False, status=1).order_by('name')
            elif group_id:
                products = Product.objects.filter(subgroup__group_id=group_id, deleted=False, status=1).order_by('name')
            else:
                return JsonResponse({'results': []})
            data = [{'id': p.id, 'name': p.name} for p in products]
            return JsonResponse({'results': data})
            
        return JsonResponse({'error': 'Invalid action'}, status=400)