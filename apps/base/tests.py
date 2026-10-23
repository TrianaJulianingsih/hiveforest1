import json
import time
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction, connection
from django.http import JsonResponse
from django.test import TestCase, override_settings
from django.test.client import RequestFactory
from django.urls import reverse

from apps.base.models.system_log_models import SystemLog, LogAction, LogStatus
from apps.base.services.system_log_service import SystemLogService, sanitize_payload
from apps.base.mixins import SystemLogMixin, SystemLogModelMixin
from apps.base.models.location_models import Island
from apps.base.utils.authentication_utils import get_client_ip, parse_user_agent

User = get_user_model()

# Dynamically inject SystemLogModelMixin to Island for testing CRUD hook triggers
if SystemLogModelMixin not in Island.__bases__:
    Island.__bases__ = (SystemLogModelMixin,) + Island.__bases__


@override_settings(SYSTEM_LOG_SYNC=True)
class SystemLogTests(TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(username="testuser", password="password123")
        self.client.force_login(self.user)

    def test_1_login_success(self):
        SystemLog.objects.all().delete()
        self.client.logout()
        # Post to the login URL (assuming default django URL name is 'login')
        self.client.post(reverse('login'), {'username': 'testuser', 'password': 'password123'})
        logs = SystemLog.objects.filter(action=LogAction.LOGIN, status=LogStatus.SUCCESS)
        self.assertTrue(logs.exists())
        self.assertEqual(logs.first().user.username, "testuser")

    def test_2_login_failure(self):
        SystemLog.objects.all().delete()
        # Fire the signal directly for robust test environment compatibility
        from django.contrib.auth.signals import user_login_failed
        user_login_failed.send(
            sender=self.__class__,
            credentials={'username': 'testuser'},
            request=RequestFactory().post('/login/')
        )
        logs = SystemLog.objects.filter(action=LogAction.LOGIN, status=LogStatus.ERROR)
        self.assertTrue(logs.exists())
        self.assertIn("testuser", logs.first().description)

    def test_3_create_data(self):
        SystemLog.objects.all().delete()
        island = Island.objects.create(name="Sumatra", slug="sumatra-test-crud")
        logs = SystemLog.objects.filter(action=LogAction.CREATE, object_type="Island")
        self.assertTrue(logs.exists())
        self.assertEqual(logs.first().object_id, str(island.pk))
        self.assertEqual(logs.first().new_data["name"], "Sumatra")

    def test_4_update_data_diff(self):
        island = Island.objects.create(name="Java", slug="java-test-crud")
        SystemLog.objects.all().delete()
        island.name = "West Java"
        island.save()
        logs = SystemLog.objects.filter(action=LogAction.UPDATE, object_type="Island")
        self.assertTrue(logs.exists())
        log = logs.first()
        changes = log.metadata.get("changes", {})
        self.assertIn("name", changes)
        self.assertEqual(changes["name"]["old"], "Java")
        self.assertEqual(changes["name"]["new"], "West Java")

    def test_5_delete_data(self):
        island = Island.objects.create(name="Bali", slug="bali-test-crud")
        SystemLog.objects.all().delete()
        island.delete()
        logs = SystemLog.objects.filter(action=LogAction.DELETE, object_type="Island")
        self.assertTrue(logs.exists())
        self.assertEqual(logs.first().old_data["name"], "Bali")

    def test_6_api_success(self):
        from apps.base.middleware import SystemLogMiddleware
        factory = RequestFactory()
        request = factory.post('/api/dummy/', data=json.dumps({"name": "Valid Data"}), content_type='application/json')
        request.user = self.user
        request.resolver_match = type('Match', (), {'view_name': 'dummy_api_view'})()

        SystemLog.objects.all().delete()

        def dummy_view(req):
            return JsonResponse({"status": "created"}, status=201)

        middleware = SystemLogMiddleware(dummy_view)
        response = middleware(request)

        logs = SystemLog.objects.filter(action=LogAction.API_REQUEST)
        self.assertTrue(logs.exists())
        log = logs.first()
        self.assertEqual(log.response_code, 201)
        self.assertEqual(log.status, LogStatus.SUCCESS)
        self.assertIn("Valid Data", log.new_data.get("name"))

    def test_7_api_error(self):
        from apps.base.middleware import SystemLogMiddleware
        factory = RequestFactory()
        request = factory.post('/api/dummy/', data=json.dumps({"name": ""}), content_type='application/json')
        request.user = self.user
        request.resolver_match = type('Match', (), {'view_name': 'dummy_api_view'})()

        SystemLog.objects.all().delete()

        def dummy_view(req):
            return JsonResponse({"error": "Name is required"}, status=400)

        middleware = SystemLogMiddleware(dummy_view)
        response = middleware(request)

        logs = SystemLog.objects.filter(action=LogAction.API_REQUEST, status=LogStatus.ERROR)
        self.assertTrue(logs.exists())
        log = logs.first()
        self.assertEqual(log.response_code, 400)
        self.assertIn("Name is required", log.error_message)

    def test_8_exception_logging(self):
        from apps.base.middleware import SystemLogMiddleware
        factory = RequestFactory()
        request = factory.get('/api/critical/')
        request.user = self.user
        request.resolver_match = type('Match', (), {'view_name': 'critical_api_view'})()

        SystemLog.objects.all().delete()

        middleware = SystemLogMiddleware(lambda req: exec('raise ValueError("Unhandled DB error")'))
        try:
            middleware(request)
        except ValueError:
            pass

        middleware.process_exception(request, ValueError("Unhandled DB error"))

        logs = SystemLog.objects.filter(action=LogAction.ERROR, status=LogStatus.ERROR)
        self.assertTrue(logs.exists())
        log = logs.first()
        self.assertEqual(log.error_message, "Unhandled DB error")
        self.assertIsNotNone(log.stack_trace)

    def test_9_anonymous_request(self):
        from apps.base.middleware import SystemLogMiddleware
        from django.contrib.auth.models import AnonymousUser
        factory = RequestFactory()
        request = factory.get('/api/public/')
        request.user = AnonymousUser()
        request.resolver_match = type('Match', (), {'view_name': 'public_api_view'})()

        SystemLog.objects.all().delete()

        def dummy_view(req):
            return JsonResponse({"status": "guest"})

        middleware = SystemLogMiddleware(dummy_view)
        middleware(request)

        logs = SystemLog.objects.filter(action=LogAction.API_REQUEST)
        self.assertTrue(logs.exists())
        self.assertIsNone(logs.first().user)

    def test_10_ip_address_detection(self):
        factory = RequestFactory()
        request = factory.get('/api/', HTTP_X_FORWARDED_FOR='198.51.100.42, 203.0.113.195')
        self.assertEqual(get_client_ip(request), '198.51.100.42')

    def test_11_user_agent_detection(self):
        user_agent = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_5 like Mac OS X) AppleWebKit/605.1.15 Version/16.5 Mobile/15E148 Safari/604.1"
        browser, os = parse_user_agent(user_agent)
        self.assertEqual(browser, "Safari")
        self.assertEqual(os, "iOS")

    def test_12_sensitive_data_masking(self):
        sensitive_data = {
            "password": "plain_password",
            "password_confirmation": "plain_password",
            "token": "bearer_token_xyz",
            "nested": {
                "secret_key": "mysecret",
                "normal_field": "visible_value"
            }
        }
        sanitized = sanitize_payload(sensitive_data)
        self.assertEqual(sanitized["password"], "******")
        self.assertEqual(sanitized["password_confirmation"], "******")
        self.assertEqual(sanitized["token"], "******")
        self.assertEqual(sanitized["nested"]["secret_key"], "******")
        self.assertEqual(sanitized["nested"]["normal_field"], "visible_value")

    def test_14_bulk_operation(self):
        SystemLog.objects.all().delete()
        SystemLogService.log_bulk(
            action=LogAction.BULK_UPDATE,
            model=Island,
            affected_count=250,
            module="Locations",
            feature="Island Management"
        )
        logs = SystemLog.objects.filter(action=LogAction.BULK_UPDATE)
        self.assertTrue(logs.exists())
        log = logs.first()
        self.assertEqual(log.object_type, "Island")
        self.assertEqual(log.metadata.get("affected_records"), 250)

    def test_15_no_recursive_logging(self):
        # Clear logs
        SystemLog.objects.all().delete()
        
        # Perform action that creates log
        SystemLogService.log(
            action=LogAction.SYSTEM,
            module="RecursiveTest",
            description="System log check"
        )
        self.assertEqual(SystemLog.objects.count(), 1)

    def test_17_admin_changelist_view_logged(self):
        from django.contrib.admin.sites import AdminSite
        from apps.base.admin_base import BaseModelAdmin
        
        site = AdminSite()
        model_admin = BaseModelAdmin(Island, site)
        
        factory = RequestFactory()
        request = factory.get('/admin/base/island/')
        request.user = self.user
        
        SystemLog.objects.all().delete()
        
        try:
            model_admin.changelist_view(request)
        except Exception:
            pass
            
        logs = SystemLog.objects.filter(action=LogAction.READ)
        self.assertTrue(logs.exists())
        self.assertEqual(logs.first().module, "Base")
        self.assertEqual(logs.first().feature, "Islands")

    def test_18_bom_model_crud_logged(self):
        from apps.bom.models.freight_models import FreightCost
        
        # Test CREATE
        SystemLog.objects.all().delete()
        freight = FreightCost.objects.create(name="Freight A", freight_type="Air")
        logs = SystemLog.objects.filter(action=LogAction.CREATE, object_type="FreightCost")
        self.assertTrue(logs.exists())
        self.assertEqual(logs.first().new_data["name"], "Freight A")
        
        # Test UPDATE
        SystemLog.objects.all().delete()
        freight.freight_type = "Sea"
        freight.save()
        logs = SystemLog.objects.filter(action=LogAction.UPDATE, object_type="FreightCost")
        self.assertTrue(logs.exists())
        self.assertIn("freight_type", logs.first().metadata["changes"])

    def test_19_cms_model_crud_logged(self):
        from apps.cms.models.app_managers_models import ApplicationList
        
        # Test CREATE
        SystemLog.objects.all().delete()
        app = ApplicationList.objects.create(name="Application A", code="APP-A", initial="A")
        logs = SystemLog.objects.filter(action=LogAction.CREATE, object_type="ApplicationList")
        self.assertTrue(logs.exists())
        self.assertEqual(logs.first().new_data["name"], "Application A")
        
        # Test UPDATE
        SystemLog.objects.all().delete()
        app.shortname = "App A"
        app.save()
        logs = SystemLog.objects.filter(action=LogAction.UPDATE, object_type="ApplicationList")
        self.assertTrue(logs.exists())
        self.assertIn("shortname", logs.first().metadata["changes"])



class SystemLogAsyncRollbackTests(TestCase):
    def test_13_and_16_transaction_rollback_safety(self):
        # Disable sync mode so background threading is used during atomic transaction execution
        settings.SYSTEM_LOG_SYNC = False
        SystemLog.objects.all().delete()

        try:
            with transaction.atomic():
                # Perform business logging inside atomic transaction
                SystemLogService.log(
                    action=LogAction.SYSTEM,
                    module="RollbackSafetyTest",
                    description="This entry should survive the rollback of the transaction block."
                )
                # Force failure/abort transaction
                raise RuntimeError("Abort business transaction")
        except RuntimeError:
            pass

        # Give background thread pool executor a fraction of a second to complete DB write
        time.sleep(0.5)

        # The log entry should exist despite transaction aborting
        logs = SystemLog.objects.filter(module="RollbackSafetyTest")
        self.assertTrue(logs.exists())
        self.assertEqual(logs.first().description, "This entry should survive the rollback of the transaction block.")


from django.core import mail
from apps.base.models import UserProfile
from apps.base.services.security_notification_service import (
    send_login_notification,
    send_password_change_notification,
    send_password_reset_request_notification,
    send_user_created_notification,
)
from apps.base.utils.geo_utils import is_private_ip, get_location_from_ip, format_timezone_aware_now


@override_settings(SYSTEM_LOG_SYNC=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SecurityNotificationTests(TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(
            username="securityuser",
            email="securityuser@example.com",
            first_name="Security",
            last_name="User",
            password="StrongPassword123!",
        )
        self.factory = RequestFactory()
        mail.outbox = []
        SystemLog.objects.all().delete()

    def test_geo_utils(self):
        self.assertTrue(is_private_ip("127.0.0.1"))
        self.assertTrue(is_private_ip("10.0.0.1"))
        self.assertTrue(is_private_ip("192.168.1.100"))
        self.assertEqual(get_location_from_ip("127.0.0.1"), "Internal Corporate Network")
        
        formatted_tz = format_timezone_aware_now()
        self.assertIn("UTC", formatted_tz)

    def test_login_notification_sent_and_logged(self):
        # Default language (id)
        mail.outbox = []
        request = self.factory.post("/login/", HTTP_USER_AGENT="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0", REMOTE_ADDR="127.0.0.1")
        success = send_login_notification(request, self.user)
        self.assertTrue(success)
        
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, ["securityuser@example.com"])
        self.assertIn("Pemberitahuan login", email.subject)
        self.assertIn("127.0.0.1", email.body)
        self.assertIn("Chrome", email.body)

        logs = SystemLog.objects.filter(module="AUTHENTICATION", feature="Login Notification")
        self.assertTrue(logs.exists())
        self.assertEqual(logs.first().status, LogStatus.SUCCESS)

    def test_login_notification_english_language(self):
        # Set user profile language to 'en'
        mail.outbox = []
        profile, _ = UserProfile.objects.get_or_create(user=self.user)
        profile.language = "en"
        profile.save()

        request = self.factory.post("/login/", HTTP_USER_AGENT="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0", REMOTE_ADDR="127.0.0.1")
        success = send_login_notification(request, self.user)
        self.assertTrue(success)

        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertIn("Sign-in from new location", email.subject)
        self.assertIn("Someone signed in", email.body)

    def test_login_notification_disabled_in_profile(self):
        # Set login_email_notification = False
        mail.outbox = []
        profile, _ = UserProfile.objects.get_or_create(user=self.user)
        profile.login_email_notification = False
        profile.save()

        request = self.factory.post("/login/", HTTP_USER_AGENT="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0", REMOTE_ADDR="127.0.0.1")
        success = send_login_notification(request, self.user)
        self.assertFalse(success)
        self.assertEqual(len(mail.outbox), 0)

    def test_password_change_notification_sent_and_logged(self):
        request = self.factory.post("/password_change/", HTTP_USER_AGENT="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Firefox/122.0", REMOTE_ADDR="10.0.0.5")
        success = send_password_change_notification(request, self.user, change_method="User Profile")
        self.assertTrue(success)

        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, ["securityuser@example.com"])
        self.assertIn("Kata sandi berhasil diubah", email.subject)
        self.assertIn("10.0.0.5", email.body)
        self.assertIn("Firefox", email.body)

        logs = SystemLog.objects.filter(module="AUTHENTICATION", feature="Password Change Notification")
        self.assertTrue(logs.exists())
        self.assertEqual(logs.first().status, LogStatus.SUCCESS)

    def test_password_reset_request_notification_sent_and_logged(self):
        request = self.factory.post("/password_reset/", HTTP_USER_AGENT="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Safari/604.1", REMOTE_ADDR="192.168.1.50")
        reset_url = "http://localhost:8000/reset/MQ/token-123/"
        success = send_password_reset_request_notification(request, self.user, reset_url=reset_url)
        self.assertTrue(success)

        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, ["securityuser@example.com"])
        self.assertIn("Permintaan Reset Password", email.subject)
        self.assertIn(reset_url, email.body)
        self.assertIn("192.168.1.50", email.body)

        logs = SystemLog.objects.filter(module="AUTHENTICATION", feature="Forgot Password Notification")
        self.assertTrue(logs.exists())
        self.assertEqual(logs.first().status, LogStatus.SUCCESS)

    def test_user_created_notification_sent_and_logged(self):
        request = self.factory.post("/admin/users/add/", HTTP_USER_AGENT="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Edge/120.0.0.0", REMOTE_ADDR="10.20.30.40")
        success = send_user_created_notification(request, self.user, raw_password="InitialPassword123!", login_url="http://localhost:8000/login/")
        self.assertTrue(success)

        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, ["securityuser@example.com"])
        self.assertIn("Akun Pengguna Baru", email.subject)
        self.assertIn("InitialPassword123!", email.body)
        self.assertIn("http://localhost:8000/login/", email.body)

        logs = SystemLog.objects.filter(module="AUTHENTICATION", feature="User Created Notification")
        self.assertTrue(logs.exists())
        self.assertEqual(logs.first().status, LogStatus.SUCCESS)


from apps.base.models.location_models import Country
from apps.base.models.people_models import Suffix, Prefix
from django.contrib import admin


class DjangoAdminArchitectureTests(TestCase):
    def setUp(self):
        super().setUp()
        self.factory = RequestFactory()
        self.superuser = User.objects.create_superuser(
            username="admin_arch_user",
            email="admin_arch@example.com",
            password="AdminPassword123!",
        )
        self.regular_user = User.objects.create_user(
            username="regular_arch_user",
            email="regular_arch@example.com",
            password="RegularPassword123!",
        )

    def test_1_create_data_slug_auto_created_and_readonly(self):
        """Create data -> slug is automatically generated and marked readonly in admin."""
        island = Island.objects.create(name="Kalimantan Island")
        self.assertEqual(island.slug, "kalimantan-island")

        island_admin = admin.site._registry.get(Island)
        self.assertIsNotNone(island_admin)
        request = self.factory.get("/admin/base/island/add/")
        request.user = self.superuser
        readonly = island_admin.get_readonly_fields(request, obj=None)
        self.assertIn("slug", readonly)
        self.assertIn("cat", readonly)
        self.assertIn("uat", readonly)

    def test_2_create_data_code_auto_created_and_readonly(self):
        """Create data -> code is automatically generated and readonly if generator exists."""
        suffix = Suffix.objects.create(name="Master of Science", shortname="M.Sc.")
        self.assertTrue(bool(suffix.code))
        self.assertTrue(suffix.code.startswith("PSF"))

        suffix_admin = admin.site._registry.get(Suffix)
        self.assertIsNotNone(suffix_admin)
        request = self.factory.get(f"/admin/base/suffix/{suffix.pk}/change/")
        request.user = self.superuser
        readonly = suffix_admin.get_readonly_fields(request, obj=suffix)
        self.assertIn("code", readonly)

    def test_3_update_data_slug_updated_automatically(self):
        """Update data -> slug updates automatically when name changes."""
        island = Island.objects.create(name="Sulawesi")
        self.assertEqual(island.slug, "sulawesi")

        island.name = "North Sulawesi"
        island.save()
        island.refresh_from_db()
        self.assertEqual(island.slug, "north-sulawesi")

    def test_4_slug_uniqueness_with_duplicate_names(self):
        """Slug remains unique even when multiple records share the same name."""
        c1 = Country.objects.create(name="Archipelago Country", code="ID1")
        c2 = Country.objects.create(name="Archipelago Country", code="ID2")
        c3 = Country.objects.create(name="Archipelago Country", code="ID3")

        self.assertEqual(c1.slug, "archipelago-country")
        self.assertEqual(c2.slug, "archipelago-country-1")
        self.assertEqual(c3.slug, "archipelago-country-2")
        self.assertNotEqual(c1.slug, c2.slug)
        self.assertNotEqual(c2.slug, c3.slug)

    def test_5_admin_list_display_and_ordering(self):
        """ModelAdmin list_display and ordering are defined and execute properly."""
        island_admin = admin.site._registry.get(Island)
        request = self.factory.get("/admin/base/island/")
        request.user = self.superuser

        list_display = island_admin.get_list_display(request)
        self.assertTrue(len(list_display) > 0)
        self.assertIn("name", list_display)
        self.assertIn("status", list_display)

        ordering = island_admin.get_ordering(request)
        self.assertTrue(bool(ordering))

    def test_6_admin_search_fields_functional(self):
        """ModelAdmin search_fields work without raising SQL or query errors."""
        Island.objects.create(name="Java Special Search", slug="java-special-search")
        island_admin = admin.site._registry.get(Island)
        request = self.factory.get("/admin/base/island/?q=Special")
        request.user = self.superuser

        qs = island_admin.get_queryset(request)
        search_qs, use_distinct = island_admin.get_search_results(request, qs, "Special")
        self.assertTrue(search_qs.filter(name__contains="Special").exists())

    def test_7_admin_list_filter_functional(self):
        """ModelAdmin list_filter definitions are valid and evaluate properly."""
        island_admin = admin.site._registry.get(Island)
        request = self.factory.get("/admin/base/island/")
        request.user = self.superuser

        filters = island_admin.get_list_filter(request)
        self.assertTrue(len(filters) > 0)

    def test_8_permission_and_query_optimization(self):
        """Admin permissions are maintained and select_related executes without N+1 error."""
        island_admin = admin.site._registry.get(Island)
        request = self.factory.get("/admin/base/island/")
        request.user = self.superuser

        # Check permissions
        self.assertTrue(island_admin.has_view_permission(request))
        self.assertTrue(island_admin.has_change_permission(request))

        # Check get_queryset with select_related
        qs = island_admin.get_queryset(request)
        self.assertIsNotNone(qs)
        # Force evaluation
        list(qs[:5])




# ═══════════════════════════════════════════════════════════
# Console Access (Users / Roles / Groups): translation, activity log, export/import, safe redirects
# ═══════════════════════════════════════════════════════════
from importlib import import_module
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import translation
from apps.base.models import Role
from apps.base.user_models import ForcePasswordStatus
from apps.base.utils.console_i18n_utils import MODULE_CODE, ct, key_for
from apps.base.utils.console_nav_utils import safe_next
from apps.base.utils.translation_utils import clear_translation_cache


@override_settings(SYSTEM_LOG_SYNC=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class ConsoleAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # Tests run without migrations (cfg.settings), so load the console phrases the same way 0116 does
        from django.apps import apps as django_apps
        import_module("apps.base.migrations.0116_seed_console_access_translations").seed(django_apps, None)

    def setUp(self):
        super().setUp()
        self.admin = User.objects.create_superuser(username="consoleadmin", email="consoleadmin@example.com", password="password123")
        self.member = User.objects.create_user(username="member1", email="member1@example.com")
        ForcePasswordStatus.objects.filter(user=self.admin).update(must_change_password=False)  # new users must change it first
        self.client.force_login(self.admin)
        clear_translation_cache(MODULE_CODE)

    def console_log(self, action, feature):
        return SystemLog.objects.filter(module="BASE", feature=feature, action=action).order_by("-pk").first()

    def upload(self, text):
        return SimpleUploadedFile("groups.csv", text.encode("utf-8"), content_type="text/csv")

    def test_1_translation_keys_keep_case(self):
        self.assertNotEqual(key_for("New Group"), key_for("New group"))
        self.assertLessEqual(len(key_for("word " * 50)), 90)

    def test_2_indonesian_phrases_come_from_translation_admin(self):
        with translation.override("id"):
            self.assertEqual(ct("Users"), "Pengguna")
            self.assertEqual(ct("Group saved successfully."), "Grup berhasil disimpan.")
        with translation.override("en"):
            self.assertEqual(ct("Users"), "Users")

    def test_3_indonesian_user_list_renders(self):
        with translation.override("id"):
            response = self.client.get(reverse("user_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ekspor")
        self.assertContains(response, "Impor")

    def test_4_safe_next_rejects_other_sites(self):
        factory = RequestFactory()
        self.assertEqual(safe_next(factory.get("/", {"next": "https://evil.example.com/"}), "/base/users/"), "/base/users/")
        self.assertEqual(safe_next(factory.get("/", {"next": "/base/users/5/"}), "/base/users/"), "/base/users/5/")

    def test_5_group_create_is_logged(self):
        response = self.client.post(reverse("group_create"), {
            "name": "QA Group", "department": "QA", "status": "1", "user": [self.member.pk],
        })
        self.assertEqual(response.status_code, 302)
        group = Group.objects.get(name="QA Group")
        log = self.console_log(LogAction.CREATE, "Groups")
        self.assertEqual(log.object_id, str(group.pk))
        self.assertEqual(log.user, self.admin)
        self.assertEqual(log.new_data["users"], ["member1"])

    def test_6_group_members_update_is_logged(self):
        group = Group.objects.create(name="QA Members")
        response = self.client.post(reverse("group_members_update", args=[group.pk]), {"user": [self.member.pk]})
        self.assertTrue(response.json()["ok"])
        log = self.console_log(LogAction.UPDATE, "Groups")
        self.assertEqual(log.metadata["added"], ["member1"])
        self.assertEqual(log.metadata["removed"], [])

    def test_7_group_delete_is_logged(self):
        group = Group.objects.create(name="QA Delete")
        self.client.post(reverse("group_delete", args=[group.pk]))
        self.assertFalse(Group.objects.filter(pk=group.pk).exists())
        self.assertEqual(self.console_log(LogAction.DELETE, "Groups").old_data["name"], "QA Delete")

    def test_8_user_toggle_is_logged(self):
        self.client.post(reverse("user_toggle_active", args=[self.member.pk]))
        self.member.refresh_from_db()
        self.assertFalse(self.member.is_active)
        log = self.console_log(LogAction.UPDATE, "Users")
        self.assertEqual(log.old_data, {"is_active": True})
        self.assertEqual(log.new_data, {"is_active": False})

    def test_9_user_delete_is_logged_without_password(self):
        pk = self.member.pk
        self.client.post(reverse("user_delete", args=[pk]))
        self.assertFalse(User.objects.filter(pk=pk).exists())
        log = self.console_log(LogAction.DELETE, "Users")
        self.assertEqual(log.old_data["username"], "member1")
        self.assertNotIn("password", log.old_data)

    def test_10_role_quick_create_is_logged(self):
        response = self.client.post(reverse("role_quick_create"), {"name": "QA Role", "initial": "QAR", "shortname": "QA"})
        self.assertTrue(response.json()["ok"], response.content)
        role = Role.objects.get(pk=response.json()["id"])
        self.assertEqual(self.console_log(LogAction.CREATE, "Roles").object_id, str(role.pk))

    def test_11_export_is_logged(self):
        response = self.client.get(reverse("user_export"), {"fmt": "csv"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        self.assertIn("member1", response.content.decode("utf-8-sig"))
        self.assertEqual(self.console_log(LogAction.EXPORT, "Users").metadata["format"], "csv")

    def test_12_import_with_invalid_rows_saves_nothing(self):
        response = self.client.post(reverse("group_import"), {"file": self.upload("Group Name,Status\nQA Import,Maybe\n")})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Group.objects.filter(name="QA Import").exists())
        self.assertEqual(self.console_log(LogAction.IMPORT, "Groups").status, LogStatus.ERROR)

    def test_13_import_creates_rows_and_is_logged(self):
        response = self.client.post(reverse("group_import"), {"file": self.upload("Group Name,Department,Status\nQA Import,QA,Active\n")})
        self.assertEqual(response.json()["created"], 1, response.content)
        self.assertTrue(Group.objects.filter(name="QA Import").exists())
        self.assertEqual(self.console_log(LogAction.IMPORT, "Groups").new_data["created"], ["QA Import"])

    def test_14_console_requires_login(self):
        self.client.logout()
        response = self.client.post(reverse("user_delete", args=[self.member.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(pk=self.member.pk).exists())


class ConsoleUserRolesColumnTests(TestCase):
    """Users list Roles column shows effective roles: direct first, then those inherited from work groups."""

    def setUp(self):
        super().setUp()
        from apps.base.views.user_console_views import UserAjax
        self.effective_roles = UserAjax.effective_roles
        self.user = User.objects.create_user(username="roleuser")
        self.direct = Role.objects.create(name="Zeta Direct", code="RZ1")
        self.shared = Role.objects.create(name="Alpha Shared", code="RA1")
        self.inherited = Role.objects.create(name="Beta Inherited", code="RB1")
        self.group = Group.objects.create(name="Sales Team")
        self.group.role.set([self.shared, self.inherited])
        self.user.role.set([self.direct, self.shared])
        self.user.groups.add(self.group)

    def test_direct_roles_first_then_inherited_with_group(self):
        roles = self.effective_roles(self.user)
        self.assertEqual([r["name"] for r in roles], ["Alpha Shared", "Zeta Direct", "Beta Inherited"])
        self.assertEqual([r["direct"] for r in roles], [True, True, False])
        self.assertEqual(roles[2]["via"], ["Sales Team"])

    def test_role_from_both_places_shows_once_as_direct(self):
        shared = [r for r in self.effective_roles(self.user) if r["name"] == "Alpha Shared"]
        self.assertEqual(len(shared), 1)
        self.assertTrue(shared[0]["direct"])
        self.assertEqual(shared[0]["via"], ["Sales Team"])

    def test_deleted_roles_are_ignored(self):
        self.inherited.deleted = True
        self.inherited.save()
        from apps.base.views.user_console_views import UserAjax
        user = UserAjax().get_queryset().get(pk=self.user.pk)
        self.assertNotIn("Beta Inherited", [r["name"] for r in UserAjax.effective_roles(user)])

    def test_sort_count_matches_effective_roles(self):
        from apps.base.views.user_console_views import UserAjax
        self.assertEqual(UserAjax().get_queryset().get(pk=self.user.pk).role_count, 3)
        self.assertEqual(UserAjax().get_queryset().get(pk=User.objects.create_user(username="norole").pk).role_count, 0)


# ═══════════════════════════════════════════════════════════
# Role > Data Access: per-role data scopes (Business / Product)
# ═══════════════════════════════════════════════════════════
import csv
import io

from django.core.cache import cache
from django.http import QueryDict
from apps.base.models import DataPermission
from apps.base.utils.data_scope_filter_utils import acting_as, resolve_scope
from apps.base.utils.data_scope_utils import UNSET, role_business_scope, role_scope_summary, role_scopes, save_role_scopes
from apps.humancapital.models.business_models import Business
from apps.sales.models.product_models import Product, ProductGroup, ProductSubgroup
from apps.sales.models.sales_models import SellingOut
from apps.sales.utils.business_scope_utils import get_allowed_business_ids
from apps.supplychain.models.distributions_models import DistributorItem


@override_settings(SYSTEM_LOG_SYNC=True)
class AccessDataScopeTests(TestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.cibg = Business.objects.create(code="CIBG", name="CIBG")
        self.tmbg = Business.objects.create(code="TMBG", name="TMBG")
        self.g_c = ProductGroup.objects.create(name="Cardio", code="GC", business=self.cibg)
        self.s_c = ProductSubgroup.objects.create(name="Cardio Tabs", code="SC", group=self.g_c, business=self.cibg)
        self.p_c1 = Product.objects.create(name="Cardio A", code="PC1", subgroup=self.s_c, business=self.cibg)
        self.p_c2 = Product.objects.create(name="Cardio B", code="PC2", subgroup=self.s_c, business=self.cibg)
        self.g_t = ProductGroup.objects.create(name="Infusion", code="GT", business=self.tmbg)
        self.s_t = ProductSubgroup.objects.create(name="Infusion Bags", code="ST", group=self.g_t, business=self.tmbg)
        self.p_t = Product.objects.create(name="Infusion A", code="PT", subgroup=self.s_t, business=self.tmbg)
        self.p_none = Product.objects.create(name="Unassigned", code="PN")
        self.role = Role.objects.create(name="CIBG Sales", code="RQA1")
        self.user = User.objects.create_user(username="scopeuser")
        self.group = Group.objects.create(name="Scope Team")
        self.group.role.add(self.role)
        self.user.groups.add(self.group)  # role reaches the user through a work group

    def post(self, **fields):
        data = QueryDict(mutable=True)
        for key, value in fields.items():
            data.setlist(key, [str(v) for v in value] if isinstance(value, list) else [str(value)])
        return data

    def visible(self, model, user=None):
        with acting_as(user or self.user):
            return set(model.objects.values_list("pk", flat=True))

    def login_admin(self):
        admin = User.objects.create_superuser(username="scopeadmin", password="x" * 12, email="a@example.com")
        ForcePasswordStatus.objects.filter(user=admin).update(must_change_password=False)
        self.client.force_login(admin)

    # --- business scope ---
    def test_no_scope_on_any_role_keeps_hr_behaviour_and_filters_nothing(self):
        self.assertIs(role_business_scope(self.user), UNSET)
        self.assertEqual(self.visible(Product), set(Product.objects.values_list("pk", flat=True)))

    def test_only_selected_business_limits_user_through_group_role(self):
        save_role_scopes(self.role, self.post(scope_business_state="allow", scope_business=[self.cibg.pk]))
        self.assertEqual(role_business_scope(self.user), {self.cibg.pk})
        self.assertEqual(get_allowed_business_ids(self.user), {str(self.cibg.pk)})

    def test_all_and_none_states(self):
        save_role_scopes(self.role, self.post(scope_business_state="allow_all"))
        self.assertEqual(get_allowed_business_ids(self.user), {str(self.cibg.pk), str(self.tmbg.pk)})
        save_role_scopes(self.role, self.post(scope_business_state="deny_all"))
        self.assertEqual(get_allowed_business_ids(self.user), set())

    def test_business_scope_applies_to_products_everywhere(self):
        save_role_scopes(self.role, self.post(scope_business_state="allow", scope_business=[self.cibg.pk]))
        self.assertEqual(self.visible(Business), {self.cibg.pk})
        self.assertEqual(self.visible(ProductGroup), {self.g_c.pk})
        self.assertEqual(self.visible(Product), {self.p_c1.pk, self.p_c2.pk, self.p_none.pk})  # no business = unattributed

    # --- product scope ---
    def test_ticked_group_covers_products_added_later(self):
        save_role_scopes(self.role, self.post(scope_product_state="allow", scope_product_group=[self.g_c.pk]))
        p_new = Product.objects.create(name="Cardio C", code="PC3", subgroup=self.s_c, business=self.cibg)
        self.assertEqual(self.visible(Product), {self.p_c1.pk, self.p_c2.pk, p_new.pk})

    def test_single_product_keeps_its_parents_visible(self):
        save_role_scopes(self.role, self.post(scope_product_state="allow", scope_product=[self.p_c1.pk]))
        self.assertEqual(self.visible(Product), {self.p_c1.pk})
        self.assertEqual(self.visible(ProductSubgroup), {self.s_c.pk})
        self.assertEqual(self.visible(ProductGroup), {self.g_c.pk})
        self.assertEqual(self.visible(Business), {self.cibg.pk, self.tmbg.pk})  # business itself not limited

    def test_linked_tables_follow_the_scope(self):
        item_c = DistributorItem.objects.create(name="Item C", code="IC", product=self.p_c1)
        item_t = DistributorItem.objects.create(name="Item T", code="IT", product=self.p_t)
        item_free = DistributorItem.objects.create(name="Item free", code="IF")
        sale_c = SellingOut.objects.create(invoice_date="2026-10-01", item=item_c)
        SellingOut.objects.create(invoice_date="2026-10-01", item=item_t)
        save_role_scopes(self.role, self.post(scope_product_state="allow", scope_product=[self.p_c1.pk]))
        self.assertEqual(self.visible(DistributorItem), {item_c.pk, item_free.pk})
        self.assertEqual(self.visible(SellingOut), {sale_c.pk})  # one link further: SellingOut > item > product

    def test_superuser_and_code_outside_requests_are_not_filtered(self):
        save_role_scopes(self.role, self.post(scope_product_state="deny_all"))
        everything = set(Product.objects.values_list("pk", flat=True))
        self.assertEqual(self.visible(Product), set())
        admin = User.objects.create_superuser(username="root2", password="x" * 12, email="r@example.com")
        self.assertEqual(self.visible(Product, admin), everything)
        self.assertEqual(set(Product.objects.values_list("pk", flat=True)), everything)

    def test_scope_is_resolved_in_five_queries(self):
        save_role_scopes(self.role, self.post(scope_business_state="allow", scope_business=[self.cibg.pk],
                                              scope_product_state="allow", scope_product_group=[self.g_c.pk]))
        with self.assertNumQueries(5):  # roles' scopes, business ids, then product / subgroup / group ids
            scope = resolve_scope(self.user)
        self.assertEqual(scope.product_ids, {self.p_c1.pk, self.p_c2.pk})

    def test_scope_follows_the_request_user(self):
        middleware = settings.MIDDLEWARE
        self.assertLess(middleware.index("django.contrib.auth.middleware.AuthenticationMiddleware"),
                        middleware.index("django_currentuser.middleware.ThreadLocalUserMiddleware"))
        self.assertEqual(type(Product.objects).__module__, "django.db.models.manager")  # no migration drift

    # --- saving / form ---
    def test_save_keeps_the_highest_ticked_level(self):
        save_role_scopes(self.role, self.post(
            scope_product_state="allow", scope_product_group=[self.g_c.pk], scope_product_subgroup=[self.s_c.pk],
            scope_product=[self.p_c1.pk, self.p_c2.pk, self.p_t.pk]))
        perm = DataPermission.objects.get(role=self.role)
        self.assertEqual(list(perm.product_group.all()), [self.g_c])
        self.assertFalse(perm.product_subgroup.exists())
        self.assertEqual(list(perm.product.all()), [self.p_t])

    def test_unknown_ids_and_bad_states_are_ignored(self):
        save_role_scopes(self.role, self.post(scope_business_state="allow", scope_business=["999999", "abc"],
                                              scope_product_state="deny"))
        perm = DataPermission.objects.get(role=self.role)
        self.assertEqual((perm.business_state, perm.business.count(), perm.product_state), ("allow", 0, "not_set"))

    def test_selections_are_dropped_unless_only_selected(self):
        save_role_scopes(self.role, self.post(scope_business_state="allow_all", scope_business=[self.cibg.pk]))
        self.assertFalse(DataPermission.objects.get(role=self.role).business.exists())

    def test_a_set_scope_cannot_go_back_to_not_set(self):
        save_role_scopes(self.role, self.post(scope_business_state="allow_all"))
        save_role_scopes(self.role, self.post(scope_business_state="not_set", scope_product_state="not_set"))
        perm = DataPermission.objects.get(role=self.role)
        self.assertEqual((perm.business_state, perm.product_state), ("allow_all", "not_set"))
        locked = {s["key"]: s["locked"] for s in role_scopes(self.role)}
        self.assertEqual(locked, {"business": True, "product": False})
        self.login_admin()
        response = self.client.get(reverse("role_edit", args=[self.role.pk]))
        self.assertNotContains(response, 'name="scope_business_state" value="not_set"')
        self.assertContains(response, 'name="scope_product_state" value="not_set"')

    def test_form_tree_ticks_everything_under_a_ticked_group(self):
        save_role_scopes(self.role, self.post(scope_product_state="allow", scope_product_group=[self.g_c.pk]))
        product = next(s for s in role_scopes(self.role) if s["key"] == "product")
        group = next(g for g in product["tree"] if g["id"] == self.g_c.pk)
        self.assertTrue(group["checked"])
        self.assertTrue(all(p["checked"] for sg in group["subgroups"] for p in sg["products"]))
        self.assertIn(self.p_none.pk, [p["id"] for p in product["loose"]])

    def test_role_form_saves_and_logs_data_scope(self):
        self.login_admin()
        response = self.client.post(reverse("role_edit", args=[self.role.pk]), {
            "name": "CIBG Sales", "initial": "CIBGS", "shortname": "CIBG S", "status": "1", "group": [self.group.pk],
            "scope_business_state": "allow", "scope_business": [self.cibg.pk],
            "scope_product_state": "allow", "scope_product_subgroup": [self.s_c.pk],
        })
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context.get("role_form").errors)
        self.assertEqual(role_business_scope(self.user), {self.cibg.pk})
        log = SystemLog.objects.filter(module="BASE", feature="Roles", action=LogAction.UPDATE).latest("pk")
        self.assertEqual(log.new_data["data_scopes"]["business"], {"state": "allow", "ids": [self.cibg.pk]})
        self.assertEqual(log.new_data["data_scopes"]["product"]["product_subgroup"], [self.s_c.pk])

    def test_apply_saves_and_stays_on_the_form(self):
        self.login_admin()
        data = {"name": "CIBG Sales", "initial": "CIBGS", "shortname": "CIBG S", "status": "1",
                "scope_business_state": "allow_all", "next": "/en/base/roles/"}
        response = self.client.post(reverse("role_edit", args=[self.role.pk]), {**data, "action": "apply"})
        self.assertRedirects(response, reverse("role_edit", args=[self.role.pk]) + "?next=%2Fen%2Fbase%2Froles%2F",
                             fetch_redirect_response=False)
        self.assertEqual(DataPermission.objects.get(role=self.role).business_state, "allow_all")
        self.assertTrue(SystemLog.objects.filter(module="BASE", feature="Roles", action=LogAction.UPDATE).exists())
        response = self.client.post(reverse("role_edit", args=[self.role.pk]), {**data, "action": "save"})
        self.assertRedirects(response, "/en/base/roles/", fetch_redirect_response=False)

    def test_role_form_renders_the_product_tree(self):
        self.login_admin()
        response = self.client.get(reverse("role_edit", args=[self.role.pk]))
        self.assertContains(response, 'name="scope_product_group" value="%d"' % self.g_c.pk)
        self.assertContains(response, 'name="scope_product" value="%d"' % self.p_none.pk)

    # --- role detail / export ---
    def test_role_detail_shows_set_scopes_only(self):
        save_role_scopes(self.role, self.post(scope_business_state="allow", scope_business=[self.cibg.pk]))
        self.assertEqual([(s["key"], s["state"], s["items"]) for s in role_scope_summary(self.role)],
                         [("business", "allow", [{"text": "CIBG", "kind": ""}])])
        self.login_admin()
        response = self.client.get(reverse("role_detail", args=[self.role.pk]))
        self.assertContains(response, 'data-scope="business"')
        self.assertNotContains(response, 'data-scope="product"')

    def test_role_detail_without_scopes_shows_empty_note(self):
        self.assertEqual(role_scope_summary(self.role), [])
        self.login_admin()
        self.assertContains(self.client.get(reverse("role_detail", args=[self.role.pk])), 'class="ud-scope-none"')

    def test_user_export_lists_roles_via_group_separately(self):
        self.login_admin()
        rows = list(csv.reader(io.StringIO(self.client.get(reverse("user_export"), {"fmt": "csv"}).content.decode("utf-8-sig"))))
        row = dict(zip(rows[0], next(r for r in rows[1:] if r[1] == "scopeuser")))
        self.assertEqual(row["Roles"], "")  # direct only, so the file stays re-importable
        self.assertEqual(row["Roles via Group"], "CIBG Sales (Scope Team)")


# --- User Access: who may use the console, and which roles/groups really grant access ---
from apps.base.context_processors import clear_has_access_cache, has_access
from apps.base.models import CMSPermission, GroupProfile
from apps.cms.models import ApplicationList, MenuItem


@override_settings(SYSTEM_LOG_SYNC=True)
class ConsoleAccessGuardTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_superuser(username="guardadmin", email="ga@example.com", password="x" * 12)
        self.staff = User.objects.create_user(username="guardstaff", email="gs@example.com", is_staff=True)
        self.member = User.objects.create_user(username="guardmember", email="gm@example.com")
        ForcePasswordStatus.objects.filter(user__in=[self.admin, self.staff, self.member]).update(must_change_password=False)
        app = ApplicationList.objects.create(name="Guard App", code="GAPP", status=1)
        self.menu = MenuItem.objects.create(application=app, name="Guard Menu", code="GMENU", url="/guard/", status=1)
        self.role = Role.objects.create(name="Guard Role", code="GR")
        CMSPermission.objects.create(role=self.role, apps_state="allow_all", mods_state="allow_all", menu_state="allow").menu.add(self.menu)

    def menu_ids(self, user):
        request = RequestFactory().get("/")
        request.user = user
        return {m.pk for menus in has_access(request)["menu_access"].values() for m in menus}

    def test_console_pages_are_staff_only(self):
        self.client.force_login(self.member)
        for name in ("user_list", "role_list", "group_list", "access_matrix", "user_create", "user_export"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 403, name)
        self.assertEqual(self.client.post(reverse("user_toggle_active", args=[self.admin.pk])).status_code, 403)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse("user_list")).status_code, 200)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("user_list")).status_code, 302)

    def test_deleted_or_inactive_roles_and_inactive_groups_grant_nothing(self):
        self.role.user.add(self.member)
        self.assertTrue(CMSPermission.has_permission(self.member, menu=self.menu))
        Role.objects.filter(pk=self.role.pk).update(deleted=True)
        self.assertFalse(CMSPermission.has_permission(self.member, menu=self.menu))
        Role.objects.filter(pk=self.role.pk).update(deleted=False, status=0)
        self.assertFalse(CMSPermission.has_permission(self.member, menu=self.menu))

        Role.objects.filter(pk=self.role.pk).update(status=1)
        self.role.user.remove(self.member)
        group = Group.objects.create(name="Guard Group")
        group.user_set.add(self.member)
        self.role.group.add(group)
        self.assertTrue(CMSPermission.has_permission(self.member, menu=self.menu))
        GroupProfile.objects.create(group=group, status=0)
        self.assertFalse(CMSPermission.has_permission(self.member, menu=self.menu))
        self.assertNotIn(self.menu.pk, self.menu_ids(self.member))

    def test_console_change_refreshes_cached_sidebar(self):
        self.assertNotIn(self.menu.pk, self.menu_ids(self.member))  # cached now
        self.role.user.add(self.member)
        self.assertNotIn(self.menu.pk, self.menu_ids(self.member))  # still the cached sidebar
        self.client.force_login(self.admin)
        self.client.post(reverse("group_quick_create"), {"name": "Any change"})
        self.assertIn(self.menu.pk, self.menu_ids(self.member))
        self.role.user.remove(self.member)
        clear_has_access_cache(self.member.pk)
        self.assertNotIn(self.menu.pk, self.menu_ids(self.member))

    def test_own_account_and_superusers_are_protected(self):
        self.client.force_login(self.staff)
        self.client.post(reverse("user_toggle_active", args=[self.staff.pk]))
        self.client.post(reverse("user_delete", args=[self.staff.pk]))
        self.client.post(reverse("user_delete", args=[self.admin.pk]))
        self.assertTrue(User.objects.get(pk=self.staff.pk).is_active)
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())
        self.assertEqual(self.client.get(reverse("user_edit", args=[self.admin.pk])).status_code, 403)
        self.client.post(reverse("user_toggle_active", args=[self.member.pk]))
        self.assertFalse(User.objects.get(pk=self.member.pk).is_active)

    def edit_member(self, **extra):
        data = {"username": self.member.username, "email": self.member.email, "first_name": "Guard",
                "last_name": "Member", "is_active": "True"} | extra
        return self.client.post(reverse("user_edit", args=[self.member.pk]), data)

    def test_edit_keeps_roles_the_form_does_not_offer(self):
        inactive = Role.objects.create(name="Old Role", code="OLD", status=0)
        self.member.role.add(inactive, self.role)
        self.client.force_login(self.admin)
        self.edit_member(role=[])
        self.assertEqual(list(self.member.role.all()), [inactive])

    def test_admin_set_password_must_meet_the_rules(self):
        self.client.force_login(self.admin)
        response = self.edit_member(password="123")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.get(pk=self.member.pk).check_password("123"))
        self.assertEqual(self.edit_member(password="Str0ng-Passphrase!").status_code, 302)
        self.assertTrue(User.objects.get(pk=self.member.pk).check_password("Str0ng-Passphrase!"))
