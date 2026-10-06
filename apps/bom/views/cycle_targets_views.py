import csv
from decimal import Decimal, InvalidOperation
from io import BytesIO

import pandas as pd
from openpyxl import Workbook
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse, HttpResponseRedirect
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils.text import slugify
from django.views import View
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from apps.bom.forms import CycleTargetForm, CycleTargetImportForm
from apps.bom.repositories.best_estimate_repository import BestEstimateRepository
from apps.humancapital.models import Position
from apps.sales.models import CycleTarget, Product


REQUIRED_IMPORT_COLUMNS = [
    "product_code",
    "month",
    "year",
    "type",
    "qty",
    "value",
    "version",
]

POSITION_LOOKUP_COLUMNS = {
    "am": ("am", "am_code", "am_name", "am_id"),
    "mr": ("mr", "mr_code", "mr_name", "mr_id"),
    "rm": ("rm", "rm_code", "rm_name", "rm_id"),
}

POSITION_REFERENCE_SHEET = "humancapital_position"
TEMPLATE_INPUT_COLUMNS = [
    "product_code",
    "month",
    "year",
    "type",
    "qty",
    "value",
    "am",
    "mr",
    "rm",
    "version",
    "remark",
]


def _normalize_import_columns(columns):
    return [str(column).strip().lower().replace(" ", "_") for column in columns]


def _is_blank(value):
    if value is None:
        return True
    if isinstance(value, float) and pd.isna(value):
        return True
    return str(value).strip() == ""


def _parse_int(value, field_name, row_number, *, allow_blank=False):
    if _is_blank(value):
        if allow_blank:
            return None
        raise ValueError(f"Row {row_number}: {field_name} is required.")

    try:
        return int(Decimal(str(value).strip().replace(",", "")))
    except (InvalidOperation, ValueError):
        raise ValueError(f"Row {row_number}: {field_name} is invalid.")


def _parse_decimal(value, field_name, row_number, *, allow_blank=False):
    if _is_blank(value):
        if allow_blank:
            return None
        raise ValueError(f"Row {row_number}: {field_name} is required.")

    try:
        return Decimal(str(value).strip().replace(",", ""))
    except (InvalidOperation, ValueError):
        raise ValueError(f"Row {row_number}: {field_name} is invalid.")


def _normalize_lookup_value(value):
    if _is_blank(value):
        return None
    return str(value).strip().casefold()


def _find_first_position_value(row, role):
    for column_name in POSITION_LOOKUP_COLUMNS[role]:
        if column_name in row and not _is_blank(row.get(column_name)):
            return row.get(column_name), column_name
    return None, None


def _build_position_lookup_maps():
    positions = list(
        Position.objects.filter(deleted=False).only("id", "code", "name", "shortname").order_by("id")
    )
    positions_by_id = {str(position.id): position for position in positions}
    positions_by_text = {}

    for position in positions:
        for candidate in {position.code, position.name, position.shortname}:
            normalized = _normalize_lookup_value(candidate)
            if not normalized:
                continue
            positions_by_text.setdefault(normalized, []).append(position)

    return positions_by_id, positions_by_text


def _resolve_position_id(row, role, row_number, positions_by_id, positions_by_text):
    raw_value, source_column = _find_first_position_value(row, role)
    if raw_value is None:
        return None

    raw_text = str(raw_value).strip()
    if source_column == f"{role}_id":
        position = positions_by_id.get(raw_text)
        if position is None:
            raise ValueError(
                f"Row {row_number}: {source_column} '{raw_text}' was not found in {POSITION_REFERENCE_SHEET}."
            )
        return position.id

    matches = positions_by_text.get(_normalize_lookup_value(raw_text), [])
    if not matches and raw_text.isdigit():
        position = positions_by_id.get(raw_text)
        if position is not None:
            return position.id

    if len(matches) == 1:
        return matches[0].id

    if len(matches) > 1:
        raise ValueError(
            f"Row {row_number}: {role} '{raw_text}' is ambiguous. Use a unique code from {POSITION_REFERENCE_SHEET}."
        )

    raise ValueError(
        f"Row {row_number}: {role} '{raw_text}' was not found in {POSITION_REFERENCE_SHEET}."
    )


def _read_import_dataframe(uploaded_file):
    file_name = uploaded_file.name.lower()
    if file_name.endswith(".csv"):
        return pd.read_csv(uploaded_file, dtype=str)
    if file_name.endswith(".xlsx") or file_name.endswith(".xls"):
        return pd.read_excel(uploaded_file, dtype=str)
    raise ValueError("Unsupported file format. Use CSV or Excel.")


class CycleTargetAccessMixin(LoginRequiredMixin, UserPassesTestMixin):
    raise_exception = True

    @staticmethod
    def has_cycle_target_access(user):
        if not getattr(user, "is_authenticated", False):
            return False

        if user.is_superuser:
            return True

        assignment = BestEstimateRepository.get_user_assignment(user)
        
        # Allow Head Office (HO) assignment (original check)
        if BestEstimateRepository.is_ho_assignment(assignment):
            return True

        # Allow Regional Manager (RM) assignment
        if BestEstimateRepository.is_rm_assignment(assignment):
            return True

        # Allow users given explicit menu access via CMSPermission
        try:
            from apps.cms.models.menusystem import MenuItem
            from apps.base.models.permission_models import CMSPermission
            
            menu = MenuItem.objects.filter(code="BO907").first() or MenuItem.objects.filter(url="/bom/cycle-targets").first()
            if menu and CMSPermission.has_permission(user, menu=menu):
                return True
        except Exception:
            pass

        return False

    def test_func(self):
        return self.has_cycle_target_access(self.request.user)

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise PermissionDenied
        return super().handle_no_permission()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_hard_delete"] = self.request.user.is_superuser
        return context


class CycleTargetListView(CycleTargetAccessMixin, ListView):
    model = CycleTarget
    template_name = "bom/cycle_targets/list.html"
    context_object_name = "cycle_targets"

    def get_queryset(self):
        return (
            CycleTarget.objects.filter(deleted=False)
            .select_related("group", "subgroup", "item", "mr", "am", "rm")
            .order_by("-year", "-month", "item__name", "id")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["import_form"] = kwargs.get("import_form") or CycleTargetImportForm()
        return context


class CycleTargetTemplateDownloadView(CycleTargetAccessMixin, View):
    def get(self, request, *args, **kwargs):
        workbook = Workbook()
        input_sheet = workbook.active
        input_sheet.title = "cycle_targets"
        input_sheet.append(TEMPLATE_INPUT_COLUMNS)

        reference_positions = list(
            Position.objects.filter(deleted=False)
            .only("id", "code", "name", "shortname")
            .order_by("name", "id")
        )
        sample_codes = [position.code for position in reference_positions if position.code][:3]
        while len(sample_codes) < 3:
            sample_codes.append("")

        input_sheet.append(
            [
                "PHYSIO",
                "5",
                "2026",
                "REG",
                "390",
                "7605000",
                sample_codes[0],
                sample_codes[1],
                sample_codes[2],
                "1.0",
                "Use code/name from humancapital_position sheet",
            ]
        )

        reference_sheet = workbook.create_sheet(POSITION_REFERENCE_SHEET)
        reference_sheet.append(["id", "code", "name", "shortname"])
        for position in reference_positions:
            reference_sheet.append(
                [
                    position.id,
                    position.code or "",
                    position.name or "",
                    position.shortname or "",
                ]
            )

        buffer = BytesIO()
        workbook.save(buffer)
        buffer.seek(0)

        response = HttpResponse(
            buffer.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="cycle_target_import_template.xlsx"'
        return response


class CycleTargetImportView(CycleTargetAccessMixin, View):
    def post(self, request, *args, **kwargs):
        form = CycleTargetImportForm(request.POST, request.FILES)
        if not form.is_valid():
            for field_errors in form.errors.values():
                for error in field_errors:
                    messages.error(request, error)
            return redirect("bom:cycle_targets:cycle_target_list")

        try:
            dataframe = _read_import_dataframe(form.cleaned_data["file"])
            created_count, updated_count = self._import_dataframe(dataframe, request.user)
        except ValueError as exc:
            messages.error(request, str(exc))
            return redirect("bom:cycle_targets:cycle_target_list")
        except Exception as exc:
            messages.error(request, f"Import failed: {exc}")
            return redirect("bom:cycle_targets:cycle_target_list")

        messages.success(
            request,
            f"Import completed. Created {created_count} record(s), updated {updated_count} record(s).",
        )
        return redirect("bom:cycle_targets:cycle_target_list")

    @classmethod
    def _import_dataframe(cls, dataframe, user):
        if dataframe is None or dataframe.empty:
            raise ValueError("Import file is empty.")

        dataframe = dataframe.copy()
        dataframe.columns = _normalize_import_columns(dataframe.columns)

        missing_columns = [
            column for column in REQUIRED_IMPORT_COLUMNS if column not in dataframe.columns
        ]
        if missing_columns:
            raise ValueError(
                "Missing required columns: " + ", ".join(missing_columns)
            )

        records = dataframe.to_dict(orient="records")
        product_codes = {
            str(row.get("product_code", "")).strip()
            for row in records
            if not _is_blank(row.get("product_code"))
        }
        product_map = {
            product.code: product
            for product in Product.objects.select_related("subgroup", "subgroup__group").filter(
                code__in=product_codes,
                deleted=False,
            )
        }
        positions_by_id, positions_by_text = _build_position_lookup_maps()

        created_count = 0
        updated_count = 0
        seen_codes = set()

        with transaction.atomic():
            for index, row in enumerate(records, start=2):
                if all(_is_blank(value) for value in row.values()):
                    continue

                product_code = str(row.get("product_code", "")).strip()
                if not product_code:
                    raise ValueError(f"Row {index}: product_code is required.")

                product = product_map.get(product_code)
                if product is None:
                    raise ValueError(f"Row {index}: product_code '{product_code}' was not found.")

                month = _parse_int(row.get("month"), "month", index)
                year = _parse_int(row.get("year"), "year", index)
                qty = _parse_int(row.get("qty"), "qty", index)
                value = _parse_decimal(row.get("value"), "value", index)
                version = _parse_decimal(row.get("version"), "version", index)
                am_id = _resolve_position_id(
                    row,
                    "am",
                    index,
                    positions_by_id,
                    positions_by_text,
                )
                mr_id = _resolve_position_id(
                    row,
                    "mr",
                    index,
                    positions_by_id,
                    positions_by_text,
                )
                rm_id = _resolve_position_id(
                    row,
                    "rm",
                    index,
                    positions_by_id,
                    positions_by_text,
                )
                cycle_type = str(row.get("type", "")).strip().upper()
                if not cycle_type:
                    raise ValueError(f"Row {index}: type is required.")

                subgroup = product.subgroup
                group = subgroup.group if subgroup else None
                code = CycleTargetForm.build_code(
                    year=year,
                    month=month,
                    group_id=group.id if group else None,
                    subgroup_id=subgroup.id if subgroup else None,
                    item_id=product.id,
                    cycle_type=cycle_type,
                    version=version.quantize(Decimal("0.1")),
                )
                if code in seen_codes:
                    raise ValueError(f"Row {index}: duplicate code '{code}' in import file.")
                seen_codes.add(code)

                name = CycleTargetForm.build_name(
                    year=year,
                    month=month,
                    group_id=group.id if group else None,
                    subgroup_id=subgroup.id if subgroup else None,
                    item_id=product.id,
                )

                target = CycleTarget.objects.filter(code=code).first()
                is_create = target is None
                if target is None:
                    target = CycleTarget()

                target.name = name
                target.code = code
                target.slug = slugify(code)
                target.status = 1
                target.deleted = False
                target.group = group
                target.subgroup = subgroup
                target.item = product
                target.mr_id = mr_id
                target.am_id = am_id
                target.rm_id = rm_id
                target.month = month
                target.year = year
                target.type = cycle_type
                target.qty = qty
                target.value = value
                target.version = version.quantize(Decimal("0.1"))
                target.remark = str(row.get("remark", "")).strip()
                target.save(user=user)

                if is_create:
                    created_count += 1
                else:
                    updated_count += 1

        return created_count, updated_count


class CycleTargetCreateView(CycleTargetAccessMixin, CreateView):
    model = CycleTarget
    form_class = CycleTargetForm
    template_name = "bom/cycle_targets/form.html"
    success_url = reverse_lazy("bom:cycle_targets:cycle_target_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Cycle Target saved successfully.")
        return response


class CycleTargetUpdateView(CycleTargetAccessMixin, UpdateView):
    model = CycleTarget
    form_class = CycleTargetForm
    template_name = "bom/cycle_targets/form.html"
    success_url = reverse_lazy("bom:cycle_targets:cycle_target_list")

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Cycle Target updated successfully.")
        return response


class CycleTargetDeleteView(CycleTargetAccessMixin, DeleteView):
    model = CycleTarget
    success_url = reverse_lazy("bom:cycle_targets:cycle_target_list")

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()

        if request.user.is_superuser:
            self.object.__class__.objects.filter(pk=self.object.pk).delete()
        else:
            self.object.delete()

        messages.success(request, "Cycle Target deleted successfully.")
        return HttpResponseRedirect(self.get_success_url())