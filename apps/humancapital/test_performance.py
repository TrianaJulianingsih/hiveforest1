# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Performance Unit Tests                              ║
# ║  Type: Test                                                ║
# ║  Purpose: Unit tests for Performance KPI sheets and flow   ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/test_performance.py               ║
# ║  Created: 2026-10-15 by Antigravity                        ║
# ║  Updates: Consolidated into apps.humancapital              ║
# ╚════════════════════════════════════════════════════════════╝
from decimal import Decimal
from io import BytesIO

from django.contrib.auth.models import Group, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from openpyxl import Workbook

from apps.base.models.permission_models import Role
from apps.humancapital.models import Employee
from apps.humancapital.models import EmployeeLevel
from apps.humancapital.models.performance_kpi_models import (
    CoreValue,
    CoreValueBehavior,
    KpiItem,
    KpiPeriod,
    KpiPerspective,
    KpiSheet,
    KpiTemplate,
    LevelWeight,
)
from apps.humancapital.services import performance_sheets_services as svc
from apps.humancapital.services.performance_excel_import_services import import_workbook

Status = KpiSheet.Status


def band_fields(key):
    return {f"{key}-band_{n}": f"band {n}" for n in (5, 4, 3, 2, 1)}


@override_settings(
    FORCE_PASSWORD_CHANGE_ENABLED=False,
    SECURE_SSL_REDIRECT=False,
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
)
class KpiTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Start from known settings (the test DB may hold migrated / seeded data).
        KpiSheet.objects.all().delete()
        KpiTemplate.objects.all().delete()
        KpiPeriod.objects.all().delete()
        KpiPerspective.objects.all().delete()
        CoreValue.objects.all().delete()
        cls.financial = KpiPerspective.objects.create(code="F", kpi_prefix="FI", name="Financial Perspective", sort_order=1)
        cls.customer = KpiPerspective.objects.create(code="C", kpi_prefix="CR", name="Customer Perspective", sort_order=2)
        cls.values = [
            CoreValue.objects.create(code=code, name=name, sort_order=no)
            for no, (code, name) in enumerate(
                [("S", "Synergize"), ("P", "Perseverance"), ("I", "Integrity"), ("C", "Creativity"), ("A", "Agile")],
                start=1,
            )
        ]
        cls.level = EmployeeLevel.objects.create(code="KTM", name="Kpi Test Manager", sort_rank=90)
        LevelWeight.objects.create(employee_level=cls.level, kpi_pct=80, value_pct=20)
        CoreValueBehavior.objects.create(core_value=cls.values[0], employee_level=cls.level, behavior="Shares knowledge")

        cls.employee = Employee.objects.create(code="KTE001", name="Kpi Tester Budi", employee_level=cls.level)
        cls.other = Employee.objects.create(code="KTE002", name="Kpi Tester Sari", employee_level=cls.level)
        cls.emp_user = User.objects.create_user("KTE001", password="x")
        cls.other_user = User.objects.create_user("KTE002", password="x")
        cls.hr_user = User.objects.create_user("kpi_test_hr", password="x")
        hcd_group, _ = Group.objects.get_or_create(name="HCD Admin")
        hcd_role, _ = Role.objects.get_or_create(
            code=svc.HR_ROLE_CODE,
            defaults={"name": "OI HCD Application Admin", "initial": "HCD Admin", "shortname": "HCD Admin"},
        )
        hcd_role.group.add(hcd_group)
        cls.hr_user.groups.add(hcd_group)

    def post_sheet(self, user, data, employee=None, year=2027):
        self.client.force_login(user)
        payload = {"year": year, **data}
        if employee is not None:
            payload["employee"] = employee.pk
        return self.client.post(reverse("performance:my_kpi"), payload)

    def sheet(self, year=2027):
        return KpiSheet.objects.get(employee=self.employee, year=year, deleted=False)


class CreateSheetTests(KpiTestCase):
    def test_blank_sheet_gets_core_values_and_level_weight(self):
        sheet = svc.create_sheet(self.employee, 2027)
        values = sheet.items.filter(item_type=KpiItem.ItemType.VALUE).order_by("sort_order")
        self.assertEqual(sheet.sheet_status, Status.DRAFT)
        self.assertEqual((sheet.kpi_pct, sheet.value_pct), (Decimal("80"), Decimal("20")))
        self.assertEqual(values.count(), 5)
        self.assertEqual(sum(v.weight for v in values), Decimal("100"))
        self.assertEqual(values[0].objective, "Shares knowledge")
        self.assertFalse(sheet.items.filter(item_type=KpiItem.ItemType.KPI).exists())

    def test_copy_keeps_targets_and_clears_scores(self):
        old = svc.create_sheet(self.employee, 2026)
        KpiItem.objects.create(
            sheet=old, item_type="kpi", perspective=self.financial, code="FI.001",
            indicator="Sales", weight=100, score=4, notes="done", **{f"band_{n}": str(n) for n in (5, 4, 3, 2, 1)},
        )
        old.items.filter(item_type="value").update(score=3)

        new = svc.create_sheet(self.employee, 2027, copy_from=svc.previous_sheet(self.employee, 2027))
        kpi = new.items.get(item_type="kpi")
        self.assertEqual(new.source, KpiSheet.Source.COPY)
        self.assertEqual((kpi.code, kpi.indicator, kpi.weight, kpi.band_5), ("FI.001", "Sales", Decimal("100.00"), "5"))
        self.assertIsNone(kpi.score)
        self.assertEqual(kpi.notes, "")
        self.assertFalse(new.items.filter(score__isnull=False).exists())

    def test_copy_uses_level_of_previous_sheet_when_master_has_none(self):
        no_level = Employee.objects.create(code="KTE003", name="Kpi Tester Tono")
        old = svc.create_sheet(no_level, 2026)
        old.header = {"level": "Kpi Test Mgr.", "company": "OTSUKA INDONESIA", "location": "Head Office"}
        old.save()
        new = svc.create_sheet(no_level, 2027, copy_from=old)
        first_value = new.items.filter(item_type="value").order_by("sort_order").first()
        self.assertEqual(first_value.objective, "Shares knowledge")
        self.assertEqual(new.header["company"], "OTSUKA INDONESIA")
        self.assertEqual(new.header["location"], "Head Office")

    def test_copy_all_from_previous_year(self):
        svc.create_sheet(self.employee, 2026)
        svc.create_sheet(self.other, 2026)
        svc.create_sheet(self.other, 2027)
        created, skipped = svc.copy_all_from_previous_year(2027)
        self.assertEqual((created, skipped), (1, 1))
        self.assertTrue(KpiSheet.objects.filter(employee=self.employee, year=2027).exists())

    def test_employee_creates_own_sheet_from_page(self):
        response = self.post_sheet(self.emp_user, {"action": "create", "source": "blank"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.sheet().source, KpiSheet.Source.MANUAL)


class WorkflowTests(KpiTestCase):
    def setUp(self):
        self.client.force_login(self.emp_user)
        self.post_sheet(self.emp_user, {"action": "create", "source": "blank"})

    def plan(self, weight_a="60", weight_b="40", action="save_plan", user=None):
        data = {
            "action": action,
            "plan_editor": "1",
            "row": ["new1", "new2"],
            "new1-perspective": self.financial.pk, "new1-objective": "Grow revenue",
            "new1-indicator": "Sales revenue", "new1-uom": "%", "new1-weight": weight_a, **band_fields("new1"),
            "new2-perspective": self.financial.pk, "new2-objective": "",
            "new2-indicator": "Operating profit", "new2-uom": "%", "new2-weight": weight_b, **band_fields("new2"),
        }
        return self.post_sheet(user or self.emp_user, data)

    def scores(self, action, score="4", user=None):
        data = {"action": action}
        for item in self.sheet().items.filter(deleted=False):
            data[f"{item.pk}-score"] = score
            data[f"{item.pk}-notes"] = "evidence"
        return self.post_sheet(user or self.emp_user, data)

    def test_full_flow(self):
        self.plan()
        sheet = self.sheet()
        kpis = list(sheet.items.filter(item_type="kpi", deleted=False).order_by("sort_order"))
        self.assertEqual([k.code for k in kpis], ["FI.001", "FI.002"])
        self.assertEqual(kpis[1].objective, "Grow revenue")  # blank = same as above

        self.plan(action="submit_plan")
        self.assertEqual(self.sheet().sheet_status, Status.WAITING)

        # The employee cannot approve their own targets; HR can.
        self.post_sheet(self.emp_user, {"action": "approve"})
        self.assertEqual(self.sheet().sheet_status, Status.WAITING)
        self.post_sheet(self.hr_user, {"action": "approve"}, employee=self.employee)
        self.assertEqual(self.sheet().sheet_status, Status.ACTIVE)

        # Submitting with empty scores is refused.
        self.post_sheet(self.emp_user, {"action": "submit_scores"})
        self.assertEqual(self.sheet().sheet_status, Status.ACTIVE)

        self.scores("submit_scores")
        sheet = self.sheet()
        self.assertEqual(sheet.sheet_status, Status.SUBMITTED)
        self.assertEqual(sheet.final_score, Decimal("4.0000"))
        self.assertEqual(sheet.rating, "ABOVE EXPECTATION (B+)")

        # Locked for the employee; HR reopens.
        self.scores("save_scores", score="1")
        self.assertEqual(self.sheet().final_score, Decimal("4.0000"))
        self.post_sheet(self.hr_user, {"action": "reopen", "note": "check FI.002"}, employee=self.employee)
        self.assertEqual(self.sheet().sheet_status, Status.ACTIVE)
        self.assertEqual(self.sheet().hr_note, "check FI.002")

    def test_submit_plan_requires_100_percent(self):
        self.plan(weight_a="50", weight_b="40", action="submit_plan")
        self.assertEqual(self.sheet().sheet_status, Status.DRAFT)

    def test_hr_returns_targets(self):
        self.plan(action="submit_plan")
        self.post_sheet(self.hr_user, {"action": "return", "note": "add a customer KPI"}, employee=self.employee)
        sheet = self.sheet()
        self.assertEqual(sheet.sheet_status, Status.DRAFT)
        self.assertEqual(sheet.hr_note, "add a customer KPI")

    def test_removed_rows_are_deleted(self):
        self.plan()
        keep = self.sheet().items.filter(item_type="kpi").order_by("sort_order").first()
        self.post_sheet(self.emp_user, {
            "action": "save_plan", "plan_editor": "1", "row": [str(keep.pk)],
            f"{keep.pk}-perspective": self.financial.pk, f"{keep.pk}-indicator": keep.indicator,
            f"{keep.pk}-weight": "100", **band_fields(str(keep.pk)),
        })
        self.assertEqual(self.sheet().items.filter(item_type="kpi", deleted=False).count(), 1)

    def test_disciplinary_penalty(self):
        self.plan(action="submit_plan")
        self.post_sheet(self.hr_user, {"action": "approve"}, employee=self.employee)
        self.scores("save_scores", score="4")
        self.post_sheet(self.hr_user, {"action": "set_disciplinary", "disciplinary_score": "3"}, employee=self.employee)
        # 4.00 - 3 × 5% = 3.85
        self.assertEqual(self.sheet().final_score, Decimal("3.8500"))

    def test_other_employee_cannot_open_or_change(self):
        self.client.force_login(self.other_user)
        url = f"{reverse('performance:my_kpi')}?year=2027&employee={self.employee.pk}"
        response = self.client.get(url)
        # Non-HR users always see their own sheet; the employee param is ignored.
        self.assertNotContains(response, "Kpi Tester Budi")
        response = self.client.get(reverse("performance:export_sheet", args=[self.sheet().pk]))
        self.assertEqual(response.status_code, 302)

    def test_pages_render(self):
        self.plan()
        for user in (self.emp_user, self.hr_user):
            self.client.force_login(user)
            self.assertEqual(self.client.get(f"{reverse('performance:my_kpi')}?year=2027&employee={self.employee.pk}").status_code, 200)
        self.client.force_login(self.hr_user)
        for name in ("team", "settings", "core_values"):
            self.assertEqual(self.client.get(reverse(f"performance:{name}")).status_code, 200, name)
        self.assertEqual(self.client.get(f"{reverse('performance:team')}?status=none").status_code, 200)
        response = self.client.get(reverse("performance:export_sheet", args=[self.sheet().pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIn("spreadsheetml", response["Content-Type"])

    def test_settings_pages_are_hr_only(self):
        self.client.force_login(self.emp_user)
        self.assertEqual(self.client.get(reverse("performance:settings")).status_code, 302)
        self.assertEqual(self.client.get(reverse("performance:team")).status_code, 302)


class ImportTests(KpiTestCase):
    def workbook(self, name="Kpi Tester Budi"):
        wb = Workbook()
        ws = wb.active
        ws.title = "Budi"
        cells = {
            "B2": "PERFORMANCE APPRAISAL 2031", "B3": "OTSUKA INDONESIA",
            "C4": name, "J4": "IT Head", "C5": "Head Office", "J5": "Sr. Manager",
            "C6": "IT Department", "J6": 2031,
            "B10": "FINANCIAL",
            "B11": "F", "C11": "Grow revenue", "E11": "FI.001", "F11": "Sales", "G11": "$", "H11": 0.5,
            "B12": None, "E12": "FI.002", "F12": "Profit", "G12": "$", "H12": 0.3,
            "B13": "CUSTOMER ",
            "B14": "C", "C14": "Serve customers", "E14": "CR.001", "F14": "Tickets", "G14": "%", "H14": 0.2,
            "B15": "INDIVIDUAL PERFORMANCE (80%)",
            "B16": "Synergize", "C16": "Excel behavior", "G16": "Level of Proficiency", "H16": 0.5,
            "B17": "Integrity", "C17": "Honest", "G17": "Level of Proficiency", "H17": 0.5,
            "B18": "SPICA CORE VALUE (20%)",
            "B20": "DISCIPLINARY ",
            "B21": "PD.1", "E21": "III.1.", "F21": "Based on ST/SP", "H21": 0.05,
            "B22": "Saran Pengembangan:",
        }
        for ref, value in cells.items():
            ws[ref] = value
        for row in (11, 12, 14):
            for col, text in zip("IJKLM", ("≥105%", "100-104%", "90-99%", "80-89%", "<80%")):
                ws[f"{col}{row}"] = text
        ws["I14"] = 1
        ws["I14"].number_format = "0%"
        buf = BytesIO()
        wb.save(buf)
        return SimpleUploadedFile("kpi.xlsx", buf.getvalue())

    def test_import_creates_active_sheet(self):
        result = import_workbook(self.workbook())
        self.assertTrue(result.ok, result.errors)
        sheet = KpiSheet.objects.get(employee=self.employee, year=2031)
        self.assertEqual(sheet.sheet_status, Status.ACTIVE)
        self.assertEqual(sheet.source, KpiSheet.Source.IMPORT)
        kpis = list(sheet.items.filter(item_type="kpi").order_by("sort_order"))
        self.assertEqual([k.code for k in kpis], ["FI.001", "FI.002", "CR.001"])
        self.assertEqual([k.perspective for k in kpis], [self.financial, self.financial, self.customer])
        self.assertEqual(kpis[1].objective, "Grow revenue")
        self.assertEqual(kpis[0].weight, Decimal("50.00"))
        self.assertEqual(kpis[2].band_5, "100%")
        values = list(sheet.items.filter(item_type="value").order_by("sort_order"))
        self.assertEqual([v.core_value for v in values], [self.values[0], self.values[2]])
        # Template behavior wins over the Excel; empty template entries are filled from it.
        self.assertEqual(values[0].objective, "Shares knowledge")
        self.assertEqual(values[1].objective, "Honest")
        self.assertTrue(
            CoreValueBehavior.objects.filter(core_value=self.values[2], employee_level=self.level, behavior="Honest").exists()
        )

    def test_reimport_needs_overwrite_once_scored(self):
        import_workbook(self.workbook())
        KpiItem.objects.filter(sheet__employee=self.employee).update(score=3)
        result = import_workbook(self.workbook())
        self.assertFalse(result.ok)
        result = import_workbook(self.workbook(), overwrite=True)
        self.assertTrue(result.ok, result.errors)
        self.assertFalse(KpiItem.objects.filter(sheet__employee=self.employee, deleted=False, score__isnull=False).exists())

    def test_unknown_name_is_reported(self):
        result = import_workbook(self.workbook(name="Nobody Here"))
        self.assertFalse(result.ok)
        self.assertIn("Nobody Here", result.errors[0])

    def test_import_for_chosen_employee(self):
        result = import_workbook(self.workbook(name="Nobody Here"), employee=self.other)
        self.assertTrue(result.ok, result.errors)
        self.assertTrue(KpiSheet.objects.filter(employee=self.other, year=2031).exists())


def make_org(cls):
    """boss → (vacant position) → employee and mate (colleagues under the same position)."""
    from datetime import date

    from apps.humancapital.models import Assignment
    from apps.humancapital.models.structure_models import Position

    boss_pos = Position.objects.create(code="KTP1", name="Kpi Test Director")
    vacant = Position.objects.create(code="KTP2", name="Kpi Test Manager (vacant)", parent=boss_pos)
    cls.emp_pos = Position.objects.create(code="KTP3", name="Kpi Test Staff", parent=vacant)
    mate_pos = Position.objects.create(code="KTP4", name="Kpi Test Analyst", parent=vacant)
    cls.boss = Employee.objects.create(code="KTB001", name="Kpi Tester Boss", employee_level=cls.level)
    cls.mate = Employee.objects.create(code="KTM001", name="Kpi Tester Mate", employee_level=cls.level)
    cls.boss_user = User.objects.create_user("KTB001", password="x")
    cls.mate_user = User.objects.create_user("KTM001", password="x")
    start = date(2020, 1, 1)
    # bulk_create: Assignment.save() needs a Person, which these test employees lack.
    Assignment.objects.bulk_create([
        Assignment(employee=cls.boss, position=boss_pos, effective=start),
        Assignment(employee=cls.employee, position=cls.emp_pos, effective=start),
        Assignment(employee=cls.mate, position=mate_pos, effective=start),
        # An ended assignment must not count.
        Assignment(employee=cls.other, position=vacant, effective=start, terminated=date(2021, 1, 1)),
    ])


def kpi_row(sheet=None, template=None, perspective=None, code="FI.001", weight=100):
    return KpiItem.objects.create(
        sheet=sheet, template=template, item_type="kpi", perspective=perspective, code=code,
        indicator=f"Indicator {code}", weight=weight, **{f"band_{n}": str(n) for n in (5, 4, 3, 2, 1)},
    )


class SuperiorTests(KpiTestCase):
    """boss → (vacant position) → employee: the boss is the employee's approver."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        make_org(cls)

    def setUp(self):
        self.post_sheet(self.emp_user, {"action": "create", "source": "blank"})
        sheet = self.sheet()
        KpiItem.objects.create(
            sheet=sheet, item_type="kpi", perspective=self.financial, code="FI.001", indicator="Sales",
            weight=100, **{f"band_{n}": str(n) for n in (5, 4, 3, 2, 1)},
        )

    def test_org_lookup_skips_vacant_and_ended(self):
        self.assertEqual(svc.superiors_of(self.employee), [self.boss])
        self.assertEqual(svc.direct_reports(self.boss), [self.employee, self.mate])
        self.assertEqual(svc.superiors_of(self.other), [])

    def test_superior_approves_submitted_targets(self):
        url = f"{reverse('performance:my_kpi')}?year=2027&employee={self.employee.pk}"
        # Draft: the boss can look but not approve yet.
        self.post_sheet(self.boss_user, {"action": "approve"}, employee=self.employee)
        self.assertEqual(self.sheet().sheet_status, Status.DRAFT)

        self.post_sheet(self.emp_user, {"action": "submit_plan"})
        self.assertEqual(self.sheet().sheet_status, Status.WAITING)

        self.client.force_login(self.boss_user)
        response = self.client.get(f"{reverse('performance:my_kpi')}?year=2027")
        self.assertContains(response, "waiting for your approval")
        response = self.client.get(url)
        self.assertContains(response, "Approve targets")

        self.post_sheet(self.boss_user, {"action": "approve"}, employee=self.employee)
        self.assertEqual(self.sheet().sheet_status, Status.ACTIVE)
        # Scores belong to the employee (and HR), not the superior.
        item = self.sheet().items.filter(deleted=False).first()
        self.post_sheet(self.boss_user, {"action": "save_scores", f"{item.pk}-score": "5"}, employee=self.employee)
        self.assertIsNone(KpiItem.objects.get(pk=item.pk).score)

    def test_superior_returns_targets(self):
        self.post_sheet(self.emp_user, {"action": "submit_plan"})
        self.post_sheet(self.boss_user, {"action": "return", "note": "add customer KPI"}, employee=self.employee)
        self.assertEqual(self.sheet().sheet_status, Status.DRAFT)
        self.assertEqual(self.sheet().hr_note, "add customer KPI")

    def test_non_superior_cannot_review(self):
        self.post_sheet(self.emp_user, {"action": "submit_plan"})
        self.post_sheet(self.other_user, {"action": "approve"}, employee=self.employee)
        self.assertEqual(self.sheet().sheet_status, Status.WAITING)


class PeriodTests(KpiTestCase):
    def test_closed_target_setting_blocks_employee_not_hr(self):
        from datetime import date, timedelta

        today = date.today()
        KpiPeriod.objects.create(year=2027, plan_start=today - timedelta(days=30), plan_end=today - timedelta(days=1))
        self.post_sheet(self.emp_user, {"action": "create", "source": "blank"})
        self.assertFalse(KpiSheet.objects.filter(employee=self.employee, year=2027).exists())

        self.post_sheet(self.hr_user, {"action": "create", "source": "blank"}, employee=self.employee)
        kpi_row(self.sheet(), perspective=self.financial)
        self.post_sheet(self.emp_user, {"action": "submit_plan"})
        self.assertEqual(self.sheet().sheet_status, Status.DRAFT)
        # The draft is now past its deadline.
        self.assertEqual(KpiSheet.objects.filter(svc.overdue_filter(2027)).count(), 1)
        self.client.force_login(self.hr_user)
        response = self.client.get(f"{reverse('performance:team')}?year=2027&status=overdue")
        self.assertContains(response, "Kpi Tester Budi")

    def test_closed_scoring_blocks_employee(self):
        from datetime import date, timedelta

        sheet = svc.create_sheet(self.employee, 2027)
        item = kpi_row(sheet, perspective=self.financial)
        svc.change_status(sheet, Status.ACTIVE)
        KpiPeriod.objects.create(year=2027, score_start=date.today() + timedelta(days=10))
        self.post_sheet(self.emp_user, {"action": "save_scores", f"{item.pk}-score": "4"})
        self.assertIsNone(KpiItem.objects.get(pk=item.pk).score)
        self.post_sheet(self.hr_user, {"action": "save_scores", f"{item.pk}-score": "4"}, employee=self.employee)
        self.assertEqual(KpiItem.objects.get(pk=item.pk).score, 4)

    def test_hr_saves_periods(self):
        self.client.force_login(self.hr_user)
        self.client.post(reverse("performance:settings"), {
            "action": "save_periods", "row": ["new"], "new-year": "2027",
            "new-plan_start": "2027-01-01", "new-plan_end": "2027-01-31", "new-score_start": "", "new-score_end": "",
        })
        period = KpiPeriod.objects.get(year=2027)
        self.assertEqual(str(period.plan_end), "2027-01-31")
        self.assertIsNone(period.score_start)


class TemplateTests(KpiTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        make_org(cls)

    def test_save_as_template_then_create_from_it(self):
        sheet = svc.create_sheet(self.employee, 2026)
        kpi_row(sheet, perspective=self.financial)
        self.post_sheet(self.hr_user, {"action": "save_template"}, employee=self.employee, year=2026)
        template = KpiTemplate.objects.get()
        self.assertEqual(list(template.positions.all()), [self.emp_pos])
        self.assertEqual(template.items.count(), 1)

        suggested, _others = svc.templates_for(self.employee)
        self.assertEqual(suggested, [template])
        self.post_sheet(self.mate_user, {"action": "create", "source": f"template:{template.pk}"})
        new = KpiSheet.objects.get(employee=self.mate, year=2027)
        self.assertEqual(new.source, KpiSheet.Source.TEMPLATE)
        self.assertEqual(new.items.get(item_type="kpi").indicator, "Indicator FI.001")
        self.assertEqual(new.items.filter(item_type="value").count(), 5)

    def test_template_editor_saves_rows(self):
        self.client.force_login(self.hr_user)
        response = self.client.post(reverse("performance:template_create"), {
            "name": "Staff IT", "active": "on", "positions": [self.emp_pos.pk], "employee_levels": [self.level.pk],
            "plan_editor": "1", "row": ["new1"], "new1-perspective": self.customer.pk,
            "new1-indicator": "Tickets solved", "new1-weight": "100", **band_fields("new1"),
        })
        template = KpiTemplate.objects.get(name="Staff IT")
        self.assertEqual(response["Location"], reverse("performance:template_edit", args=[template.pk]))
        self.assertEqual(template.items.get().code, "CR.001")
        self.assertEqual(self.client.get(reverse("performance:template_list")).status_code, 200)
        self.assertEqual(self.client.get(response["Location"]).status_code, 200)

    def test_create_page_offers_all_sources(self):
        svc.create_sheet(self.employee, 2026)
        mate_sheet = svc.create_sheet(self.mate, 2027)
        kpi_row(mate_sheet, perspective=self.financial)
        tpl = KpiTemplate.objects.create(name="Generic staff", status=1)
        self.client.force_login(self.emp_user)
        response = self.client.get(f"{reverse('performance:my_kpi')}?year=2027")
        for text in ("Copy from 2026", "Generic staff", "Kpi Tester Mate", "Start blank"):
            self.assertContains(response, text)
        self.assertContains(response, f"template:{tpl.pk}")

    def test_copy_from_colleague(self):
        mate_sheet = svc.create_sheet(self.mate, 2027)
        kpi_row(mate_sheet, perspective=self.financial, code="FI.009")
        self.assertEqual(svc.colleague_sheets(self.employee, 2027), [mate_sheet])
        self.post_sheet(self.emp_user, {"action": "create", "source": f"colleague:{mate_sheet.pk}"})
        self.assertEqual(self.sheet().items.get(item_type="kpi").code, "FI.009")

    def test_cannot_copy_from_non_colleague(self):
        stranger = svc.create_sheet(self.other, 2027)
        kpi_row(stranger, perspective=self.financial)
        self.post_sheet(self.emp_user, {"action": "create", "source": f"colleague:{stranger.pk}"})
        self.assertFalse(KpiSheet.objects.filter(employee=self.employee, year=2027).exists())


class CascadeAndComposeTests(KpiTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        make_org(cls)

    def test_superior_cascades_rows_once(self):
        boss_sheet = svc.create_sheet(self.boss, 2027)
        row = kpi_row(boss_sheet, perspective=self.financial, weight=40)
        data = {"action": "cascade", "cascade_item": [row.pk], "cascade_to": [self.employee.pk, self.mate.pk]}
        self.post_sheet(self.boss_user, data)
        self.post_sheet(self.boss_user, data)  # twice: no duplicates

        cascaded = KpiItem.objects.get(sheet__employee=self.employee, sheet__year=2027, item_type="kpi")
        self.assertEqual(cascaded.cascaded_from, row)
        self.assertIsNone(cascaded.weight)
        self.assertEqual(self.sheet().sheet_status, Status.DRAFT)
        self.assertTrue(KpiItem.objects.filter(sheet__employee=self.mate, cascaded_from=row).exists())

        # The badge shows on the subordinate's sheet; the boss sees the cascade panel.
        self.client.force_login(self.emp_user)
        self.assertContains(self.client.get(f"{reverse('performance:my_kpi')}?year=2027"), "Kpi Tester Boss")
        self.client.force_login(self.boss_user)
        self.assertContains(self.client.get(f"{reverse('performance:my_kpi')}?year=2027"), "Cascade KPI to team")

    def test_cascade_skips_submitted_sheets_and_strangers(self):
        boss_sheet = svc.create_sheet(self.boss, 2027)
        row = kpi_row(boss_sheet, perspective=self.financial)
        emp_sheet = svc.create_sheet(self.employee, 2027)
        svc.change_status(emp_sheet, Status.WAITING)
        self.post_sheet(self.boss_user, {
            "action": "cascade", "cascade_item": [row.pk], "cascade_to": [self.employee.pk, self.other.pk],
        })
        self.assertFalse(KpiItem.objects.filter(cascaded_from=row).exists())
        self.assertFalse(KpiSheet.objects.filter(employee=self.other, year=2027).exists())

    def test_superior_prepares_targets_employee_submits(self):
        self.post_sheet(self.boss_user, {"action": "create", "source": "blank"}, employee=self.employee)
        self.post_sheet(self.boss_user, {
            "action": "save_plan", "plan_editor": "1", "row": ["new1"], "new1-perspective": self.financial.pk,
            "new1-indicator": "Sales", "new1-weight": "100", **band_fields("new1"),
        }, employee=self.employee)
        self.assertEqual(self.sheet().items.filter(item_type="kpi").count(), 1)
        # Only the employee submits; then the boss approves.
        self.post_sheet(self.boss_user, {"action": "submit_plan"}, employee=self.employee)
        self.assertEqual(self.sheet().sheet_status, Status.DRAFT)
        self.post_sheet(self.emp_user, {"action": "submit_plan"})
        self.post_sheet(self.boss_user, {"action": "approve"}, employee=self.employee)
        self.assertEqual(self.sheet().sheet_status, Status.ACTIVE)
