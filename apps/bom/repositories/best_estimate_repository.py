from functools import lru_cache
from types import SimpleNamespace

from apps.humancapital.models import Assignment, Employee
from django.db import connection

from apps.sales.models.product_models import Product

from apps.sales.models.territory_models import (
    AreaRegency,
    RegionProvince,
    SalesArea,
)


class BestEstimateRepository:
    AM_TITLE_ID = 2
    RM_TITLE_ID = 3
    HO_SITE_ID = 1

    @staticmethod
    @lru_cache(maxsize=1)
    def get_salesregion_columns():
        with connection.cursor() as cursor:
            description = connection.introspection.get_table_description(
                cursor,
                "sales_salesregion",
            )

        return {column.name for column in description}

    @staticmethod
    def _build_region_stub(row):
        if row is None:
            return None

        return SimpleNamespace(
            id=row[0],
            name=row[1],
            description=row[2],
            code=row[3],
            initial=row[4],
            shortname=row[5],
            business_id=row[6],
            position_id=row[7],
        )

    @classmethod
    def _fetch_region_stub(cls, where_sql, params):
        query = f"""
            SELECT id, name, description, code, initial, shortname, business_id, position_id
            FROM sales_salesregion
            WHERE deleted = FALSE AND {where_sql}
            ORDER BY name, id
            LIMIT 1
        """
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            row = cursor.fetchone()

        return cls._build_region_stub(row)

    @staticmethod
    def get_assignment_queryset():
        return Assignment.objects.select_related(
            "employee",
            "employee__person",
            "position",
            "title",
            "position__parent",
            "position__organization",
        ).filter(
            terminated__isnull=True,
            deleted=False,
        )

    @staticmethod
    def get_user_assignment(user):
        """
        Mengambil assignment aktif user login.
        """

        employee = BestEstimateRepository.get_user_employee(user)
        if employee is None:
            return None

        return (
            BestEstimateRepository.get_assignment_queryset()
            .filter(
                employee=employee,
            )
            .order_by("-effective", "-id")
            .first()
        )

    @staticmethod
    def get_user_employee(user):
        if user is None:
            return None

        person = getattr(getattr(user, "userprofile", None), "person", None)
        if person is None:
            return None

        return Employee.objects.filter(person=person, deleted=False).first()

    @staticmethod
    def get_assignment_by_employee(employee):
        if employee is None:
            return None

        return (
            BestEstimateRepository.get_assignment_queryset()
            .filter(employee=employee)
            .order_by("-effective", "-id")
            .first()
        )

    @staticmethod
    def get_assignment_by_position(position):
        if position is None:
            return None

        return (
            BestEstimateRepository.get_assignment_queryset()
            .filter(position=position)
            .order_by("-effective", "-id")
            .first()
        )

    @classmethod
    def get_direct_manager_assignment(cls, assignment):
        """
        Mencari atasan langsung berdasarkan parent position user login.
        """

        if assignment is None or assignment.position is None:
            return None

        return cls.get_assignment_by_position(assignment.position.parent)

    @classmethod
    def get_rm_assignment_by_region(cls, region):
        if region is None:
            return None

        for assignment in cls.get_assignment_queryset().filter(title_id=cls.RM_TITLE_ID).order_by("-effective", "-id"):
            assignment_region = cls.get_region_by_assignment(assignment)
            if assignment_region and assignment_region.id == region.id:
                return assignment

        return None

    @classmethod
    def get_am_employee_ids_under_rm(cls, rm_assignment):
        """
        Get all AM employee IDs that are under this RM's position hierarchy.
        This finds AMs whose position parent is the RM's position.
        """
        if rm_assignment is None or rm_assignment.position is None:
            return []

        rm_position = rm_assignment.position
        
        try:
            # Find AM assignments where the position's parent is the RM's position
            am_assignments = cls.get_assignment_queryset().filter(
                title_id=cls.AM_TITLE_ID,
                position__parent=rm_position,
            )
            
            employee_ids = list(am_assignments.values_list("employee_id", flat=True))
            return employee_ids
        except Exception as e:
            # Log error dan return empty list untuk fallback
            print(f"Error getting AM employee IDs under RM: {e}")
            return []

    @classmethod
    def is_am_assignment(cls, assignment):
        if assignment is None:
            return False
        # Check by title_id first
        if assignment.title_id == cls.AM_TITLE_ID:
            return True
        # Fallback: check by title name
        if assignment.title and hasattr(assignment.title, 'name'):
            title_name = assignment.title.name.lower()
            return 'area manager' in title_name or 'am' in title_name
        return False

    @classmethod
    def is_rm_assignment(cls, assignment):
        if assignment is None:
            return False
        # Check by title_id first
        if assignment.title_id == cls.RM_TITLE_ID:
            return True
        # Fallback: check by title name
        if assignment.title and hasattr(assignment.title, 'name'):
            title_name = assignment.title.name.lower()
            return 'regional manager' in title_name or 'rm' in title_name
        return False

    @classmethod
    def is_ho_assignment(cls, assignment):
        return assignment is not None and getattr(assignment, "site_id", None) == cls.HO_SITE_ID

    @classmethod
    def get_assignment_role(cls, assignment):
        if assignment is None:
            return None
        
        if cls.is_ho_assignment(assignment):
            return "ho"

        # Use title_id for role detection
        if assignment.title_id == cls.RM_TITLE_ID:
            return "rm"

        if assignment.title_id == cls.AM_TITLE_ID:
            return "am"
        
        return None

    @staticmethod
    def get_region_by_assignment(assignment):
        if assignment is None or assignment.position is None:
            return None

        columns = BestEstimateRepository.get_salesregion_columns()
        current_position = assignment.position

        # Traverse up parent positions if the current position is not directly mapped to a region
        while current_position is not None:
            if "position_id" in columns:
                region = BestEstimateRepository._fetch_region_stub(
                    "position_id = %s",
                    [current_position.id],
                )
                if region:
                    return region
            current_position = current_position.parent

        organization = assignment.position.organization
        if organization is None:
            return None

        if "organization_id" in columns:
            region = BestEstimateRepository._fetch_region_stub(
                "organization_id = %s",
                [organization.id],
            )
            if region:
                return region

        if "business_id" in columns:
            region = BestEstimateRepository._fetch_region_stub(
                "business_id = %s",
                [organization.id],
            )
            if region:
                return region

        return None

    @classmethod
    def get_region_by_id(cls, region_id):
        if not region_id:
            return None

        return cls._fetch_region_stub("id = %s", [region_id])

    @staticmethod
    def get_regionprovince_by_region(region):
        if region is None:
            return None

        return (
            RegionProvince.objects.select_related("province")
            .filter(region_id=region.id, deleted=False)
            .order_by("name", "id")
            .first()
        )

    @staticmethod
    def get_region(assignment):
        """
        Region berdasarkan Organization Position.
        """

        return BestEstimateRepository.get_region_by_assignment(assignment)

    @staticmethod
    def get_area(region):
        """
        Area pertama pada Region.
        """

        if region is None:
            return None

        return (
            SalesArea.objects.select_related("repoffice").filter(
                region_id=region.id,
                deleted=False,
            )
            .order_by("name", "id")
            .first()
        )

    @classmethod
    def get_area_by_assignment(cls, assignment):
        if assignment is None:
            return None

        region = cls.get_region_by_assignment(assignment)
        if region is None:
            return None

        from apps.sales.models.territory_models import SalesArea
        areas = list(SalesArea.objects.select_related("repoffice").filter(
            region_id=region.id,
            deleted=False,
        ))
        if not areas:
            return None

        pos_name_lower = assignment.position.name.lower() if assignment.position else ""

        # 1. Match by repoffice name (e.g. "Medan" in "Area Manager STF Medan 1")
        for area in areas:
            if area.repoffice and area.repoffice.name.lower() in pos_name_lower:
                return area

        # 2. Match by area name/initial/code
        for area in areas:
            if area.name.lower() in pos_name_lower or (area.initial and area.initial.lower() in pos_name_lower):
                return area

        # Fallback to the first area
        return areas[0]

    @staticmethod
    def get_arearegency_by_area(area):
        if area is None:
            return None

        return (
            AreaRegency.objects.select_related("area", "regency")
            .filter(area=area, deleted=False)
            .order_by("name", "id")
            .first()
        )

    @staticmethod
    def get_regency_ids_by_area(area):
        if area is None:
            return []

        return list(
            AreaRegency.objects.filter(
                area=area,
                deleted=False,
            ).values_list("regency_id", flat=True)
        )

    @staticmethod
    def get_province_ids_by_region(region):
        if region is None:
            return []

        return list(
            RegionProvince.objects.filter(
                region_id=region.id,
                deleted=False,
            ).values_list("province_id", flat=True)
        )

    @staticmethod
    def get_rm_area_name(region):
        if region is None:
            return "-"

        return region.description or region.name or "-"

    @staticmethod
    def get_areas(region):
        """
        Semua Area pada Region.
        """

        if region is None:
            return SalesArea.objects.none()

        return SalesArea.objects.filter(
            region_id=region.id,
            deleted=False,
        ).order_by("name")

    @staticmethod
    def get_products():
        """
        Semua product aktif dari master product.
        Digunakan sebagai fallback bila tidak ada filter area.
        """
        return Product.objects.select_related(
            "subgroup",
            "subgroup__group",
        ).filter(
            status=1,
            deleted=False,
        ).order_by("subgroup_id", "subgroup__name", "name", "id")

    @classmethod
    def get_products_by_assignment(cls, assignment, period=None):
        """
        Mengambil produk yang sesuai dengan area user login,
        berdasarkan CycleTarget yang terdaftar untuk posisi user.

        Untuk AM: produk dari CycleTarget AM periode tersebut.
        Untuk RM: produk dari CycleTarget semua AM dalam region-nya.
        Jika tidak ada CycleTarget untuk periode ini, fallback ke semua produk aktif.
        """
        from apps.sales.models import CycleTarget

        if assignment is None:
            return cls.get_products()

        # Bangun filter berdasarkan role
        cycle_filter = {"deleted": False}

        if period is not None:
            from datetime import date as date_type
            if hasattr(period, "year"):
                cycle_filter["year"] = period.year
                cycle_filter["month"] = period.month

        if cls.is_am_assignment(assignment) and assignment.position:
            cycle_filter["am"] = assignment.position
        elif cls.is_rm_assignment(assignment) and assignment.position:
            # Ambil semua posisi AM dalam region RM ini
            cycle_filter["rm"] = assignment.position

        product_ids = list(
            CycleTarget.objects.filter(**cycle_filter)
            .values_list("item_id", flat=True)
            .distinct()
        )

        if not product_ids:
            # Fallback ke semua produk aktif jika tidak ada CycleTarget
            return cls.get_products()

        return Product.objects.select_related(
            "subgroup",
            "subgroup__group",
        ).filter(
            id__in=product_ids,
            status=1,
            deleted=False,
        ).order_by("subgroup_id", "subgroup__name", "name", "id")

    @classmethod
    def build_header_context(cls, header):
        rm_assignment = cls.get_assignment_by_employee(header.rm) if header.rm else None
        am_area = header.area
        branch_mapping = cls.get_arearegency_by_area(am_area)
        rm_region = cls.get_region_by_assignment(rm_assignment) if rm_assignment else cls.get_region_by_id(header.region_id)
        rm_regionprovince = cls.get_regionprovince_by_region(rm_region)

        branch_name = "-"
        if am_area and am_area.repoffice:
            branch_name = am_area.repoffice.name
        elif branch_mapping and branch_mapping.name:
            branch_name = branch_mapping.name
        elif am_area and am_area.name:
            branch_name = am_area.name

        return {
            "id": header.id,
            "period": header.period.strftime("%Y-%m"),
            "period_label": header.period.strftime("%B %Y"),
            "company_name": "PT Otsuka Indonesia",
            "am_name": header.am.name if header.am else "-",
            "branch_name": branch_name,
            "am_area": am_area.name if am_area else "-",
            "rm_name": header.rm.name if header.rm else "-",
            "region_name": rm_regionprovince.name if rm_regionprovince else (rm_region.name if rm_region else "-"),
            "rm_area": cls.get_rm_area_name(rm_region),
            "employee_code": header.am.code if header.am else "-",
            "status": header.status,
            "status_label": header.get_status_display(),
        }

    @classmethod
    def build_assignment_header_context(cls, assignment, period):
        region = cls.get_region_by_assignment(assignment)
        area = cls.get_area_by_assignment(assignment)
        rm_assignment = cls.get_direct_manager_assignment(assignment) or cls.get_rm_assignment_by_region(region)
        rm_regionprovince = cls.get_regionprovince_by_region(region)
        branch_mapping = cls.get_arearegency_by_area(area)

        branch_name = "-"
        if area and area.repoffice:
            branch_name = area.repoffice.name
        elif branch_mapping and branch_mapping.name:
            branch_name = branch_mapping.name
        elif area and area.name:
            branch_name = area.name

        am_area = "-"
        if area and area.name:
            am_area = area.name
        elif assignment and assignment.position and assignment.position.name:
            am_area = assignment.position.name

        return {
            "id": None,
            "period": period.strftime("%Y-%m"),
            "period_label": period.strftime("%B %Y"),
            "company_name": "PT Otsuka Indonesia",
            "am_name": assignment.employee.name if assignment and assignment.employee else "-",
            "branch_name": branch_name,
            "am_area": am_area,
            "rm_name": rm_assignment.employee.name if rm_assignment and rm_assignment.employee else "-",
            "region_name": rm_regionprovince.name if rm_regionprovince else (region.name if region else "-"),
            "rm_area": cls.get_rm_area_name(region),
            "employee_code": assignment.employee.code if assignment and assignment.employee else "-",
            "status": "draft",
            "status_label": "Draft",
        }

    @staticmethod
    def get_header_queryset():
        from apps.bom.models.best_estimate_models import BestEstimate

        return BestEstimate.objects.select_related(
            "area",
            "area__repoffice",
            "am",
            "am__person",
            "rm",
            "rm__person",
        ).filter(deleted=False)

    @classmethod
    def get_scoped_headers(cls, user):
        queryset = cls.get_header_queryset()

        if user.is_superuser:
            return queryset

        assignment = cls.get_user_assignment(user)
        role = cls.get_assignment_role(assignment)

        print(f"DEBUG get_scoped_headers: user={user.username}, role={role}, assignment.title_id={assignment.title_id if assignment else 'N/A'}")

        if role == "ho":
            return queryset

        if role == "rm":
            if assignment is None:
                print(f"DEBUG get_scoped_headers: RM {user.username} - no assignment, returning all headers")
                return queryset

            # RM should see headers for all AMs under their management
            # Get all AM positions under this RM's position
            am_employee_ids = cls.get_am_employee_ids_under_rm(assignment)
            print(f"DEBUG get_scoped_headers: RM {user.username}, am_employee_ids={am_employee_ids}")
            
            if am_employee_ids:
                scoped_qs = queryset.filter(am_id__in=am_employee_ids)
                print(f"DEBUG get_scoped_headers: RM {user.username} will see {scoped_qs.count()} headers via AM hierarchy")
                return scoped_qs
            
            # Fallback to region-based filtering if no AMs found
            region = cls.get_region_by_assignment(assignment)
            if region is None:
                print(f"DEBUG get_scoped_headers: RM {user.username} - no region found, returning all headers as fallback")
                return queryset

            region_qs = queryset.filter(region_id=region.id)
            print(f"DEBUG get_scoped_headers: RM {user.username} using region fallback, will see {region_qs.count()} headers")
            return region_qs

        if role != "am" or assignment is None or assignment.employee is None:
            print(f"DEBUG get_scoped_headers: user {user.username} - no access (role={role}, assignment={assignment})")
            return queryset.none()

        # AM sees only their own headers
        am_qs = queryset.filter(am_id=assignment.employee.id)
        print(f"DEBUG get_scoped_headers: AM {user.username} will see {am_qs.count()} headers")
        return am_qs

    @staticmethod
    def get_by_id(pk):
        """
        Mengambil BestEstimate berdasarkan ID dengan select_related.
        """
        return BestEstimateRepository.get_header_queryset().filter(pk=pk).first()

    @classmethod
    def get_scoped_by_id(cls, user, pk):
        return cls.get_scoped_headers(user).filter(pk=pk).first()

    @staticmethod
    def get_details_by_header_id(header_id):
        """
        Mengambil BestEstimateDetail berdasarkan Header ID dengan select_related product.
        """
        from apps.bom.models.best_estimate_models import BestEstimateDetail
        return (
            BestEstimateDetail.objects.select_related(
                "product",
                "product__subgroup",
                "product__subgroup__group",
            )
            .filter(
                header_id=header_id,
                deleted=False,
                product__deleted=False,
                product__status=1,
            )
            .order_by("product__subgroup_id", "product__subgroup__name", "product__name", "id")
        )
