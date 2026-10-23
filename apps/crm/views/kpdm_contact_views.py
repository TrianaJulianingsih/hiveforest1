import datetime

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Case, CharField, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.dateformat import format as date_format
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, UpdateView

from apps.base.datatable.views_datatable import AjaxDatatable
from apps.base.forms.profile_forms import PersonForm
from apps.base.mixins import ModelMetadataMixin
from apps.base.models.people_models import Person
from apps.base.models.utils_models import get_nested_attr, toggle_status
from apps.base.views.generic_views import GenericListView, SoftDelete
from apps.crm.forms.kpdm_contact_form import KPDMContactForm
from apps.crm.models.kpdm_models import KPDMContact


class This:
    namespace = 'crm'
    module = 'kpdm_contact'
    model = KPDMContact
    model_lower = 'kpdmcontact'
    form_template = 'crm/kpdm_contact/form.html'
    form_class = KPDMContactForm
    url_edit = f'{namespace}:{model_lower}-edit'
    url_list = f'{namespace}:{model_lower}-list'
    ph_1 = 'Use | splitter'
    columns = [
        {'index': 1, 'name': 'id', 'label': 'ID', 'field': 'id', 'type': 'text', 'placeholder': ph_1, 'searchable': True, 'lookup': 'icontains'},
        {'index': 2, 'name': 'name', 'label': 'Name', 'field': 'name', 'type': 'text', 'placeholder': 'Name', 'searchable': True, 'lookup': 'icontains'},
        {'index': 3, 'name': 'full_name', 'label': 'Full Name', 'field': 'name', 'type': 'text', 'placeholder': 'Full Name', 'searchable': True, 'lookup': 'icontains'},
        {'index': 4, 'name': 'description', 'label': 'Description', 'field': 'description', 'type': 'text', 'placeholder': 'Description', 'searchable': True, 'lookup': 'icontains'},
        {'index': 5, 'name': 'remark', 'label': 'Remark', 'field': 'remark', 'type': 'text', 'placeholder': 'Remark', 'searchable': True, 'lookup': 'icontains'},
        {'index': 6, 'name': 'status', 'label': 'Status', 'field': 'status_label', 'type': 'dropdown', 'searchable': True, 'lookup': 'iexact', 'options': [
            {'value': '', 'label': 'All'},
            {'value': 'Active', 'label': 'Active'},
            {'value': 'Inactive', 'label': 'Inactive'},
        ]},
    ]


class List(ModelMetadataMixin, GenericListView):
    template_name = 'crm/kpdm_contact/list.html'
    namespace = This.namespace
    model = This.model
    columns = This.columns

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['columns'] = self.columns
        context['page_title'] = 'KPDM Contact'
        context['card_title'] = 'KPDM Contact List'
        context['add_url'] = reverse_lazy(f'{This.namespace}:{This.model_lower}-add')
        context['custom_js'] = 'custom/js/kpdm-contact_list.js'
        context['table_id'] = 'kpdmcontact_table'
        context['tbody_id'] = 'kpdmcontact_tbody'
        return context


class Ajax(AjaxDatatable):
    model = This.model
    default_order_column = 1
    default_order_dir = 'asc'
    select = ['person']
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
            if key == 'full_name':
                value = obj.full_name
            else:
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
        context['page_title'] = 'Create KPDM Contact'
        context['card_title'] = 'Create KPDM Contact'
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
        context['page_title'] = f'Edit KPDM Contact: {self.object.name}'
        context['card_title'] = 'Edit KPDM Contact'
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
        context['page_title'] = f'View KPDM Contact: {self.object.name}'
        context['card_title'] = 'View KPDM Contact'
        context['list_url'] = reverse_lazy(This.url_list)

        form = This.form_class(instance=self.object)
        for name, field in form.fields.items():
            field.widget.attrs['readonly'] = 'readonly'
            field.widget.attrs['class'] = field.widget.attrs.get('class', '') + ' form-control-plaintext'
        form.fields['status'].disabled = True
        form.fields['person'].disabled = True

        context['form'] = form
        return context


class SoftDel(SoftDelete):
    model = This.model
    namespace = This.namespace
    url_list = This.url_list


class PersonPopupCreateView(CreateView):
    model = Person
    form_class = PersonForm
    template_name = "people/person_popup_form.html"

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        default_status = Person._meta.get_field('status').default
        form.fields['status'].required = False
        form.fields['status'].initial = default_status
        form.fields['status'].widget = forms.HiddenInput()
        return form

    def form_valid(self, form):
        person = form.save()

        return render(
            self.request,
            "people/person_popup_success.html",
            {
                "person": person
            }
        )


class PersonPopupUpdateView(UpdateView):
    model = Person
    form_class = PersonForm
    template_name = "people/person_popup_form.html"

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields['status'].required = False
        form.fields['status'].widget = forms.HiddenInput()
        return form

    def form_valid(self, form):
        person = form.save()

        return render(
            self.request,
            "people/person_popup_success.html",
            {
                "person": person
            }
        )