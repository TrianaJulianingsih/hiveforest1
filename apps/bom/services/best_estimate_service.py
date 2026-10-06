from datetime import datetime
from decimal import Decimal

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.bom.models import (
    BestEstimate,
    BestEstimateDetail,
    BestEstimateMonthlyTarget,
)
from apps.bom.models.best_estimate_models import BestEstimateStatus
from apps.bom.repositories.best_estimate_repository import (
    BestEstimateRepository,
)
from apps.bom.calculators.best_estimate_calculator import BestEstimateCalculator
from apps.bom.services.best_estimate_permission import BestEstimatePermission
from apps.sales.models import CycleTarget, SellingOut


class BestEstimateService:

    SALES_AVERAGE_MONTHS = Decimal("6")
    SELLING_OUT_DISTRIBUTOR_ID = 1

    @classmethod
    def build_period_columns(cls, period):
        current_period = cls.normalize_period(period)
        next_period = cls.shift_period(current_period, 1)
        following_period = cls.shift_period(current_period, 2)

        return {
            "month1_label": current_period.strftime("%b %Y"),
            "month2_label": next_period.strftime("%b %Y"),
            "month3_label": following_period.strftime("%b %Y"),
        }

    @classmethod
    def get_estimate_periods(cls, base_period):
        normalized_period = cls.normalize_period(base_period)
        return [
            normalized_period,
            cls.shift_period(normalized_period, 1),
            cls.shift_period(normalized_period, 2),
        ]

    @classmethod
    def build_performance_metrics(cls, *, avg_unit, avg_value, target_unit, target_value, be_unit, be_value):
        achievement_unit = BestEstimateCalculator.calculate_achievement(be_unit, target_unit)
        achievement_value = BestEstimateCalculator.calculate_achievement(be_value, target_value)
        growth_unit = BestEstimateCalculator.calculate_growth(be_unit, avg_unit)
        growth_value = BestEstimateCalculator.calculate_growth(be_value, avg_value)

        return {
            "achievement_unit": achievement_unit,
            "achievement_value": achievement_value,
            "growth_unit": growth_unit,
            "growth_value": growth_value,
        }

    @staticmethod
    def shift_period(period, months):
        month_index = (period.year * 12) + (period.month - 1) + months
        year, month_offset = divmod(month_index, 12)
        return period.replace(year=year, month=month_offset + 1, day=1)

    @classmethod
    def resolve_sales_scope_filters(cls, assignment):
        area = BestEstimateRepository.get_area_by_assignment(assignment)
        if area is not None:
            regency_ids = BestEstimateRepository.get_regency_ids_by_area(area)
            if regency_ids:
                return {"outlet__customer__regency_id__in": regency_ids}, None

        region = BestEstimateRepository.get_region_by_assignment(assignment)
        if region is not None:
            province_ids = BestEstimateRepository.get_province_ids_by_region(region)
            if province_ids:
                return {"outlet__customer__province_id__in": province_ids}, None

        return {}, "Mapping area/region belum tersedia; menampilkan data sales global terbaru."

    @classmethod
    def build_actual_metric_map(cls, *, products, period, assignment):
        product_ids = [product.id for product in products if product.id is not None]
        if not product_ids:
            return {}, None

        period_start = cls.normalize_period(period)
        sales_start = cls.shift_period(period_start, -6)
        scope_filters, scope_message = cls.resolve_sales_scope_filters(assignment)

        base_queryset = SellingOut.objects.filter(
            deleted=False,
            distributor_id=cls.SELLING_OUT_DISTRIBUTOR_ID,
            item__product_id__in=product_ids,
            invoice_date__gte=sales_start,
            invoice_date__lt=period_start,
        )
        scoped_queryset = base_queryset.filter(**scope_filters) if scope_filters else base_queryset

        global_rows = list(
            base_queryset.values("item__product_id").annotate(
                total_qty=Sum("qty"),
                total_hjpvalue=Sum("hjpvalue"),
            )
        )
        scoped_rows = list(
            scoped_queryset.values("item__product_id").annotate(
                total_qty=Sum("qty"),
            )
        )

        avg_hjp_map = {
            row["item__product_id"]: BestEstimateCalculator.round(
                BestEstimateCalculator.to_decimal(row.get("total_hjpvalue"))
                / BestEstimateCalculator.to_decimal(row.get("total_qty"))
            )
            if BestEstimateCalculator.to_decimal(row.get("total_qty")) != BestEstimateCalculator.ZERO
            else BestEstimateCalculator.ZERO
            for row in global_rows
        }

        avg_unit_map = {
            row["item__product_id"]: BestEstimateCalculator.round(
                BestEstimateCalculator.to_decimal(row.get("total_qty")) / cls.SALES_AVERAGE_MONTHS
            )
            for row in scoped_rows
        }

        metrics = {}
        for product_id in product_ids:
            avg_hjp = avg_hjp_map.get(product_id, BestEstimateCalculator.ZERO)
            avg_unit = avg_unit_map.get(product_id, BestEstimateCalculator.ZERO)
            metrics[product_id] = {
                "avg_hjp": avg_hjp,
                "avg_unit": avg_unit,
            }

        return metrics, scope_message if not scope_filters else None

    @classmethod
    def build_target_metric_map(cls, *, products, period, assignment=None):
        product_ids = [product.id for product in products if product.id is not None]
        if not product_ids:
            return {}, None

        period_start = cls.normalize_period(period)
        role_filter = {}
        if BestEstimateRepository.is_am_assignment(assignment):
            role_filter = {"am": assignment.position}
        elif BestEstimateRepository.is_rm_assignment(assignment):
            role_filter = {"rm": assignment.position}

        cycle_rows = list(
            CycleTarget.objects.filter(
                deleted=False,
                item_id__in=product_ids,
                year=period_start.year,
                month=period_start.month,
                **role_filter,
            )
            .values("item_id")
            .annotate(total_qty=Sum("qty"), total_value=Sum("value"))
            .order_by("item_id")
        )

        grouped_cycle_rows = {
            row["item_id"]: row
            for row in cycle_rows
        }

        metrics = {}

        for product_id in product_ids:
            cycle_row = grouped_cycle_rows.get(product_id)
            if cycle_row is None:
                continue

            target_unit = BestEstimateCalculator.round(
                BestEstimateCalculator.to_decimal(cycle_row.get("total_qty"))
            )

            metrics[product_id] = {
                "target_hjp": BestEstimateCalculator.ZERO,
                "target_unit": target_unit,
            }

        note = None
        if not metrics:
            note = "Target unit belum tersedia pada Cycle Target untuk periode ini."

        return metrics, note

    @classmethod
    def build_product_catalog_payload(cls, *, user, period, empty_state_message=None):
        """
        Payload katalog produk untuk AM yang belum punya header (pre-create view).
        Produk di-scope berdasarkan area assignment user.
        """
        assignment = BestEstimateRepository.get_user_assignment(user)
        if assignment is None:
            return None

        # Selalu tampilkan semua produk aktif — filter target/aktual dilakukan via CycleTarget/SellingOut
        products = list(BestEstimateRepository.get_products())
        actual_map, actual_note = cls.build_actual_metric_map(
            products=products,
            period=period,
            assignment=assignment,
        )
        target_map, target_note = cls.build_target_metric_map(
            products=products,
            period=period,
            assignment=assignment,
        )

        details = []
        total_avg_unit = BestEstimateCalculator.ZERO
        total_avg_value = BestEstimateCalculator.ZERO
        total_target_unit = BestEstimateCalculator.ZERO
        total_target_value = BestEstimateCalculator.ZERO

        for product in products:
            actual_metric = actual_map.get(product.id, {})
            target_metric = target_map.get(product.id, {})
            avg_hjp = BestEstimateCalculator.round(actual_metric.get("avg_hjp", 0))
            avg_unit = BestEstimateCalculator.round(actual_metric.get("avg_unit", 0))
            avg_value = BestEstimateCalculator.calculate_average_value(avg_hjp, avg_unit)
            target_unit = BestEstimateCalculator.round(target_metric.get("target_unit", 0))
            target_hjp = avg_hjp
            target_value = BestEstimateCalculator.calculate_target_value(target_hjp, target_unit)

            details.append({
                "id": None,
                "product_id": product.id,
                "product_subgroup_id": product.subgroup_id,
                "product_name": product.name,
                "product_code": product.code,
                "product_subgroup": product.subgroup.name if product.subgroup else "-",
                "avg_hjp": float(avg_hjp),
                "avg_unit": float(avg_unit),
                "avg_value": float(avg_value),
                "target_hjp": float(target_hjp),
                "target_unit": float(target_unit),
                "target_value": float(target_value),
                "be_month1_unit": 0.0,
                "be_month2_unit": 0.0,
                "be_month3_unit": 0.0,
                "be_value": 0.0,
                "achievement_unit": 0.0,
                "achievement_value": 0.0,
                "growth_unit": 0.0,
                "growth_value": 0.0,
                "achievement": 0.0,
                "growth": 0.0,
                "editable": False,
            })

            total_avg_unit += avg_unit
            total_avg_value += avg_value
            total_target_unit += target_unit
            total_target_value += target_value

        notes = [note for note in [empty_state_message, actual_note, target_note] if note]
        effective_empty_state = " ".join(dict.fromkeys(notes)) or None

        return {
            "period": period.strftime("%Y-%m"),
            "period_label": period.strftime("%B %Y"),
            "period_columns": cls.build_period_columns(period),
            "header": BestEstimateRepository.build_assignment_header_context(assignment, period),
            "header_options": [],
            "details": details,
            "summary": {
                "total_avg_unit": float(BestEstimateCalculator.round(total_avg_unit)),
                "total_avg_value": float(BestEstimateCalculator.round(total_avg_value)),
                "total_target_unit": float(BestEstimateCalculator.round(total_target_unit)),
                "total_target_value": float(BestEstimateCalculator.round(total_target_value)),
                "total_be_month1_unit": 0.0,
                "total_be_month2_unit": 0.0,
                "total_be_month3_unit": 0.0,
                "total_be_value": 0.0,
                "overall_achievement_unit": 0.0,
                "overall_achievement_value": 0.0,
                "overall_growth_unit": 0.0,
                "overall_growth_value": 0.0,
                "overall_achievement": 0.0,
                "overall_growth": 0.0,
            },
            "permissions": {
                **cls.build_worksheet_permissions(user=user, header=None),
                "can_view": True,
                "can_edit": False,
                "can_submit": False,
                "can_approve": False,
                "can_reject": False,
            },
            "empty_state": effective_empty_state,
        }

    @staticmethod
    def get_default_period():
        return timezone.localdate().replace(day=1)

    @classmethod
    def normalize_period(cls, period):
        if period is None or period == "":
            return cls.get_default_period()

        if hasattr(period, "day"):
            return period.replace(day=1)

        period_str = str(period)
        for fmt in ("%Y-%m", "%Y-%m-%d"):
            try:
                return datetime.strptime(period_str, fmt).date().replace(day=1)
            except ValueError:
                continue

        raise ValidationError("Format periode tidak valid.")

    @staticmethod
    def get_scoped_header(*, user, header_id):
        header = BestEstimateRepository.get_scoped_by_id(user, header_id)
        if header is None:
            raise PermissionDenied("Anda tidak memiliki akses ke Best Estimate ini.")

        return header

    @classmethod
    def generate_details(cls, header):
        """
        Generate seluruh Product (semua produk aktif) menjadi BestEstimateDetail untuk header.
        Semua produk ditampilkan; filter target/aktual dilakukan via CycleTarget/SellingOut.
        """
        products = BestEstimateRepository.get_products()

        details = [
            BestEstimateDetail(
                header=header,
                product=product,
            )
            for product in products
        ]

        BestEstimateDetail.objects.bulk_create(details, batch_size=500)

        return details

    @classmethod
    @transaction.atomic
    def create_best_estimate(
        cls,
        *,
        user,
        period,
    ):
        """
        Membuat Header Best Estimate beserta seluruh Detail (produk area).
        """

        period = cls.normalize_period(period)
        assignment = BestEstimateRepository.get_user_assignment(user)

        if assignment is None:
            raise ValidationError("Assignment user tidak ditemukan.")

        # Check if user is AM using title_id
        if assignment is None or assignment.title_id != BestEstimateRepository.AM_TITLE_ID:
            raise ValidationError("Hanya user dengan role Area Manager (title_id=2) yang dapat membuat Best Estimate.")

        region = BestEstimateRepository.get_region_by_assignment(assignment)
        if region is None:
            print(f"DEBUG create_best_estimate: Region not found for assignment {assignment.id}, trying fallback")
            # Fallback: try to get any region from the system
            from apps.sales.models.territory_models import SalesRegion
            region = SalesRegion.objects.filter(deleted=False).first()
            if region is None:
                raise ValidationError("Region tidak ditemukan berdasarkan assignment user dan tidak ada region fallback tersedia.")
            print(f"DEBUG create_best_estimate: Using fallback region {region.id}")

        area = BestEstimateRepository.get_area(region)
        if area is None:
            print(f"DEBUG create_best_estimate: Area not found for region {region.id}, trying fallback")
            # Fallback: try to get any area from the system
            from apps.sales.models.territory_models import SalesArea
            area = SalesArea.objects.filter(deleted=False).first()
            if area is None:
                raise ValidationError("Area tidak ditemukan berdasarkan region user dan tidak ada area fallback tersedia.")
            print(f"DEBUG create_best_estimate: Using fallback area {area.id}")

        existing_header = BestEstimateRepository.get_header_queryset().filter(
            period=period,
            am=assignment.employee,
        ).first()
        if existing_header is not None:
            raise ValidationError("Best Estimate untuk periode ini sudah tersedia.")

        rm_assignment = BestEstimateRepository.get_direct_manager_assignment(assignment)

        header = BestEstimate.objects.create(
            period=period,
            region_id=region.id,
            area=area,
            am=assignment.employee,
            rm=rm_assignment.employee if rm_assignment else None,
        )

        cls.generate_details(header)

        return header

    @classmethod
    def resolve_worksheet_header(cls, *, user, period=None, header_id=None, auto_create=False):
        normalized_period = cls.normalize_period(period)
        scoped_headers = BestEstimatePermission.get_scoped_queryset(user)
        scoped_queryset = scoped_headers.filter(period=normalized_period)

        print(f"DEBUG resolve_worksheet_header: user={user.username}, period={normalized_period}, header_id={header_id}")
        print(f"DEBUG resolve_worksheet_header: scoped_queryset count={scoped_queryset.count()}")

        if header_id:
            scoped_header = scoped_headers.filter(pk=header_id).first()
            if scoped_header is None:
                raise PermissionDenied("Header Best Estimate tidak ditemukan atau tidak dapat diakses.")

            if cls.normalize_period(scoped_header.period) == normalized_period:
                print(f"DEBUG resolve_worksheet_header: Returning requested header_id={header_id}")
                return scoped_header

        header = scoped_queryset.order_by("am__name", "id").first()
        if header is not None:
            print(f"DEBUG resolve_worksheet_header: Returning first header: id={header.id}, am_id={header.am_id}, am_name={header.am.name if header.am else 'N/A'}")
            return header

        # Auto-create untuk AM yang belum punya header di periode ini
        # Check assignment-based role using title_id
        assignment = BestEstimateRepository.get_user_assignment(user)
        is_am = assignment and assignment.title_id == BestEstimateRepository.AM_TITLE_ID
        can_create = BestEstimatePermission.can_create(user)
        
        print(f"DEBUG resolve_worksheet_header: auto_create={auto_create}, can_create={can_create}, is_am={is_am}")
        print(f"DEBUG resolve_worksheet_header: assignment.title_id={assignment.title_id if assignment else 'N/A'}")
        
        should_auto_create = (
            auto_create
            and can_create
            and is_am
        )
        if should_auto_create:
            print(f"DEBUG: Auto-creating BestEstimate for user {user.username}, period {normalized_period}")
            try:
                return cls.create_best_estimate(user=user, period=normalized_period)
            except Exception as e:
                print(f"DEBUG: Error auto-creating BestEstimate: {e}")
                raise

        print(f"DEBUG: No header found and auto-create not triggered for user {user.username}")
        return None

    @classmethod
    def get_monthly_target_map(cls, *, header, product_ids):
        if not product_ids:
            return {}

        periods = cls.get_estimate_periods(header.period)
        monthly_targets = BestEstimateMonthlyTarget.objects.filter(
            header=header,
            product_id__in=product_ids,
            period__in=periods,
            deleted=False,
        )

        target_map = {}
        for monthly_target in monthly_targets:
            target_map.setdefault(monthly_target.product_id, {})[monthly_target.period] = monthly_target.unit

        # Carry forward dari header lain milik AM yang sama untuk bulan yang belum terisi
        fallback_targets = BestEstimateMonthlyTarget.objects.filter(
            header__am=header.am,
            header__deleted=False,
            product_id__in=product_ids,
            period__in=periods,
            deleted=False,
        ).exclude(header=header).order_by(
            "product_id",
            "period",
            "-header__period",
            "-header_id",
            "-id",
        )

        for monthly_target in fallback_targets:
            product_period_targets = target_map.setdefault(monthly_target.product_id, {})
            current_value = product_period_targets.get(monthly_target.period)
            if (
                monthly_target.period not in product_period_targets
                or (
                    BestEstimateCalculator.to_decimal(current_value) == BestEstimateCalculator.ZERO
                    and BestEstimateCalculator.to_decimal(monthly_target.unit) != BestEstimateCalculator.ZERO
                )
            ):
                product_period_targets[monthly_target.period] = monthly_target.unit

        return target_map

    @classmethod
    def get_monthly_units(cls, *, header, product_id, monthly_target_map, fallback_values):
        periods = cls.get_estimate_periods(header.period)
        product_targets = monthly_target_map.get(product_id, {})
        resolved_values = []

        for index, period in enumerate(periods):
            fallback_value = fallback_values[index] if index < len(fallback_values) else 0
            resolved_values.append(
                BestEstimateCalculator.to_decimal(product_targets.get(period, fallback_value))
            )

        return resolved_values

    @classmethod
    def save_monthly_targets(cls, *, header, product_units_map):
        if not product_units_map:
            return

        periods = cls.get_estimate_periods(header.period)
        product_ids = list(product_units_map.keys())
        existing_targets = {
            (item.product_id, item.period): item
            for item in BestEstimateMonthlyTarget.objects.filter(
                header=header,
                product_id__in=product_ids,
                period__in=periods,
                deleted=False,
            )
        }

        to_create = []
        to_update = []
        for product_id, units in product_units_map.items():
            for index, period in enumerate(periods):
                unit = BestEstimateCalculator.to_decimal(units[index])
                monthly_target = existing_targets.get((product_id, period))
                if monthly_target is None:
                    to_create.append(
                        BestEstimateMonthlyTarget(
                            header=header,
                            product_id=product_id,
                            period=period,
                            unit=unit,
                        )
                    )
                    continue

                monthly_target.unit = unit
                to_update.append(monthly_target)

        if to_create:
            BestEstimateMonthlyTarget.objects.bulk_create(to_create, batch_size=500)

        if to_update:
            BestEstimateMonthlyTarget.objects.bulk_update(
                to_update,
                fields=["unit"],
                batch_size=500,
            )

    @staticmethod
    def build_worksheet_permissions(*, user, header=None):
        return {
            "can_create": BestEstimatePermission.can_create(user),
            "can_view": BestEstimatePermission.can_view_header(user, header) if header else False,
            "can_edit": BestEstimatePermission.can_edit_header(user, header) if header else False,
            "can_submit": BestEstimatePermission.can_submit_header(user, header) if header else False,
            "can_approve": BestEstimatePermission.can_approve_header(user, header) if header else False,
            "can_reject": False,
            "user_role": BestEstimatePermission.get_user_role(user),
        }

    @classmethod
    def build_worksheet_payload(cls, *, user, header, details_data=None):
        override_map = {}
        if details_data:
            for item in details_data:
                detail_id = item.get("id")
                if detail_id not in (None, ""):
                    override_map[int(detail_id)] = item

        details = list(BestEstimateRepository.get_details_by_header_id(header.id))
        permissions = cls.build_worksheet_permissions(user=user, header=header)

        assignment = BestEstimateRepository.get_assignment_by_employee(header.am)
        if assignment is None:
            assignment = BestEstimateRepository.get_user_assignment(user)

        products = [detail.product for detail in details if detail.product_id]
        monthly_target_map = cls.get_monthly_target_map(
            header=header,
            product_ids=[detail.product_id for detail in details if detail.product_id],
        )
        actual_map, _ = cls.build_actual_metric_map(
            products=products,
            period=header.period,
            assignment=assignment,
        )
        target_map, _ = cls.build_target_metric_map(
            products=products,
            period=header.period,
            assignment=assignment,
        )

        data_list = []
        total_avg_unit = BestEstimateCalculator.ZERO
        total_avg_value = BestEstimateCalculator.ZERO
        total_target_unit = BestEstimateCalculator.ZERO
        total_target_value = BestEstimateCalculator.ZERO
        total_be_month1_unit = BestEstimateCalculator.ZERO
        total_be_month2_unit = BestEstimateCalculator.ZERO
        total_be_month3_unit = BestEstimateCalculator.ZERO
        total_be_value = BestEstimateCalculator.ZERO

        for detail in details:
            override = override_map.get(detail.id, {})
            actual_metric = actual_map.get(detail.product_id, {})
            target_metric = target_map.get(detail.product_id, {})

            avg_hjp = BestEstimateCalculator.to_decimal(actual_metric.get("avg_hjp", detail.avg_hjp))
            avg_unit = BestEstimateCalculator.to_decimal(actual_metric.get("avg_unit", detail.avg_unit))
            avg_value = BestEstimateCalculator.calculate_average_value(avg_hjp, avg_unit)

            target_unit = BestEstimateCalculator.to_decimal(target_metric.get("target_unit", detail.target_unit))
            target_hjp = BestEstimateCalculator.round(avg_hjp)
            target_value = BestEstimateCalculator.calculate_target_value(target_hjp, target_unit)

            be_month1_unit, be_month2_unit, be_month3_unit = cls.get_monthly_units(
                header=header,
                product_id=detail.product_id,
                monthly_target_map=monthly_target_map,
                fallback_values=[
                    override.get("be_month1_unit", detail.be_month1_unit),
                    override.get("be_month2_unit", detail.be_month2_unit),
                    override.get("be_month3_unit", detail.be_month3_unit),
                ],
            )

            be_value = BestEstimateCalculator.calculate_be_value(target_hjp, be_month1_unit)
            performance = cls.build_performance_metrics(
                avg_unit=avg_unit,
                avg_value=avg_value,
                target_unit=target_unit,
                target_value=target_value,
                be_unit=be_month1_unit,
                be_value=be_value,
            )

            data_list.append({
                "id": detail.id,
                "product_id": detail.product.id if detail.product else None,
                "product_subgroup_id": detail.product.subgroup_id if detail.product else None,
                "product_name": detail.product.name if detail.product else "-",
                "product_code": detail.product.code if detail.product else "-",
                "product_subgroup": detail.product.subgroup.name if detail.product and detail.product.subgroup else "-",
                "avg_hjp": float(avg_hjp),
                "avg_unit": float(avg_unit),
                "avg_value": float(avg_value),
                "target_hjp": float(target_hjp),
                "target_unit": float(target_unit),
                "target_value": float(target_value),
                "be_month1_unit": float(be_month1_unit),
                "be_month2_unit": float(be_month2_unit),
                "be_month3_unit": float(be_month3_unit),
                "be_value": float(be_value),
                "achievement_unit": float(performance["achievement_unit"]),
                "achievement_value": float(performance["achievement_value"]),
                "growth_unit": float(performance["growth_unit"]),
                "growth_value": float(performance["growth_value"]),
                "achievement": float(performance["achievement_value"]),
                "growth": float(performance["growth_value"]),
                "editable": permissions["can_edit"],
            })

            total_avg_unit += avg_unit
            total_avg_value += avg_value
            total_target_unit += target_unit
            total_target_value += target_value
            total_be_month1_unit += be_month1_unit
            total_be_month2_unit += be_month2_unit
            total_be_month3_unit += be_month3_unit
            total_be_value += be_value

        summary = {
            "total_avg_unit": float(BestEstimateCalculator.round(total_avg_unit)),
            "total_avg_value": float(BestEstimateCalculator.round(total_avg_value)),
            "total_target_unit": float(BestEstimateCalculator.round(total_target_unit)),
            "total_target_value": float(BestEstimateCalculator.round(total_target_value)),
            "total_be_month1_unit": float(BestEstimateCalculator.round(total_be_month1_unit)),
            "total_be_month2_unit": float(BestEstimateCalculator.round(total_be_month2_unit)),
            "total_be_month3_unit": float(BestEstimateCalculator.round(total_be_month3_unit)),
            "total_be_value": float(BestEstimateCalculator.round(total_be_value)),
            "overall_achievement_unit": float(
                BestEstimateCalculator.calculate_achievement(total_be_month1_unit, total_target_unit)
            ),
            "overall_achievement_value": float(
                BestEstimateCalculator.calculate_achievement(total_be_value, total_target_value)
            ),
            "overall_growth_unit": float(
                BestEstimateCalculator.calculate_growth(total_be_month1_unit, total_avg_unit)
            ),
            "overall_growth_value": float(
                BestEstimateCalculator.calculate_growth(total_be_value, total_avg_value)
            ),
        }
        summary["overall_achievement"] = summary["overall_achievement_value"]
        summary["overall_growth"] = summary["overall_growth_value"]

        return {
            "header": BestEstimateRepository.build_header_context(header),
            "period": header.period.strftime("%Y-%m"),
            "period_label": header.period.strftime("%B %Y"),
            "period_columns": cls.build_period_columns(header.period),
            "details": data_list,
            "summary": summary,
            "permissions": permissions,
        }

    @classmethod
    def get_worksheet_payload(cls, *, user, period=None, header_id=None, auto_create=False):
        normalized_period = cls.normalize_period(period)
        empty_state_message = "Best Estimate untuk periode ini belum tersedia."
        try:
            header = cls.resolve_worksheet_header(
                user=user,
                period=normalized_period,
                header_id=header_id,
                auto_create=auto_create,
            )
        except ValidationError as exc:
            header = None
            if hasattr(exc, "messages") and exc.messages:
                empty_state_message = " ".join(str(message) for message in exc.messages)
            else:
                empty_state_message = str(exc)

        header_options_queryset = BestEstimatePermission.get_scoped_queryset(user).filter(period=normalized_period)
        header_options = [
            {
                "id": option.id,
                "label": f"{option.am.name if option.am else '-'} - {option.get_status_display()}",
            }
            for option in header_options_queryset.order_by("am__name", "id")
        ]

        if header is None:
            if BestEstimatePermission.can_create(user):
                catalog_payload = cls.build_product_catalog_payload(
                    user=user,
                    period=normalized_period,
                    empty_state_message=empty_state_message,
                )
                if catalog_payload is not None:
                    return catalog_payload

            return {
                "period": normalized_period.strftime("%Y-%m"),
                "period_label": normalized_period.strftime("%B %Y"),
                "header": None,
                "header_options": header_options,
                "details": [],
                "summary": None,
                "permissions": cls.build_worksheet_permissions(user=user, header=None),
                "empty_state": empty_state_message,
            }

        payload = cls.build_worksheet_payload(user=user, header=header)
        payload["period"] = normalized_period.strftime("%Y-%m")
        payload["period_label"] = normalized_period.strftime("%B %Y")
        payload["header_options"] = header_options
        payload["empty_state"] = None
        return payload

    @classmethod
    def preview_draft_details(cls, *, user, header_id, details_data):
        header = cls.get_scoped_header(user=user, header_id=header_id)
        if not BestEstimatePermission.can_edit_header(user, header):
            raise PermissionDenied("Anda tidak memiliki akses untuk menghitung Best Estimate ini.")

        return cls.build_worksheet_payload(user=user, header=header, details_data=details_data)

    @classmethod
    @transaction.atomic
    def save_draft_details(cls, header_id, details_data, user):
        """
        Menyimpan perubahan detail Best Estimate dalam transaksi atomic.
        AM hanya bisa save saat DRAFT.
        RM hanya bisa save saat REVIEW.
        """
        header = cls.get_scoped_header(user=user, header_id=header_id)
        if not BestEstimatePermission.can_edit_header(user, header):
            raise PermissionDenied("Anda tidak memiliki akses untuk mengubah Best Estimate ini.")

        details_map = {
            detail.id: detail
            for detail in BestEstimateDetail.objects.filter(header=header, deleted=False)
        }
        product_units_map = {}

        updated_details = []
        for item in details_data:
            raw_id = item.get("id")
            if raw_id in (None, ""):
                continue

            detail_id = int(raw_id)
            detail = details_map.get(detail_id)
            if not detail:
                continue

            avg_hjp = BestEstimateCalculator.to_decimal(item.get("avg_hjp", detail.avg_hjp))
            avg_unit = BestEstimateCalculator.to_decimal(item.get("avg_unit", detail.avg_unit))
            target_hjp = BestEstimateCalculator.to_decimal(item.get("target_hjp", detail.target_hjp))
            target_unit = BestEstimateCalculator.to_decimal(item.get("target_unit", detail.target_unit))
            be_month1_unit = BestEstimateCalculator.to_decimal(item.get("be_month1_unit", 0))
            be_month2_unit = BestEstimateCalculator.to_decimal(item.get("be_month2_unit", 0))
            be_month3_unit = BestEstimateCalculator.to_decimal(item.get("be_month3_unit", 0))

            if detail.product_id:
                product_units_map[detail.product_id] = [be_month1_unit, be_month2_unit, be_month3_unit]

            detail.avg_hjp = avg_hjp
            detail.avg_unit = avg_unit
            detail.avg_value = BestEstimateCalculator.calculate_average_value(avg_hjp, avg_unit)
            detail.target_hjp = target_hjp
            detail.target_unit = target_unit
            detail.be_month1_unit = be_month1_unit
            detail.be_month2_unit = be_month2_unit
            detail.be_month3_unit = be_month3_unit

            updated_details.append(detail)

        if updated_details:
            BestEstimateDetail.objects.bulk_update(
                updated_details,
                fields=[
                    "avg_hjp",
                    "avg_unit",
                    "avg_value",
                    "target_hjp",
                    "target_unit",
                    "be_month1_unit",
                    "be_month2_unit",
                    "be_month3_unit",
                ],
                batch_size=500,
            )

        cls.save_monthly_targets(
            header=header,
            product_units_map=product_units_map,
        )

        header.save(user=user)
        return header


    @classmethod
    def check_all_months_filled(cls, header):
        """
        Memeriksa apakah semua 3 bulan Est Month sudah diisi untuk semua produk.
        "Terisi" berarti:
        - Ada record BestEstimateMonthlyTarget untuk bulan tersebut (sudah pernah di-save), ATAU
        - BestEstimateDetail.be_month*_unit tidak null (dari save sebelumnya)
        Returns (is_complete: bool, message: str)
        """
        periods = cls.get_estimate_periods(header.period)

        monthly_targets = BestEstimateMonthlyTarget.objects.filter(
            header=header,
            period__in=periods,
            deleted=False,
        )

        # Bangun map produk -> set bulan yang sudah punya record di monthly target
        saved_months_map = {}
        for mt in monthly_targets:
            saved_months_map.setdefault(mt.product_id, set()).add(mt.period)

        # Ambil detail
        details = list(BestEstimateDetail.objects.filter(
            header=header,
            deleted=False,
            product__deleted=False,
            product__status=1,
        ))

        if not details:
            return False, "Belum ada produk dalam Best Estimate ini."

        incomplete_products = []
        for detail in details:
            if detail.product_id is None:
                continue

            saved_months = saved_months_map.get(detail.product_id, set())

            # Jika sudah ada semua 3 record di monthly target, dianggap lengkap
            if len(saved_months) >= 3:
                continue

            # Fallback: cek apakah detail memiliki setidaknya be_month1 yang sudah pernah diisi
            # (untuk backward compat sebelum monthly target backfill)
            has_detail_values = (
                detail.be_month1_unit is not None
                and detail.be_month2_unit is not None
                and detail.be_month3_unit is not None
            )
            if has_detail_values:
                continue

            incomplete_products.append(detail.product_id)

        if incomplete_products:
            return False, f"{len(incomplete_products)} produk belum memiliki input untuk semua 3 bulan Est Month."

        return True, ""


    @classmethod
    @transaction.atomic
    def submit_best_estimate(cls, header_id, user):
        """
        Kirim Best Estimate ke Review (oleh AM).
        Validasi semua Est Month harus sudah diisi.
        """
        header = cls.get_scoped_header(user=user, header_id=header_id)
        if not BestEstimatePermission.can_submit_header(user, header):
            raise PermissionDenied("Anda tidak memiliki akses untuk mengirim Best Estimate ini ke Review.")

        is_complete, message = cls.check_all_months_filled(header)
        if not is_complete:
            raise ValidationError(f"Tidak dapat kirim ke Review: {message}")

        header.status = BestEstimateStatus.REVIEW
        header.save(user=user)
        return header

    @classmethod
    @transaction.atomic
    def approve_best_estimate(cls, header_id, user):
        """
        Selesaikan Best Estimate (oleh RM). Status menjadi Selesai.
        """
        header = cls.get_scoped_header(user=user, header_id=header_id)
        if not BestEstimatePermission.can_approve_header(user, header):
            raise PermissionDenied("Anda tidak memiliki akses untuk menyelesaikan Best Estimate ini.")

        assignment = BestEstimateRepository.get_user_assignment(user)
        if assignment and assignment.employee:
            header.rm = assignment.employee

        header.status = BestEstimateStatus.SELESAI
        header.save(user=user)
        return header

    @classmethod
    @transaction.atomic
    def reject_best_estimate(cls, header_id, user):
        """
        Reject Best Estimate (oleh RM). Status kembali ke DRAFT agar AM bisa mengedit kembali.
        """
        header = cls.get_scoped_header(user=user, header_id=header_id)
        if not BestEstimatePermission.can_reject_header(user, header):
            raise PermissionDenied("Anda tidak memiliki akses untuk reject Best Estimate ini.")

        if header.status != BestEstimateStatus.REVIEW:
            raise ValidationError("Hanya Best Estimate dengan status REVIEW yang bisa di-reject.")

        header.status = BestEstimateStatus.DRAFT
        header.save(user=user)
        return header

    @classmethod
    def get_rm_dashboard_payload(cls, user, period=None):
        """
        Mengambil payload data lengkap untuk Dashboard Regional Manager (RM)
        secara side-by-side per SalesArea di dalam Region-nya.
        """
        normalized_period = cls.normalize_period(period)
        
        # Ambil assignment RM
        assignment = BestEstimateRepository.get_user_assignment(user)
        if assignment is None:
            if user.is_superuser:
                from apps.sales.models.territory_models import SalesRegion
                region = SalesRegion.objects.filter(deleted=False).first()
                rm_name = "Superuser"
                region_code = region.code if region else "-"
                region_name = region.name if region else "-"
            else:
                raise ValidationError("Assignment user tidak ditemukan.")
        else:
            region = BestEstimateRepository.get_region_by_assignment(assignment)
            rm_name = assignment.employee.name if assignment.employee else "-"
            region_code = region.code if region else "-"
            region_name = region.name if region else "-"

        if region is None:
            # Fallback 1: check if there are headers we can see and get region from them
            scoped_headers = BestEstimateRepository.get_scoped_headers(user)
            first_header = scoped_headers.first()
            if first_header and first_header.region_id:
                region = BestEstimateRepository.get_region_by_id(first_header.region_id)
                if region:
                    region_code = region.code
                    region_name = region.name

        if region is None:
            # Fallback 2: get first SalesRegion in the database
            from apps.sales.models.territory_models import SalesRegion
            region = SalesRegion.objects.filter(deleted=False).first()
            if region:
                region_code = region.code
                region_name = region.name

        if region is None:
            raise ValidationError("Region tidak ditemukan di sistem.")

        # Ambil semua AM assignments di bawah RM position ini
        rm_position = assignment.position if assignment else None
        if rm_position:
            am_assignments = list(BestEstimateRepository.get_assignment_queryset().filter(
                title_id=BestEstimateRepository.AM_TITLE_ID,
                position__parent=rm_position,
            ))
        else:
            am_assignments = list(BestEstimateRepository.get_assignment_queryset().filter(
                title_id=BestEstimateRepository.AM_TITLE_ID,
            ))

        if not am_assignments:
            am_assignments = list(BestEstimateRepository.get_assignment_queryset().filter(
                title_id=BestEstimateRepository.AM_TITLE_ID,
            ))

        if not am_assignments:
            return {
                "period": normalized_period.strftime("%Y-%m"),
                "period_label": normalized_period.strftime("%B %Y"),
                "region_info": {
                    "company_name": "PT Otsuka Indonesia",
                    "period_label": normalized_period.strftime("%B %Y"),
                    "rm_name": rm_name,
                    "region_name": region_name,
                    "region_code": region_code,
                    "areas": [],
                },
                "products": [],
                "areas": [],
                "grid": [],
                "period_columns": cls.build_period_columns(normalized_period),
                "all_approved": False,
            }

        am_employee_ids = [asg.employee_id for asg in am_assignments if asg.employee_id]

        # Ambil header BestEstimate untuk AM-AM tersebut pada periode ini
        headers = list(BestEstimate.objects.filter(
            period=normalized_period,
            am_id__in=am_employee_ids,
            deleted=False
        ).select_related('am', 'area'))
        header_map = {h.am_id: h for h in headers}

        # Bulk fetch details & monthly targets
        header_ids = [h.id for h in headers]
        details_list = []
        if header_ids:
            details_list = list(BestEstimateDetail.objects.filter(
                header_id__in=header_ids,
                deleted=False
            ).select_related('product'))

        details_map = {}
        for d in details_list:
            if d.product_id:
                details_map[(d.header_id, d.product_id)] = d

        periods = cls.get_estimate_periods(normalized_period)
        monthly_targets_list = []
        if header_ids:
            monthly_targets_list = list(BestEstimateMonthlyTarget.objects.filter(
                header_id__in=header_ids,
                period__in=periods,
                deleted=False
            ))

        mt_map = {}
        for mt in monthly_targets_list:
            mt_map[(mt.header_id, mt.product_id, mt.period)] = mt.unit

        # Ambil semua produk aktif
        products = list(BestEstimateRepository.get_products())
        product_ids = [p.id for p in products]

        # Bulk fetch SellingOut (actuals) untuk regency area AM-AM ini
        from apps.sales.models.territory_models import AreaRegency
        am_area_map = {}
        all_regency_ids = []
        for asg in am_assignments:
            h = header_map.get(asg.employee_id)
            area = h.area if h and h.area else BestEstimateRepository.get_area_by_assignment(asg)
            if area:
                am_area_map[asg.id] = area
                reg_ids = BestEstimateRepository.get_regency_ids_by_area(area)
                all_regency_ids.extend(reg_ids)

        avg_hjp_map = {}
        avg_unit_map = {}
        if all_regency_ids:
            sales_start = cls.shift_period(normalized_period, -6)
            
            # Scoped sales per regency
            scoped_sales_rows = list(
                SellingOut.objects.filter(
                    deleted=False,
                    distributor_id=cls.SELLING_OUT_DISTRIBUTOR_ID,
                    item__product_id__in=product_ids,
                    invoice_date__gte=sales_start,
                    invoice_date__lt=normalized_period,
                    outlet__customer__regency_id__in=all_regency_ids,
                )
                .values("item__product_id", "outlet__customer__regency_id")
                .annotate(total_qty=Sum("qty"))
            )

            # Global HJP
            global_sales_rows = list(
                SellingOut.objects.filter(
                    deleted=False,
                    distributor_id=cls.SELLING_OUT_DISTRIBUTOR_ID,
                    item__product_id__in=product_ids,
                    invoice_date__gte=sales_start,
                    invoice_date__lt=normalized_period,
                )
                .values("item__product_id")
                .annotate(total_qty=Sum("qty"), total_hjpvalue=Sum("hjpvalue"))
            )

            for row in global_sales_rows:
                p_id = row["item__product_id"]
                qty = BestEstimateCalculator.to_decimal(row["total_qty"])
                hjpval = BestEstimateCalculator.to_decimal(row["total_hjpvalue"])
                avg_hjp_map[p_id] = BestEstimateCalculator.round(hjpval / qty) if qty != 0 else BestEstimateCalculator.ZERO

            regency_to_asg_ids = {}
            for asg_id, area in am_area_map.items():
                reg_ids = BestEstimateRepository.get_regency_ids_by_area(area)
                for r_id in reg_ids:
                    regency_to_asg_ids.setdefault(r_id, []).append(asg_id)

            asg_product_qty = {}
            for row in scoped_sales_rows:
                reg_id = row["outlet__customer__regency_id"]
                p_id = row["item__product_id"]
                qty = BestEstimateCalculator.to_decimal(row["total_qty"])
                
                asg_ids = regency_to_asg_ids.get(reg_id, [])
                for asg_id in asg_ids:
                    asg_product_qty.setdefault(asg_id, {}).setdefault(p_id, BestEstimateCalculator.ZERO)
                    asg_product_qty[asg_id][p_id] += qty

            for asg_id, p_qtys in asg_product_qty.items():
                for p_id, qty in p_qtys.items():
                    avg_unit_map.setdefault(asg_id, {})[p_id] = BestEstimateCalculator.round(qty / cls.SALES_AVERAGE_MONTHS)

        # Bulk fetch CycleTargets per AM position
        am_position_ids = [asg.position_id for asg in am_assignments if asg.position_id]
        from apps.sales.models import CycleTarget
        cycle_rows = list(
            CycleTarget.objects.filter(
                deleted=False,
                year=normalized_period.year,
                month=normalized_period.month,
                item_id__in=product_ids,
                am_id__in=am_position_ids,
            )
            .values("item_id", "am_id", "qty")
        )

        target_unit_map = {}
        for row in cycle_rows:
            pos_id = row["am_id"]
            p_id = row["item_id"]
            qty = BestEstimateCalculator.to_decimal(row.get("qty", 0))
            target_unit_map.setdefault(pos_id, {}).setdefault(p_id, BestEstimateCalculator.ZERO)
            target_unit_map[pos_id][p_id] += qty

        # Bangun grid data
        grid_data = []
        for p in products:
            p_id = p.id
            avg_hjp = avg_hjp_map.get(p_id, BestEstimateCalculator.ZERO)
            target_hjp = avg_hjp

            product_row = {
                "product_id": p_id,
                "product_name": p.name,
                "product_code": p.code,
                "subgroup_id": p.subgroup_id,
                "subgroup_name": p.subgroup.name if p.subgroup else "Uncategorized",
                "areas": {},
                "total_regional": {
                    "avg_unit": 0.0,
                    "target_unit": 0.0,
                    "month1_unit": 0.0,
                    "month2_unit": 0.0,
                    "month3_unit": 0.0,
                    "value": 0.0,
                }
            }

            for asg in am_assignments:
                h = header_map.get(asg.employee_id)
                avg_unit = avg_unit_map.get(asg.id, {}).get(p_id, BestEstimateCalculator.ZERO)
                target_unit = target_unit_map.get(asg.position_id, {}).get(p_id, BestEstimateCalculator.ZERO)

                month1_unit = BestEstimateCalculator.ZERO
                month2_unit = BestEstimateCalculator.ZERO
                month3_unit = BestEstimateCalculator.ZERO
                detail_id = None

                if h:
                    detail = details_map.get((h.id, p_id))
                    if detail:
                        detail_id = detail.id
                        month1_unit = BestEstimateCalculator.to_decimal(detail.be_month1_unit)
                        month2_unit = BestEstimateCalculator.to_decimal(detail.be_month2_unit)
                        month3_unit = BestEstimateCalculator.to_decimal(detail.be_month3_unit)
                    else:
                        month1_unit = BestEstimateCalculator.to_decimal(mt_map.get((h.id, p_id, periods[0]), 0))
                        month2_unit = BestEstimateCalculator.to_decimal(mt_map.get((h.id, p_id, periods[1]), 0))
                        month3_unit = BestEstimateCalculator.to_decimal(mt_map.get((h.id, p_id, periods[2]), 0))

                val = BestEstimateCalculator.calculate_be_value(target_hjp, month1_unit)

                block_id_str = str(asg.id)
                product_row["areas"][block_id_str] = {
                    "detail_id": detail_id,
                    "avg_unit": float(avg_unit),
                    "target_unit": float(target_unit),
                    "month1_unit": float(month1_unit),
                    "month2_unit": float(month2_unit),
                    "month3_unit": float(month3_unit),
                    "value": float(val),
                    "editable": h.status == BestEstimateStatus.REVIEW if h else False,
                }

                product_row["total_regional"]["avg_unit"] += float(avg_unit)
                product_row["total_regional"]["target_unit"] += float(target_unit)
                product_row["total_regional"]["month1_unit"] += float(month1_unit)
                product_row["total_regional"]["month2_unit"] += float(month2_unit)
                product_row["total_regional"]["month3_unit"] += float(month3_unit)
                product_row["total_regional"]["value"] += float(val)

            grid_data.append(product_row)

        area_list = []
        for asg in am_assignments:
            h = header_map.get(asg.employee_id)
            block_name = asg.position.name if asg.position else (asg.employee.name if asg.employee else f"AM {asg.id}")
            area_list.append({
                "id": asg.id,
                "name": block_name,
                "am_name": asg.employee.name if asg.employee else "-",
                "header_id": h.id if h else None,
                "status": h.status if h else "not_created",
                "status_label": h.get_status_display() if h else "Not Created",
            })

        region_info = {
            "company_name": "PT Otsuka Indonesia",
            "period_label": normalized_period.strftime("%B %Y"),
            "rm_name": rm_name,
            "region_name": region_name,
            "region_code": region_code,
            "areas": [a["name"] for a in area_list],
        }

        all_approved = len(headers) > 0 and len(headers) == len(am_assignments) and all(h.status == BestEstimateStatus.SELESAI for h in headers)

        return {
            "period": normalized_period.strftime("%Y-%m"),
            "period_label": normalized_period.strftime("%B %Y"),
            "region_info": region_info,
            "areas": area_list,
            "grid": grid_data,
            "period_columns": cls.build_period_columns(normalized_period),
            "all_approved": all_approved,
        }
