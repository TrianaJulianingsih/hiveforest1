from django.test import TestCase, override_settings
from django.urls import reverse
from django.contrib.auth import get_user_model
from apps.cms.models.menu_system_models import MenuItem
from apps.base.models.system_log_models import SystemLog, LogAction

User = get_user_model()

@override_settings(SYSTEM_LOG_SYNC=True)
class CMSViewTests(TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(username="cmsuser", password="cmspassword")
        from apps.base.user_models import ForcePasswordStatus
        status = ForcePasswordStatus.objects.filter(user=self.user).first()
        if status:
            status.must_change_password = False
            status.save()

        # Create dummy menu item
        self.menu_item = MenuItem.objects.create(
            name="Test Dashboard Menu",
            code="test_menu",
            iframe_url="https://example.com/iframe",
            slug="test-dashboard-menu"
        )

    def test_dashboard_view_redirect_when_not_logged_in(self):
        response = self.client.get(reverse("cms:dashboard_views"))
        self.assertEqual(response.status_code, 302)

    def test_dashboard_view_without_menu_param(self):
        self.client.force_login(self.user)
        SystemLog.objects.all().delete()
        response = self.client.get(reverse("cms:dashboard_views"))
        self.assertEqual(response.status_code, 200)

        # Verify log capture
        logs = SystemLog.objects.filter(action=LogAction.READ, module="CMS")
        self.assertEqual(logs.count(), 1)
        log = logs.first()
        self.assertEqual(log.feature, "CMS Dashboard")
        self.assertEqual(log.status, "SUCCESS")

    def test_dashboard_view_with_menu_param(self):
        self.client.force_login(self.user)
        SystemLog.objects.all().delete()
        response = self.client.get(reverse("cms:dashboard_views") + "?menu=test_menu")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["iframe_url"], "https://example.com/iframe")

        # Verify log capture
        logs = SystemLog.objects.filter(action=LogAction.READ, module="CMS")
        self.assertEqual(logs.count(), 1)
        log = logs.first()
        self.assertEqual(log.feature, "Dashboard: Test Dashboard Menu")
        self.assertEqual(log.status, "SUCCESS")


from importlib import import_module
from django.apps import apps as django_apps
from apps.cms.models import ApplicationList, ModuleList


class UserAccessDirectLinkMigrationTests(TestCase):
    """cms/0031: "User Access" becomes one sidebar link; reversing restores the dropdown."""

    def setUp(self):
        super().setUp()
        self.migration = import_module("apps.cms.migrations.0031_user_access_direct_link")
        app = ApplicationList.objects.create(name="Base", shortname="Base", code="BA")
        self.module = ModuleList.objects.create(application=app, name="User Access", shortname="User Access",
                                                initial="UAC", code="BA-UAC", icon="fas fa-user-shield", status=1)
        self.menu = MenuItem.objects.create(application=app, module=self.module, name="Roles", shortname="Roles",
                                            initial="ROLES", code="BA-UAC-ROLES", url="/base/roles/", status=1)

    def test_forward_makes_single_link_and_keeps_rows(self):
        self.migration.to_direct_link(django_apps, None)
        self.menu.refresh_from_db(); self.module.refresh_from_db()
        self.assertIsNone(self.menu.module_id)
        self.assertEqual((self.menu.name, self.menu.url, self.menu.status), ("User Access", "/base/users/", 1))
        self.assertEqual(self.module.status, 0)

    def test_reverse_restores_dropdown(self):
        self.migration.to_direct_link(django_apps, None)
        self.migration.to_dropdown(django_apps, None)
        self.menu.refresh_from_db(); self.module.refresh_from_db()
        self.assertEqual(self.menu.module_id, self.module.pk)
        self.assertEqual((self.menu.name, self.menu.url), ("Roles", "/base/roles/"))
        self.assertEqual(self.module.status, 1)


class MenuItemURLAndCacheTests(TestCase):
    """Tests for MenuItem URL normalization, template filter safe_url, and cache invalidation."""

    def test_menu_item_url_normalization(self):
        item1 = MenuItem(name="Item 1", code="ITEM1", url="admin")
        item1.clean()
        self.assertEqual(item1.url, "/admin")

        item2 = MenuItem.objects.create(name="Item 2", code="ITEM2", url="admin/dashboard")
        self.assertEqual(item2.url, "/admin/dashboard")

        item3 = MenuItem.objects.create(name="Item 3", code="ITEM3", url="/admin/")
        self.assertEqual(item3.url, "/admin/")

        item4 = MenuItem.objects.create(name="Item 4", code="ITEM4", url="#")
        self.assertEqual(item4.url, "#")

        item5 = MenuItem.objects.create(name="Item 5", code="ITEM5", url="https://example.com")
        self.assertEqual(item5.url, "https://example.com")

    def test_safe_url_filter(self):
        from apps.base.templatetags.custom_filters_tags import safe_url

        self.assertEqual(safe_url("admin"), "/admin")
        self.assertEqual(safe_url("admin/"), "/admin/")
        self.assertEqual(safe_url("/admin/"), "/admin/")
        self.assertEqual(safe_url("#"), "#")
        self.assertEqual(safe_url(""), "#")
        self.assertEqual(safe_url(None), "#")
        self.assertEqual(safe_url("https://example.com"), "https://example.com")
        self.assertEqual(safe_url("http://example.com"), "http://example.com")

    def test_cache_invalidation_on_menu_save_and_delete(self):
        from django.core.cache import cache
        from apps.base.context_processors import HAS_ACCESS_GENERATION_KEY

        cache.set(HAS_ACCESS_GENERATION_KEY, 10, None)
        item = MenuItem.objects.create(name="Cache Test", code="CACHETEST", url="/test/")
        gen_after_create = cache.get(HAS_ACCESS_GENERATION_KEY)
        self.assertGreater(gen_after_create, 10)

        item.name = "Cache Test Updated"
        item.save()
        gen_after_update = cache.get(HAS_ACCESS_GENERATION_KEY)
        self.assertGreater(gen_after_update, gen_after_create)

        item.delete()
        gen_after_delete = cache.get(HAS_ACCESS_GENERATION_KEY)
        self.assertGreater(gen_after_delete, gen_after_update)

