import json
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.http import JsonResponse
from django.views import View
from django.utils.translation import get_language
from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    PermissionRequiredMixin,
)
from django.views.generic import (
    CreateView,
    ListView,
    UpdateView,
)

from apps.bom.forms import (
    BestEstimateForm,
)
from apps.bom.models import (
    BestEstimate,
)
from apps.bom.services import (
    BestEstimateService,
)
from apps.bom.services.best_estimate_permission import BestEstimatePermission
from apps.bom.repositories.best_estimate_repository import (
    BestEstimateRepository,
)
from apps.bom.calculators.best_estimate_calculator import BestEstimateCalculator
from apps.base.utils.translation_utils import get_module_translations


class BestEstimateAccessMixin(PermissionRequiredMixin):
    required_access = "view"

    def has_permission(self):
        user = self.request.user

        if self.required_access == "view":
            return BestEstimatePermission.can_access_module(user)
        if self.required_access == "create":
            return BestEstimatePermission.can_create(user)
        if self.required_access == "edit":
            return BestEstimatePermission.can_edit(user)
        if self.required_access == "submit":
            return BestEstimatePermission.can_submit(user)
        if self.required_access == "approve":
            return BestEstimatePermission.can_approve(user)

        return False


class BestEstimateListView(
    LoginRequiredMixin,
    BestEstimateAccessMixin,
    ListView,
):
    model = BestEstimate
    template_name = "best_estimate/list.html"
    required_access = "view"

    def get(self, request, *args, **kwargs):
        # Redirect RM users to RM-specific view
        user_role = BestEstimatePermission.get_user_role(request.user)
        if user_role == "rm":
            return redirect(reverse_lazy("bom:best_estimate:best_estimate_rm_list"))
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return BestEstimate.objects.none()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        current_lang = get_language()
        context["t"] = get_module_translations("best_estimate", current_lang)
        context["default_period"] = BestEstimateService.get_default_period().strftime("%Y-%m")
        context["is_main_worksheet"] = True

        user = self.request.user
        context["user_role"] = BestEstimatePermission.get_user_role(user)
        context["can_add"] = BestEstimatePermission.can_create(user)
        context["can_change"] = BestEstimatePermission.can_edit(user)
        context["can_submit"] = BestEstimatePermission.can_submit(user)
        context["can_approve"] = BestEstimatePermission.can_approve(user)
        context["can_reject"] = BestEstimatePermission.can_reject(user)

        return context


class BestEstimateCreateView(
    LoginRequiredMixin,
    BestEstimateAccessMixin,
    CreateView,
):
    model = BestEstimate
    form_class = BestEstimateForm
    template_name = "best_estimate/form.html"
    required_access = "create"

    def form_valid(self, form):
        try:
            header = BestEstimateService.create_best_estimate(
                user=self.request.user,
                period=form.cleaned_data["period"],
            )

            messages.success(
                self.request,
                "Best Estimate berhasil dibuat.",
            )

            return redirect(
                "bom:best_estimate:best_estimate_edit",
                pk=header.pk,
            )

        except Exception as ex:
            messages.error(
                self.request,
                str(ex),
            )
            return self.form_invalid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        current_lang = get_language()
        context["t"] = get_module_translations("best_estimate", current_lang)
        context["is_create"] = True
        return context


class BestEstimateUpdateView(
    LoginRequiredMixin,
    BestEstimateAccessMixin,
    UpdateView,
):
    model = BestEstimate
    form_class = BestEstimateForm
    template_name = "best_estimate/form.html"
    required_access = "view"
    success_url = reverse_lazy("bom:best_estimate:best_estimate_list")

    def get_queryset(self):
        return BestEstimatePermission.get_scoped_queryset(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        current_lang = get_language()
        context["t"] = get_module_translations("best_estimate", current_lang)
        context["is_create"] = False
        context["default_period"] = self.object.period.strftime("%Y-%m")
        context["header_context"] = BestEstimateRepository.build_header_context(self.object)

        user = self.request.user
        context["user_role"] = BestEstimatePermission.get_user_role(user)
        context["can_change"] = BestEstimatePermission.can_edit(user)
        context["can_submit"] = BestEstimatePermission.can_submit(user)
        context["can_approve"] = BestEstimatePermission.can_approve(user)
        context["can_reject"] = BestEstimatePermission.can_reject(user)

        return context


# ==========================================
# AJAX JSON Endpoints
# ==========================================

class BestEstimateWorksheetDataAjaxView(LoginRequiredMixin, BestEstimateAccessMixin, View):
    required_access = "view"

    def get(self, request):
        try:
            period = request.GET.get("period")
            header_id = request.GET.get("header_id")
            payload = BestEstimateService.get_worksheet_payload(
                user=request.user,
                period=period,
                header_id=header_id,
                auto_create=True,
            )
            return JsonResponse({"status": "success", **payload})
        except Exception as exc:
            return JsonResponse({"status": "error", "message": str(exc)}, status=500)


class BestEstimateWorksheetPreviewAjaxView(LoginRequiredMixin, BestEstimateAccessMixin, View):
    required_access = "view"

    def post(self, request):
        try:
            body = json.loads(request.body)
            header_id = body.get("header_id")
            details = body.get("details", [])
            payload = BestEstimateService.preview_draft_details(
                user=request.user,
                header_id=header_id,
                details_data=details,
            )
            return JsonResponse({"status": "success", **payload})
        except Exception as exc:
            return JsonResponse({"status": "error", "message": str(exc)}, status=500)


class BestEstimateSaveDraftAjaxView(LoginRequiredMixin, BestEstimateAccessMixin, View):
    required_access = "view"

    def post(self, request, pk):
        try:
            body = json.loads(request.body)
            details = body.get("details", [])

            BestEstimateService.save_draft_details(
                header_id=pk,
                details_data=details,
                user=request.user
            )

            current_lang = get_language()
            t = get_module_translations("best_estimate", current_lang)

            return JsonResponse({
                "status": "success",
                "message": t.get("success_save", "Draft saved successfully.")
            })

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class BestEstimateSubmitAjaxView(LoginRequiredMixin, BestEstimateAccessMixin, View):
    required_access = "view"

    def post(self, request, pk):
        try:
            BestEstimateService.submit_best_estimate(
                header_id=pk,
                user=request.user
            )

            current_lang = get_language()
            t = get_module_translations("best_estimate", current_lang)

            return JsonResponse({
                "status": "success",
                "message": t.get("success_submit", "Best Estimate berhasil dikirim ke Review.")
            })

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class BestEstimateApproveAjaxView(LoginRequiredMixin, BestEstimateAccessMixin, View):
    required_access = "view"

    def post(self, request, pk):
        try:
            BestEstimateService.approve_best_estimate(
                header_id=pk,
                user=request.user
            )

            current_lang = get_language()
            t = get_module_translations("best_estimate", current_lang)

            return JsonResponse({
                "status": "success",
                "message": t.get("success_approve", "Best Estimate berhasil diselesaikan.")
            })

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class BestEstimateRejectAjaxView(LoginRequiredMixin, BestEstimateAccessMixin, View):
    """Reject Best Estimate (kembalikan ke DRAFT)."""
    required_access = "view"

    def post(self, request, pk):
        try:
            BestEstimateService.reject_best_estimate(
                header_id=pk,
                user=request.user
            )

            current_lang = get_language()
            t = get_module_translations("best_estimate", current_lang)

            return JsonResponse({
                "status": "success",
                "message": t.get("success_reject", "Best Estimate berhasil di-reject dan dikembalikan ke DRAFT.")
            })

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class BestEstimateRMListView(LoginRequiredMixin, BestEstimateAccessMixin, ListView):
    """View khusus untuk RM melihat dashboard regional manager."""
    model = BestEstimate
    template_name = "best_estimate/rm_dashboard.html"
    required_access = "view"

    def get_queryset(self):
        return BestEstimateRepository.get_scoped_headers(self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        current_lang = get_language()
        context["t"] = get_module_translations("best_estimate", current_lang)
        context["default_period"] = BestEstimateService.get_default_period().strftime("%Y-%m")
        
        user = self.request.user
        context["user_role"] = BestEstimatePermission.get_user_role(user)
        context["can_approve"] = BestEstimatePermission.can_approve(user)
        context["can_reject"] = BestEstimatePermission.can_reject(user)
        
        return context


class BestEstimateRMDashboardDataAjaxView(LoginRequiredMixin, BestEstimateAccessMixin, View):
    """AJAX view untuk mengambil data lengkap Dashboard RM secara side-by-side."""
    required_access = "view"

    def get(self, request):
        try:
            period = request.GET.get("period")
            payload = BestEstimateService.get_rm_dashboard_payload(
                user=request.user,
                period=period,
            )
            return JsonResponse({"status": "success", **payload})
        except Exception as exc:
            return JsonResponse({"status": "error", "message": str(exc)}, status=500)


class BestEstimateRMExportExcelView(LoginRequiredMixin, BestEstimateAccessMixin, View):
    """View untuk export data Best Estimate RM ke format Excel sesuai screenshot."""
    required_access = "view"

    def get(self, request):
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from django.http import HttpResponse

        try:
            period = request.GET.get("period")
            payload = BestEstimateService.get_rm_dashboard_payload(
                user=request.user,
                period=period,
            )
            
            wb = Workbook()
            ws = wb.active
            ws.title = "Best Estimate RM"

            # Styles
            font_title = Font(name="Calibri", size=11, bold=True)
            font_header = Font(name="Calibri", size=9, bold=True)
            font_data = Font(name="Calibri", size=9)
            font_total = Font(name="Calibri", size=9, bold=True)

            fill_gray = PatternFill(fill_type="solid", start_color="E0E0E0", end_color="E0E0E0")
            fill_yellow_light = PatternFill(fill_type="solid", start_color="FFF2CC", end_color="FFF2CC")
            fill_green_light = PatternFill(fill_type="solid", start_color="E2EFDA", end_color="E2EFDA")
            fill_orange_light = PatternFill(fill_type="solid", start_color="FCE4D6", end_color="FCE4D6")

            align_center = Alignment(horizontal="center", vertical="center", wrap_text=True)
            align_left = Alignment(horizontal="left", vertical="center")
            align_right = Alignment(horizontal="right", vertical="center")

            thin_side = Side(border_style="thin", color="BFBFBF")
            border_all = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

            # Metadata Header
            region_info = payload.get("region_info", {})
            ws["A1"] = region_info.get("company_name", "PT Otsuka Indonesia")
            ws["A1"].font = font_title
            ws["A2"] = f"BEST ESTIMATES {payload.get('period_label', '').split()[-1] if payload.get('period_label') else '2026'}"
            ws["A2"].font = font_title

            ws["G1"] = f"Periode: {payload.get('period_label', '-')}"
            ws["G1"].font = font_header
            ws["G2"] = f"Code: {region_info.get('region_code', '-')}"
            ws["G2"].font = font_header
            ws["I2"] = region_info.get("rm_name", "-")
            ws["I2"].font = font_header

            ws["G4"] = str(region_info.get("region_name", "")).upper()
            ws["G4"].font = font_title

            # Table Header Row 6 & 7
            ws["A6"] = "PRODUCT"
            ws.merge_cells("A6:A7")
            ws["A6"].font = font_header
            ws["A6"].alignment = align_center
            ws["A6"].fill = fill_gray
            ws["A6"].border = border_all
            ws["A7"].border = border_all

            # Regional Total Block
            ws["C6"] = "UNIT TOTAL"
            ws.merge_cells("C6:E6")
            ws["C6"].font = font_header
            ws["C6"].alignment = align_center
            ws["C6"].fill = fill_yellow_light
            ws["C6"].border = border_all
            ws["D6"].border = border_all
            ws["E6"].border = border_all

            p_cols = payload.get("period_columns", {})
            ws["C7"] = p_cols.get("month1_label", "Month 1")
            ws["C7"].font = font_header
            ws["C7"].alignment = align_center
            ws["C7"].fill = fill_yellow_light
            ws["C7"].border = border_all

            ws["D7"] = p_cols.get("month2_label", "Month 2")
            ws["D7"].font = font_header
            ws["D7"].alignment = align_center
            ws["D7"].fill = fill_yellow_light
            ws["D7"].border = border_all

            ws["E7"] = p_cols.get("month3_label", "Month 3")
            ws["E7"].font = font_header
            ws["E7"].alignment = align_center
            ws["E7"].fill = fill_yellow_light
            ws["E7"].border = border_all

            ws["F6"] = "VALUE"
            ws.merge_cells("F6:F7")
            ws["F6"].font = font_header
            ws["F6"].alignment = align_center
            ws["F6"].fill = fill_yellow_light
            ws["F6"].border = border_all
            ws["F7"].border = border_all

            # Area Blocks Headers
            col_idx = 7 # start from G
            area_start_cols = {}
            
            for area in payload.get("areas", []):
                # Columns: Avg, Target, Month 1, Month 2, Month 3, Value (6 columns)
                start_col = col_idx
                area_start_cols[area["id"]] = start_col

                ws.cell(row=6, column=start_col, value="Average").font = font_header
                ws.cell(row=6, column=start_col).alignment = align_center
                ws.cell(row=6, column=start_col).border = border_all
                ws.cell(row=7, column=start_col, value="Unit").font = font_header
                ws.cell(row=7, column=start_col).alignment = align_center
                ws.cell(row=7, column=start_col).border = border_all

                ws.cell(row=6, column=start_col+1, value="Target").font = font_header
                ws.cell(row=6, column=start_col+1).alignment = align_center
                ws.cell(row=6, column=start_col+1).border = border_all
                ws.cell(row=7, column=start_col+1, value="Unit").font = font_header
                ws.cell(row=7, column=start_col+1).alignment = align_center
                ws.cell(row=7, column=start_col+1).border = border_all

                # Merged UNIT [Initial] header
                area_initial = area["name"][:3].upper()
                ws.cell(row=6, column=start_col+2, value=f"UNIT {area_initial}").font = font_header
                ws.cell(row=6, column=start_col+2).alignment = align_center
                ws.cell(row=6, column=start_col+2).border = border_all
                ws.merge_cells(start_row=6, start_column=start_col+2, end_row=6, end_column=start_col+4)
                # Apply borders/styles to merged cells
                for c in range(start_col+2, start_col+5):
                    ws.cell(row=6, column=c).border = border_all

                ws.cell(row=7, column=start_col+2, value=p_cols.get("month1_label", "Month 1")).font = font_header
                ws.cell(row=7, column=start_col+2).alignment = align_center
                ws.cell(row=7, column=start_col+2).border = border_all

                ws.cell(row=7, column=start_col+3, value=p_cols.get("month2_label", "Month 2")).font = font_header
                ws.cell(row=7, column=start_col+3).alignment = align_center
                ws.cell(row=7, column=start_col+3).border = border_all

                ws.cell(row=7, column=start_col+4, value=p_cols.get("month3_label", "Month 3")).font = font_header
                ws.cell(row=7, column=start_col+4).alignment = align_center
                ws.cell(row=7, column=start_col+4).border = border_all

                ws.cell(row=6, column=start_col+5, value="VALUE").font = font_header
                ws.cell(row=6, column=start_col+5).alignment = align_center
                ws.cell(row=6, column=start_col+5).border = border_all
                ws.merge_cells(start_row=6, start_column=start_col+5, end_row=7, end_column=start_col+5)
                ws.cell(row=7, column=start_col+5).border = border_all

                col_idx += 7 # leave 1 blank column between areas

            # Populate Grid Data
            current_row = 8
            current_subgroup_id = None
            current_subgroup_label = None

            # Subgroup Totals structures
            def write_subgroup_total(label, totals_dict):
                nonlocal current_row
                ws.cell(row=current_row, column=1, value=f"TOTAL {label.upper()}").font = font_total
                ws.cell(row=current_row, column=1).alignment = align_left
                ws.cell(row=current_row, column=1).fill = fill_green_light
                ws.cell(row=current_row, column=1).border = border_all

                # Regional Total
                reg = totals_dict["total_regional"]
                ws.cell(row=current_row, column=3, value=reg["avg_unit"]).font = font_total
                ws.cell(row=current_row, column=3).number_format = '#,##0'
                ws.cell(row=current_row, column=3).fill = fill_green_light
                ws.cell(row=current_row, column=3).border = border_all

                ws.cell(row=current_row, column=4, value=reg["month1_unit"]).font = font_total
                ws.cell(row=current_row, column=4).number_format = '#,##0'
                ws.cell(row=current_row, column=4).fill = fill_green_light
                ws.cell(row=current_row, column=4).border = border_all

                ws.cell(row=current_row, column=5, value=reg["month2_unit"]).font = font_total
                ws.cell(row=current_row, column=5).number_format = '#,##0'
                ws.cell(row=current_row, column=5).fill = fill_green_light
                ws.cell(row=current_row, column=5).border = border_all

                ws.cell(row=current_row, column=6, value=reg["value"]).font = font_total
                ws.cell(row=current_row, column=6).number_format = '#,##0'
                ws.cell(row=current_row, column=6).fill = fill_green_light
                ws.cell(row=current_row, column=6).border = border_all

                for area_id, area_tot in totals_dict["areas"].items():
                    sc = area_start_cols[int(area_id)]
                    ws.cell(row=current_row, column=sc, value=area_tot["avg_unit"]).font = font_total
                    ws.cell(row=current_row, column=sc).number_format = '#,##0'
                    ws.cell(row=current_row, column=sc).fill = fill_green_light
                    ws.cell(row=current_row, column=sc).border = border_all

                    ws.cell(row=current_row, column=sc+1, value=area_tot["target_unit"]).font = font_total
                    ws.cell(row=current_row, column=sc+1).number_format = '#,##0'
                    ws.cell(row=current_row, column=sc+1).fill = fill_green_light
                    ws.cell(row=current_row, column=sc+1).border = border_all

                    ws.cell(row=current_row, column=sc+2, value=area_tot["month1_unit"]).font = font_total
                    ws.cell(row=current_row, column=sc+2).number_format = '#,##0'
                    ws.cell(row=current_row, column=sc+2).fill = fill_green_light
                    ws.cell(row=current_row, column=sc+2).border = border_all

                    ws.cell(row=current_row, column=sc+3, value=area_tot["month2_unit"]).font = font_total
                    ws.cell(row=current_row, column=sc+3).number_format = '#,##0'
                    ws.cell(row=current_row, column=sc+3).fill = fill_green_light
                    ws.cell(row=current_row, column=sc+3).border = border_all

                    ws.cell(row=current_row, column=sc+4, value=area_tot["month3_unit"]).font = font_total
                    ws.cell(row=current_row, column=sc+4).number_format = '#,##0'
                    ws.cell(row=current_row, column=sc+4).fill = fill_green_light
                    ws.cell(row=current_row, column=sc+4).border = border_all

                    ws.cell(row=current_row, column=sc+5, value=area_tot["value"]).font = font_total
                    ws.cell(row=current_row, column=sc+5).number_format = '#,##0'
                    ws.cell(row=current_row, column=sc+5).fill = fill_green_light
                    ws.cell(row=current_row, column=sc+5).border = border_all

                current_row += 1

            subgroup_totals = None
            grand_totals = {
                "total_regional": {"avg_unit": 0, "month1_unit": 0, "month2_unit": 0, "month3_unit": 0, "value": 0},
                "areas": {a["id"]: {"avg_unit": 0, "target_unit": 0, "month1_unit": 0, "month2_unit": 0, "month3_unit": 0, "value": 0} for a in payload.get("areas", [])}
            }

            for item in payload.get("grid", []):
                sub_id = item["subgroup_id"]
                if sub_id != current_subgroup_id:
                    if current_subgroup_id is not None:
                        write_subgroup_total(current_subgroup_label, subgroup_totals)

                    current_subgroup_id = sub_id
                    current_subgroup_label = item["subgroup_name"]
                    subgroup_totals = {
                        "total_regional": {"avg_unit": 0, "month1_unit": 0, "month2_unit": 0, "month3_unit": 0, "value": 0},
                        "areas": {a["id"]: {"avg_unit": 0, "target_unit": 0, "month1_unit": 0, "month2_unit": 0, "month3_unit": 0, "value": 0} for a in payload.get("areas", [])}
                    }

                # Write Product Row
                ws.cell(row=current_row, column=1, value=item["product_name"]).font = font_data
                ws.cell(row=current_row, column=1).alignment = align_left
                ws.cell(row=current_row, column=1).border = border_all

                # Regional total
                tr = item["total_regional"]
                ws.cell(row=current_row, column=3, value=tr["avg_unit"]).font = font_data
                ws.cell(row=current_row, column=3).number_format = '#,##0'
                ws.cell(row=current_row, column=3).border = border_all

                ws.cell(row=current_row, column=4, value=tr["month1_unit"]).font = font_data
                ws.cell(row=current_row, column=4).number_format = '#,##0'
                ws.cell(row=current_row, column=4).border = border_all

                ws.cell(row=current_row, column=5, value=tr["month2_unit"]).font = font_data
                ws.cell(row=current_row, column=5).number_format = '#,##0'
                ws.cell(row=current_row, column=5).border = border_all

                ws.cell(row=current_row, column=6, value=tr["value"]).font = font_data
                ws.cell(row=current_row, column=6).number_format = '#,##0'
                ws.cell(row=current_row, column=6).border = border_all

                # Accumulate subgroup/grand totals
                subgroup_totals["total_regional"]["avg_unit"] += tr["avg_unit"]
                subgroup_totals["total_regional"]["month1_unit"] += tr["month1_unit"]
                subgroup_totals["total_regional"]["month2_unit"] += tr["month2_unit"]
                subgroup_totals["total_regional"]["month3_unit"] += tr["month3_unit"]
                subgroup_totals["total_regional"]["value"] += tr["value"]

                grand_totals["total_regional"]["avg_unit"] += tr["avg_unit"]
                grand_totals["total_regional"]["month1_unit"] += tr["month1_unit"]
                grand_totals["total_regional"]["month2_unit"] += tr["month2_unit"]
                grand_totals["total_regional"]["month3_unit"] += tr["month3_unit"]
                grand_totals["total_regional"]["value"] += tr["value"]

                # Area values
                for area_id_str, area_data in item["areas"].items():
                    area_id = int(area_id_str)
                    sc = area_start_cols[area_id]

                    ws.cell(row=current_row, column=sc, value=area_data["avg_unit"]).font = font_data
                    ws.cell(row=current_row, column=sc).number_format = '#,##0'
                    ws.cell(row=current_row, column=sc).border = border_all

                    ws.cell(row=current_row, column=sc+1, value=area_data["target_unit"]).font = font_data
                    ws.cell(row=current_row, column=sc+1).number_format = '#,##0'
                    ws.cell(row=current_row, column=sc+1).border = border_all

                    ws.cell(row=current_row, column=sc+2, value=area_data["month1_unit"]).font = font_data
                    ws.cell(row=current_row, column=sc+2).number_format = '#,##0'
                    ws.cell(row=current_row, column=sc+2).border = border_all

                    ws.cell(row=current_row, column=sc+3, value=area_data["month2_unit"]).font = font_data
                    ws.cell(row=current_row, column=sc+3).number_format = '#,##0'
                    ws.cell(row=current_row, column=sc+3).border = border_all

                    ws.cell(row=current_row, column=sc+4, value=area_data["month3_unit"]).font = font_data
                    ws.cell(row=current_row, column=sc+4).number_format = '#,##0'
                    ws.cell(row=current_row, column=sc+4).border = border_all

                    ws.cell(row=current_row, column=sc+5, value=area_data["value"]).font = font_data
                    ws.cell(row=current_row, column=sc+5).number_format = '#,##0'
                    ws.cell(row=current_row, column=sc+5).border = border_all

                    subgroup_totals["areas"][area_id]["avg_unit"] += area_data["avg_unit"]
                    subgroup_totals["areas"][area_id]["target_unit"] += area_data["target_unit"]
                    subgroup_totals["areas"][area_id]["month1_unit"] += area_data["month1_unit"]
                    subgroup_totals["areas"][area_id]["month2_unit"] += area_data["month2_unit"]
                    subgroup_totals["areas"][area_id]["month3_unit"] += area_data["month3_unit"]
                    subgroup_totals["areas"][area_id]["value"] += area_data["value"]

                    grand_totals["areas"][area_id]["avg_unit"] += area_data["avg_unit"]
                    grand_totals["areas"][area_id]["target_unit"] += area_data["target_unit"]
                    grand_totals["areas"][area_id]["month1_unit"] += area_data["month1_unit"]
                    grand_totals["areas"][area_id]["month2_unit"] += area_data["month2_unit"]
                    grand_totals["areas"][area_id]["month3_unit"] += area_data["month3_unit"]
                    grand_totals["areas"][area_id]["value"] += area_data["value"]

                current_row += 1

            # Write last subgroup total
            if current_subgroup_id is not None:
                write_subgroup_total(current_subgroup_label, subgroup_totals)

            # Write Grand Total Row (TOTAL REGIONAL)
            ws.cell(row=current_row, column=1, value="TOTAL REGIONAL").font = font_total
            ws.cell(row=current_row, column=1).alignment = align_left
            ws.cell(row=current_row, column=1).fill = fill_orange_light
            ws.cell(row=current_row, column=1).border = border_all

            reg = grand_totals["total_regional"]
            ws.cell(row=current_row, column=3, value=reg["avg_unit"]).font = font_total
            ws.cell(row=current_row, column=3).number_format = '#,##0'
            ws.cell(row=current_row, column=3).fill = fill_orange_light
            ws.cell(row=current_row, column=3).border = border_all

            ws.cell(row=current_row, column=4, value=reg["month1_unit"]).font = font_total
            ws.cell(row=current_row, column=4).number_format = '#,##0'
            ws.cell(row=current_row, column=4).fill = fill_orange_light
            ws.cell(row=current_row, column=4).border = border_all

            ws.cell(row=current_row, column=5, value=reg["month2_unit"]).font = font_total
            ws.cell(row=current_row, column=5).number_format = '#,##0'
            ws.cell(row=current_row, column=5).fill = fill_orange_light
            ws.cell(row=current_row, column=5).border = border_all

            ws.cell(row=current_row, column=6, value=reg["value"]).font = font_total
            ws.cell(row=current_row, column=6).number_format = '#,##0'
            ws.cell(row=current_row, column=6).fill = fill_orange_light
            ws.cell(row=current_row, column=6).border = border_all

            for area_id, area_tot in grand_totals["areas"].items():
                sc = area_start_cols[area_id]
                ws.cell(row=current_row, column=sc, value=area_tot["avg_unit"]).font = font_total
                ws.cell(row=current_row, column=sc).number_format = '#,##0'
                ws.cell(row=current_row, column=sc).fill = fill_orange_light
                ws.cell(row=current_row, column=sc).border = border_all

                ws.cell(row=current_row, column=sc+1, value=area_tot["target_unit"]).font = font_total
                ws.cell(row=current_row, column=sc+1).number_format = '#,##0'
                ws.cell(row=current_row, column=sc+1).fill = fill_orange_light
                ws.cell(row=current_row, column=sc+1).border = border_all

                ws.cell(row=current_row, column=sc+2, value=area_tot["month1_unit"]).font = font_total
                ws.cell(row=current_row, column=sc+2).number_format = '#,##0'
                ws.cell(row=current_row, column=sc+2).fill = fill_orange_light
                ws.cell(row=current_row, column=sc+2).border = border_all

                ws.cell(row=current_row, column=sc+3, value=area_tot["month2_unit"]).font = font_total
                ws.cell(row=current_row, column=sc+3).number_format = '#,##0'
                ws.cell(row=current_row, column=sc+3).fill = fill_orange_light
                ws.cell(row=current_row, column=sc+3).border = border_all

                ws.cell(row=current_row, column=sc+4, value=area_tot["month3_unit"]).font = font_total
                ws.cell(row=current_row, column=sc+4).number_format = '#,##0'
                ws.cell(row=current_row, column=sc+4).fill = fill_orange_light
                ws.cell(row=current_row, column=sc+4).border = border_all

                ws.cell(row=current_row, column=sc+5, value=area_tot["value"]).font = font_total
                ws.cell(row=current_row, column=sc+5).number_format = '#,##0'
                ws.cell(row=current_row, column=sc+5).fill = fill_orange_light
                ws.cell(row=current_row, column=sc+5).border = border_all

            # Set widths
            ws.column_dimensions["A"].width = 30
            ws.column_dimensions["B"].width = 3
            ws.column_dimensions["C"].width = 12
            ws.column_dimensions["D"].width = 12
            ws.column_dimensions["E"].width = 12
            ws.column_dimensions["F"].width = 16

            for col in ws.columns:
                col_letter = col[0].column_letter
                if col_letter not in ["A", "B", "C", "D", "E", "F"]:
                    ws.column_dimensions[col_letter].width = 12

            response = HttpResponse(content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            response["Content-Disposition"] = f"attachment; filename=Best_Estimates_{period}.xlsx"
            wb.save(response)
            return response

        except Exception as e:
            return HttpResponse(f"Error generating Excel: {str(e)}", status=500)

