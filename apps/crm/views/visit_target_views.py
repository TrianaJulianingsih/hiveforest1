import calendar

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.dateformat import format as date_format
from django.views.generic import FormView

from apps.base.datatable.views_datatable import AjaxDatatable
from apps.base.views.generic_views import GenericListView
from apps.crm.forms.visit_target_form import (
    CreateYearlyVisitTargetForm,
    ReviseVisitTargetForm,
)
from apps.crm.models.kpdm_models import KPDMVisitTarget


MONTH_OPTIONS = [{"value": "", "label": "All"}] + [
    {"value": month, "label": calendar.month_name[month]} for month in range(1, 13)
]
MONTH_LABELS = {month: calendar.month_name[month] for month in range(1, 13)}

VISIT_TARGET_COLUMNS = [
    {
        "index": 1,
        "name": "code",
        "label": "Code",
        "field": "code",
        "type": "text",
        "placeholder": "Code",
        "searchable": True,
        "lookup": "icontains",
    },
    {
        "index": 2,
        "name": "year",
        "label": "Year",
        "field": "year",
        "type": "text",
        "placeholder": "Year",
        "searchable": True,
        "lookup": "exact",
    },
    {
        "index": 3,
        "name": "month_label",
        "label": "Month",
        "field": "month",
        "type": "dropdown",
        "placeholder": "",
        "searchable": True,
        "lookup": "exact",
        "options": MONTH_OPTIONS,
    },
    {
        "index": 4,
        "name": "target_count",
        "label": "Target Count",
        "field": "target_count",
        "type": "text",
        "placeholder": "Target",
        "searchable": True,
        "lookup": "exact",
    },
    {
        "index": 5,
        "name": "effective_at",
        "label": "Effective At",
        "field": "effective_at",
        "type": "text",
        "placeholder": "YYYY-MM-DD",
        "searchable": True,
        "lookup": "icontains",
    },
]


class StaffRequiredMixin(LoginRequiredMixin):
    pass


def create_yearly_visit_targets(year: int, target_count: int):
    now = timezone.now()

    if KPDMVisitTarget.objects.filter(
        year=year,
        deleted=False,
        terminated_at__isnull=True,
    ).exists():
        raise ValidationError(f"Active Visit Target for {year} already exists.")

    with transaction.atomic():
        for month in range(1, 13):
            KPDMVisitTarget.objects.create(
                year=year,
                month=month,
                target_count=target_count,
                effective_at=now,
            )


def revise_visit_targets_from_next_month(year: int, new_target_count: int):
    now = timezone.now()
    current_year = now.year
    current_month = now.month

    if year < current_year:
        raise ValidationError("Tidak dapat merevisi target untuk tahun yang sudah lewat.")
    elif year == current_year:
        start_month = current_month + 1
        if start_month > 12:
            raise ValidationError("Tidak dapat merevisi target untuk tahun berjalan di bulan Desember.")
    else:  # year > current_year
        start_month = 1

    with transaction.atomic():
        active_rows = list(
            KPDMVisitTarget.objects.select_for_update()
            .filter(
                year=year,
                month__gte=start_month,
                month__lte=12,
                deleted=False,
                terminated_at__isnull=True,
            )
            .order_by("month", "-effective_at")
        )

        if not active_rows:
            raise ValidationError(
                f"No active Visit Target found for {year} from month {start_month} to December."
            )

        expected_months = list(range(start_month, 13))
        active_months = [row.month for row in active_rows]
        if active_months != expected_months:
            raise ValidationError(
                "Active Visit Target rows are incomplete from start month to December."
            )

        for row in active_rows:
            row.terminated_at = now
            row.save()

        for month in expected_months:
            KPDMVisitTarget.objects.create(
                year=year,
                month=month,
                target_count=new_target_count,
                effective_at=now,
            )


def get_active_visit_target_for_period(year: int, month: int, at=None) -> KPDMVisitTarget:
    reference_time = at or timezone.now()
    queryset = KPDMVisitTarget.objects.filter(
        year=year,
        month=month,
        deleted=False,
        effective_at__lte=reference_time,
    ).filter(Q(terminated_at__isnull=True) | Q(terminated_at__gt=reference_time))

    count = queryset.count()
    if count == 0:
        raise ValidationError(f"Visit Target for {year}-{month:02d} has not been set.")
    if count > 1:
        raise ValidationError(f"Multiple active Visit Targets found for {year}-{month:02d}.")

    return queryset.first()


def get_required_visit_plan_count(year: int, month: int, at=None) -> int:
    return get_active_visit_target_for_period(year, month, at=at).target_count


class VisitTargetListView(StaffRequiredMixin, GenericListView):
    template_name = "crm/visit_target/list.html"
    columns = VISIT_TARGET_COLUMNS
    page_title = "HiveForest | Visit Targets"
    card_title = "Visit Targets"
    add_url = reverse_lazy("crm:visit-target-add")
    custom_js = "custom/js/visit-target_list.js"
    table_id = "visit-target_table"
    tbody_id = "visit-target-list-body"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "columns": self.columns,
                "vis_col": [col["label"] for col in self.columns],
                "add_url": self.add_url,
                "custom_js": self.custom_js,
                "table_id": self.table_id,
                "tbody_id": self.tbody_id,
                "page_title": self.page_title,
                "card_title": self.card_title,
                "revise_url": reverse_lazy("crm:visit-target-revise"),
                "month_options": MONTH_OPTIONS,
            }
        )
        return context


class VisitTargetAjaxView(StaffRequiredMixin, AjaxDatatable):
    model = KPDMVisitTarget
    columns = VISIT_TARGET_COLUMNS
    default_order_column = 2

    def get_queryset(self):
        return (
            self.model.objects.filter(deleted=False, terminated_at__isnull=True)
            .order_by("-year", "-month", "-effective_at")
        )

    def get_search_filter(self, search_value):
        query = Q(code__icontains=search_value) | Q(name__icontains=search_value)
        if search_value.isdigit():
            number = int(search_value)
            query |= Q(year=number) | Q(month=number) | Q(target_count=number)
        return query

    def format_row(self, obj):
        effective_at = timezone.localtime(obj.effective_at) if timezone.is_aware(obj.effective_at) else obj.effective_at
        return {
            "id": obj.id,
            "code": obj.code,
            "year": str(obj.year),
            "month_label": MONTH_LABELS.get(obj.month, str(obj.month)),
            "target_count": str(obj.target_count),
            "effective_at": date_format(effective_at, "Y-m-d H:i"),
        }


class VisitTargetCreateYearlyView(StaffRequiredMixin, FormView):
    template_name = "crm/visit_target/form.html"
    form_class = CreateYearlyVisitTargetForm
    success_url = reverse_lazy("crm:visit-target-list")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "page_title": "HiveForest | Create Visit Target",
                "card_title": "Create Yearly Visit Target",
                "back_url": reverse_lazy("crm:visit-target-list"),
                "submit_label": "Create Yearly Target",
                "description_text": "Create active Visit Target rows for January until December in the selected year.",
            }
        )
        return context

    def form_valid(self, form):
        try:
            create_yearly_visit_targets(
                year=form.cleaned_data["year"],
                target_count=form.cleaned_data["target_count"],
            )
        except ValidationError as exc:
            form.add_error(None, exc.messages[0])
            return self.form_invalid(form)

        messages.success(
            self.request,
            f"Visit Target for {form.cleaned_data['year']} has been created successfully.",
        )
        return super().form_valid(form)


class VisitTargetReviseView(StaffRequiredMixin, FormView):
    template_name = "crm/visit_target/form.html"
    form_class = ReviseVisitTargetForm
    success_url = reverse_lazy("crm:visit-target-list")

    def get_initial(self):
        initial = super().get_initial()
        initial["year"] = self.request.GET.get("year") or timezone.now().year
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        now = timezone.now()
        target_year = self.request.GET.get("year") or now.year
        try:
            target_year = int(target_year)
        except (TypeError, ValueError):
            target_year = now.year

        if target_year > now.year:
            start_month_name = calendar.month_name[1]
        else:
            next_month = now.month + 1
            if next_month > 12:
                start_month_name = "N/A"
            else:
                start_month_name = calendar.month_name[next_month]

        context.update(
            {
                "page_title": "HiveForest | Revise Visit Target",
                "card_title": "Revise Visit Target",
                "back_url": reverse_lazy("crm:visit-target-list"),
                "submit_label": "Revise Target",
                "description_text": (
                    f"This action will terminate active Visit Target rows from {start_month_name} until December and create replacement rows with the new target count."
                ),
            }
        )
        return context

    def form_valid(self, form):
        try:
            revise_visit_targets_from_next_month(
                year=form.cleaned_data["year"],
                new_target_count=form.cleaned_data["target_count"],
            )
        except ValidationError as exc:
            form.add_error(None, exc.messages[0])
            return self.form_invalid(form)

        messages.success(
            self.request,
            f"Visit Target for {form.cleaned_data['year']} has been revised successfully.",
        )
        return super().form_valid(form)
