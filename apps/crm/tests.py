from django.test import TestCase, override_settings
from django.urls import reverse
from django.contrib.auth import get_user_model
from apps.base.models.people_models import Person
from apps.crm.models.hcps_models import Doctor
from apps.crm.models.hospital_models import Hospital
from apps.sales.models.customer_models import Customer

User = get_user_model()

@override_settings(SYSTEM_LOG_SYNC=True)
class CRMModelTests(TestCase):
    def setUp(self):
        super().setUp()
        self.person = Person.objects.create(
            first_name="Jane",
            last_name="Doe",
            slug="jane-doe"
        )

    def test_doctor_creation(self):
        doctor = Doctor.objects.create(
            person=self.person,
            name="Dr. Jane Doe",
            license="LIC123",
            slug="dr-jane-doe"
        )
        self.assertEqual(doctor.name, "Dr. Jane Doe")
        self.assertEqual(doctor.license, "LIC123")
        self.assertTrue(doctor.code.startswith("Jane Doe-LIC123"))

    def test_hospital_creation_without_customer(self):
        hospital = Hospital.objects.create(
            name="Central Hospital",
            code="HOSP01",
            slug="central-hospital"
        )
        self.assertEqual(hospital.code, "HOSP01-Central Hospital")

    def test_hospital_creation_with_customer(self):
        customer = Customer.objects.create(
            name="Cust01",
            code="C01",
            slug="cust-01"
        )
        hospital = Hospital.objects.create(
            name="North Hospital",
            code="HOSP02",
            customer=customer,
            slug="north-hospital"
        )
        self.assertEqual(hospital.code, f"HOSP02-North Hospital-{customer.id}")

    def test_model_crud_logging(self):
        from apps.base.models.system_log_models import SystemLog, LogAction
        
        SystemLog.objects.all().delete()
        
        # Test Create
        hospital = Hospital.objects.create(
            name="Log Test Hospital",
            code="LHOSP01",
            slug="log-test-hospital"
        )
        self.assertTrue(SystemLog.objects.filter(action=LogAction.CREATE, object_type="Hospital").exists())
        
        # Test Update
        SystemLog.objects.all().delete()
        hospital.name = "Updated Log Test Hospital"
        hospital.save()
        self.assertTrue(SystemLog.objects.filter(action=LogAction.UPDATE, object_type="Hospital").exists())
        
        # Test Delete
        SystemLog.objects.all().delete()
        hospital.delete()
        self.assertTrue(SystemLog.objects.filter(action=LogAction.DELETE, object_type="Hospital").exists())


@override_settings(SYSTEM_LOG_SYNC=True)
class CRMViewTests(TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(username="crmuser", password="crmpassword")
        from apps.base.user_models import ForcePasswordStatus
        status = ForcePasswordStatus.objects.filter(user=self.user).first()
        if status:
            status.must_change_password = False
            status.save()

    def test_dashboard_views_redirect_when_not_logged_in(self):
        views = ['crm:dash_hospital', 'crm:dash_doctor', 'crm:dash_kamactivity']
        for view in views:
            response = self.client.get(reverse(view))
            self.assertEqual(response.status_code, 302) # Redirect to login page

    def test_dashboard_views_accessible_when_logged_in(self):
        from apps.base.models.system_log_models import SystemLog, LogAction
        self.client.force_login(self.user)
        views = ['crm:dash_hospital', 'crm:dash_doctor', 'crm:dash_kamactivity']
        for view in views:
            SystemLog.objects.all().delete()
            response = self.client.get(reverse(view))
            if response.status_code == 302:
                raise AssertionError(f"Redirected to {response.url}")
            self.assertEqual(response.status_code, 200)
            
            # Verify system log entry was created
            logs = SystemLog.objects.filter(action=LogAction.READ, module="CRM")
            self.assertEqual(logs.count(), 1)
            log = logs.first()
            self.assertEqual(log.status, "SUCCESS")




from unittest.mock import patch
from django.test import RequestFactory
from apps.crm.views import dashboard_views


class HospitalSalesChartFilterTests(TestCase):
    """Sales Growth / Sales Distribution filters are namespaced by the selected business."""

    def section(self, query):
        totals = {"value_by_year": {2023: 10, 2024: 20}, "value_by_quarter": {}}
        with patch.object(dashboard_views, "_merged_sales_year_quarter_totals", return_value=totals), \
                patch.object(dashboard_views, "_window_product_sums", return_value={}), \
                patch.object(dashboard_views, "_live_product_sums", return_value={}), \
                patch.object(dashboard_views, "_group_distribution_for_years", return_value=[]):
            return dashboard_views._hospital_business_growth_pie_section([1], "CIBG", "CIBG", RequestFactory().get("/", query))

    def test_field_names_follow_selected_business(self):
        section = self.section({})
        self.assertEqual(section["growth_field"], "growth_years_cibg")
        self.assertEqual(section["group_pie_field"], "group_pie_year_cibg")
        self.assertEqual(section["trend_field"], "trend_years_cibg")

    def test_filters_for_another_business_are_ignored(self):
        section = self.section({"growth_years_all": ["2023", "2024"], "group_pie_year_all": "2023"})
        self.assertEqual(section["selected_growth_years"], [])
        self.assertNotEqual(section["group_pie_year"], 2023)

    def test_filters_for_selected_business_apply(self):
        section = self.section({"growth_years_cibg": ["2023", "2024"], "group_pie_year_cibg": "2023"})
        self.assertEqual(section["growth_years"], [2023, 2024])
        self.assertEqual(section["group_pie_year"], 2023)

    def test_ajax_payload_sends_current_field_names(self):
        growth_pie = {"business": "CIBG", "business_label": "CIBG", "section": self.section({})}
        with patch.object(dashboard_views, "render_to_string", return_value=""):
            payload = dashboard_views._hospital_sales_ajax_payload(RequestFactory().get("/"), {}, growth_pie)["growth_pie"]
        self.assertEqual(payload["growth"]["field"], "growth_years_cibg")
        self.assertEqual(payload["group_pie"]["field"], "group_pie_year_cibg")
        self.assertEqual(payload["trend"]["field"], "trend_years_cibg")
