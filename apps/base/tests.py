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
from apps.base.utils.console_i18n import MODULE_CODE, ct, key_for
from apps.base.utils.console_nav import safe_next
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
