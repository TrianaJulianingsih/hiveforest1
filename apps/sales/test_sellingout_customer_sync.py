from contextlib import nullcontext
from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, SimpleTestCase
from django.template.loader import render_to_string
from django.urls import reverse

from apps.sales.management.commands.sync_sellingout_customers import Command
from apps.sales.admin.selling_out_admin import SellingOutAdmin
from apps.sales.models.sales_models import SellingOut
from apps.sales.outlet_customer_sync_worker import sync_outlet_customer
from apps.sales.views.sellingout_customer_views import (
    _require_outlet_menu_access,
    sellingout_assign_customer,
    sellingout_missing_customers,
)


class SellingOutCustomerSyncTests(SimpleTestCase):
    databases = {"default"}
    @patch("apps.sales.outlet_customer_sync_worker.start_all_customer_sync")
    def test_admin_sync_requires_change_permission_and_starts_background_work(self, start_sync):
        model_admin = SellingOutAdmin(SellingOut, admin.site)
        request = RequestFactory().post("/admin/sales/sellingout/sync-customers/")
        request.user = Mock(is_staff=True)
        with patch.object(model_admin, "has_change_permission", return_value=False):
            with self.assertRaises(PermissionDenied):
                model_admin.sync_customers_view(request)
        with patch.object(model_admin, "has_change_permission", return_value=True), patch.object(
            model_admin, "message_user"
        ):
            response = model_admin.sync_customers_view(request)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, reverse("admin:index"))
        start_sync.assert_called_once_with()

    def test_customer_sync_button_is_on_sales_admin_home(self):
        request = RequestFactory().get("/admin/")
        html = render_to_string("admin/app_list_sales.html", {
            "request": request,
            "perms": SimpleNamespace(sales=SimpleNamespace(change_sellingout=True)),
        })
        self.assertIn('id="syncCustomerIdsModal"', html)
        self.assertIn(reverse("admin:sales_sellingout_sync_customers"), html)
        hidden_html = render_to_string("admin/app_list_sales.html", {
            "request": request,
            "perms": SimpleNamespace(sales=SimpleNamespace(change_sellingout=False)),
        })
        self.assertNotIn('id="syncCustomerIdsModal"', hidden_html)

    @patch("apps.sales.outlet_customer_sync_worker.transaction.atomic", return_value=nullcontext())
    @patch("apps.sales.outlet_customer_sync_worker.connection")
    def test_background_sync_updates_transactions_without_queue(self, connection, _atomic):
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = (10,)

        sync_outlet_customer(10)
        statements = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertTrue(any("UPDATE sales_sellingout" in sql for sql in statements))
        self.assertFalse(any("sales_outlet_customer_sync_job" in sql for sql in statements))

    def test_customer_comparison_shows_address_and_linked_outlets(self):
        location = SimpleNamespace(name="Bandung", shortname="Bandung")
        outlet = SimpleNamespace(
            name="Outlet One", code1="O1", code="O1", address="Main Street",
            branch=location, custtype=location,
        )
        customer = SimpleNamespace(
            name="Customer One", code="C1", building="Tower", street="Second Street",
            complex="", postcode="", regency=location, custtype=location,
        )
        linked = SimpleNamespace(
            name="Outlet Two", code1="O2", code="O2", address="Second Street",
            branch=location, distributor="MUP",
        )
        customer.id = 4
        customer.linked_outlets = [linked]

        html = render_to_string("sales/sellingout_customers/_customer_details.html", {
            "outlet": outlet, "customer": customer, "linked_outlets": [linked],
        })
        modal_html = render_to_string("sales/sellingout_customers/_assign_content.html", {
            "outlet": outlet, "customers": [customer], "search": "Customer",
            "searched": True, "province": "10",
            "province_options": [(10, "Jawa Barat")],
            "create_form": [], "modal_mode": True,
            "request": RequestFactory().get("/sales/selling-out/missing-customers/10/"),
        })

        self.assertIn("Main Street", html)
        self.assertIn("Second Street", html)
        self.assertIn("Outlet Two", html)
        self.assertNotIn('class="table-responsive"', html)
        self.assertIn('table-layout: fixed', modal_html)
        self.assertIn('style="min-width: 0;"', modal_html)
        self.assertIn("<details", modal_html)
        self.assertIn("Outlet Two", modal_html)
        self.assertIn('<option value="10" selected>Jawa Barat</option>', modal_html)

    @patch("apps.sales.views.sellingout_customer_views.render")
    @patch("apps.sales.views.sellingout_customer_views.Paginator")
    @patch("apps.sales.views.sellingout_customer_views.Outlet.objects.filter")
    def test_outlet_column_filters_use_branch_as_city(self, outlet_filter, _paginator, render):
        request = RequestFactory().get(
            "/sales/selling-out/missing-customers/",
            {"outlet": "Farmasi", "code": "001", "city": "Bandung", "distributor": "9"},
        )
        request.user = SimpleNamespace(is_authenticated=True)

        with patch("apps.sales.views.sellingout_customer_views._require_outlet_menu_access"):
            sellingout_missing_customers(request)

        queryset = outlet_filter.return_value.annotate.return_value.filter.return_value.select_related.return_value.order_by.return_value
        queryset.filter.assert_called_once_with(name__icontains="Farmasi")
        code_filtered = queryset.filter.return_value
        code_filtered.filter.assert_called_once()
        code_filtered.filter.return_value.filter.assert_called_once_with(branch__shortname__iexact="Bandung")
        code_filtered.filter.return_value.filter.return_value.filter.assert_called_once_with(distributor_id=9)
        self.assertIn("city=Bandung", render.call_args.args[2]["filter_query"])

    @patch("apps.sales.views.sellingout_customer_views.render")
    @patch("apps.sales.views.sellingout_customer_views.Customer.objects.filter")
    @patch("apps.sales.views.sellingout_customer_views.get_object_or_404")
    @patch("apps.sales.views.sellingout_customer_views.NewCustomerForm")
    @patch("apps.sales.views.sellingout_customer_views.SellingOut.objects.filter")
    def test_customer_can_be_found_by_province_alone(
        self, sales_filter, _form, get_outlet, customer_filter, render
    ):
        get_outlet.return_value = Mock(custtype_id=2)
        sales_filter.return_value.exists.return_value = True
        request = RequestFactory().get(
            "/sales/selling-out/missing-customers/10/", {"modal": "1", "province": "10"}
        )
        request.user = SimpleNamespace(is_authenticated=True)

        with patch("apps.sales.views.sellingout_customer_views._require_outlet_menu_access"):
            sellingout_assign_customer(request, 10)

        customer_filter.return_value.filter.assert_any_call(regency__province_id=10)
        self.assertTrue(render.call_args.args[2]["searched"])

    @patch("apps.sales.views.sellingout_customer_views.redirect")
    @patch("apps.sales.views.sellingout_customer_views.messages.success")
    @patch("apps.sales.views.sellingout_customer_views.transaction.atomic", return_value=nullcontext())
    @patch("apps.sales.views.sellingout_customer_views.get_object_or_404")
    @patch("apps.sales.views.sellingout_customer_views.Customer.objects.filter")
    @patch("apps.sales.views.sellingout_customer_views.SellingOut.objects.filter")
    def test_user_mapping_updates_outlet_and_related_sales(
        self, sales_filter, customer_filter, get_outlet, _atomic, _message, redirect
    ):
        outlet = Mock(name="outlet", id=10)
        outlet.pk = 10
        outlet.name = "Example Outlet"
        get_outlet.return_value = outlet
        sales_filter.return_value.exists.return_value = True
        customer = SimpleNamespace(id=4, name="Example Customer")
        customer_filter.return_value.first.return_value = customer
        request = RequestFactory().post(
            "/sales/selling-out/missing-customers/10/", {"customer_id": "4", "modal": "1"}
        )
        request.user = SimpleNamespace(
            is_authenticated=True,
            has_perms=lambda perms: True,
            has_perm=lambda perm: False,
        )

        with patch("apps.sales.views.sellingout_customer_views._require_outlet_menu_access"), patch(
            "apps.sales.views.sellingout_customer_views.NewCustomerForm"
        ), patch(
            "apps.sales.views.sellingout_customer_views.transaction.on_commit",
            side_effect=lambda callback: callback(),
        ), patch("apps.sales.views.sellingout_customer_views.start_outlet_customer_sync") as start_sync:
            response = sellingout_assign_customer(request, 10)

        self.assertIs(outlet.customer, customer)
        outlet.save.assert_called_once_with(
            user=request.user, update_fields=["customer", "uat", "uby"]
        )
        self.assertJSONEqual(response.content, {"saved": True})
        start_sync.assert_called_once_with(10)
        self.assertEqual(
            _message.call_args.args[1],
            "Customer linked. Selling Out sync is in progress.",
        )
        sales_filter.return_value.count.assert_not_called()
        redirect.assert_not_called()

    @patch("apps.sales.views.sellingout_customer_views.render")
    @patch("apps.sales.views.sellingout_customer_views.get_object_or_404")
    @patch("apps.sales.views.sellingout_customer_views.NewCustomerForm")
    @patch("apps.sales.views.sellingout_customer_views.SellingOut.objects.filter")
    def test_modal_loads_customer_form_without_full_page(
        self, sales_filter, _form, get_outlet, render
    ):
        get_outlet.return_value = Mock(custtype_id=2)
        sales_filter.return_value.exists.return_value = True
        request = RequestFactory().get("/sales/selling-out/missing-customers/10/?modal=1")
        request.user = SimpleNamespace(is_authenticated=True)

        with patch("apps.sales.views.sellingout_customer_views._require_outlet_menu_access"):
            sellingout_assign_customer(request, 10)

        self.assertEqual(
            render.call_args.args[1], "sales/sellingout_customers/_assign_content.html"
        )

    @patch("apps.sales.views.sellingout_customer_views.redirect")
    @patch("apps.sales.views.sellingout_customer_views.messages.success")
    @patch("apps.sales.views.sellingout_customer_views.transaction.atomic", return_value=nullcontext())
    @patch("apps.sales.views.sellingout_customer_views.get_object_or_404")
    @patch("apps.sales.views.sellingout_customer_views.NewCustomerForm")
    @patch("apps.sales.views.sellingout_customer_views.SellingOut.objects.filter")
    def test_create_customer_assigns_outlet_in_same_action(
        self, sales_filter, form_class, get_outlet, _atomic, _message, redirect
    ):
        outlet = Mock(id=10, custtype_id=2)
        outlet.pk = 10
        outlet.name = "Example Outlet"
        get_outlet.return_value = outlet
        sales_filter.return_value.exists.return_value = True
        customer = Mock(name="customer")
        customer.name = "New Customer"
        form_class.return_value.is_valid.return_value = True
        form_class.return_value.save.return_value = customer
        request = RequestFactory().post(
            "/sales/selling-out/missing-customers/10/",
            {"action": "create", "name": "New Customer", "custtype": "2"},
        )
        request.user = SimpleNamespace(
            is_authenticated=True,
            has_perms=lambda perms: True,
            has_perm=lambda perm: perm == "sales.add_customer",
        )

        with patch("apps.sales.views.sellingout_customer_views._require_outlet_menu_access"), patch(
            "apps.sales.views.sellingout_customer_views.transaction.on_commit",
            side_effect=lambda callback: callback(),
        ), patch("apps.sales.views.sellingout_customer_views.start_outlet_customer_sync") as start_sync:
            sellingout_assign_customer(request, 10)

        customer.save.assert_called_once_with(user=request.user)
        start_sync.assert_called_once_with(10)
        self.assertEqual(
            _message.call_args.args[1],
            "Customer linked. Selling Out sync is in progress.",
        )
        self.assertIs(outlet.customer, customer)
        outlet.save.assert_called_once_with(
            user=request.user, update_fields=["customer", "uat", "uby"]
        )
        sales_filter.return_value.count.assert_not_called()
        redirect.assert_called_once_with("sales:sellingout_missing_customers")

    @patch("apps.sales.views.sellingout_customer_views.CMSPermission.has_permission", return_value=False)
    @patch("apps.sales.views.sellingout_customer_views.MenuItem.objects.filter")
    def test_outlet_menu_role_is_required(self, menu_filter, _permission):
        menu_filter.return_value.first.return_value = Mock()
        with self.assertRaises(PermissionDenied):
            _require_outlet_menu_access(SimpleNamespace())

    @patch("apps.sales.management.commands.sync_sellingout_customers.connection")
    def test_dry_run_only_counts_rows(self, connection):
        connection.vendor = "postgresql"
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = (12,)
        output = StringIO()

        Command(stdout=output).handle(dry_run=True, batch_size=1000)

        self.assertIn("12 SellingOut rows", output.getvalue())
        self.assertEqual(cursor.execute.call_count, 1)
        self.assertTrue(cursor.execute.call_args.args[0].lstrip().startswith("SELECT"))

    @patch("apps.sales.management.commands.sync_sellingout_customers.transaction.atomic", return_value=nullcontext())
    @patch("apps.sales.management.commands.sync_sellingout_customers.connection")
    def test_resync_repairs_missing_and_stale_customers(self, connection, _atomic):
        connection.vendor = "postgresql"
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.side_effect = [(True,), (2, 10), (0, None)]
        output = StringIO()

        Command(stdout=output).handle(dry_run=False, batch_size=2)

        self.assertIn("Synced 2 SellingOut rows", output.getvalue())
        statements = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertEqual([call.args[1] for call in cursor.execute.call_args_list if "WITH batch" in call.args[0]], [[0, 2], [10, 2]])
        self.assertTrue(any("so.customer_id IS DISTINCT FROM o.customer_id" in sql for sql in statements))
        self.assertTrue(any("pg_advisory_unlock" in sql for sql in statements))
