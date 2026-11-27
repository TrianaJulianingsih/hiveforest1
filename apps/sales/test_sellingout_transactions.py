from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase

from apps.sales.views.sellingout_transaction_views import _transaction_rows, sellingout_transactions


class SellingOutTransactionTests(SimpleTestCase):
    @patch("apps.sales.views.sellingout_transaction_views.render")
    @patch("apps.sales.views.sellingout_transaction_views.SellingOut.objects.filter")
    @patch("apps.sales.views.sellingout_transaction_views.Branch.objects.filter")
    @patch("apps.sales.views.sellingout_transaction_views.business_choices", return_value=[(1, "CIBG")])
    @patch("apps.sales.views.sellingout_transaction_views.get_allowed_business_ids", return_value={"1"})
    def test_initial_page_does_not_load_transactions(self, _allowed, _businesses, _branches, sales, render):
        request = RequestFactory().get("/sales/selling-out/transactions/")
        request.user = SimpleNamespace(is_authenticated=True)

        sellingout_transactions(request)

        sales.assert_not_called()
        self.assertFalse(render.call_args.args[2]["ready"])

    @patch("apps.sales.views.sellingout_transaction_views._transaction_rows", return_value=[])
    @patch("apps.sales.views.sellingout_transaction_views.Paginator")
    @patch("apps.sales.views.sellingout_transaction_views.render")
    @patch("apps.sales.views.sellingout_transaction_views.apply_business_scope")
    @patch("apps.sales.views.sellingout_transaction_views.SellingOut.objects.filter")
    @patch("apps.sales.views.sellingout_transaction_views.Branch.objects.filter")
    @patch("apps.sales.views.sellingout_transaction_views.business_choices", return_value=[(1, "CIBG")])
    @patch("apps.sales.views.sellingout_transaction_views.get_allowed_business_ids", return_value={"1"})
    def test_display_uses_business_scope_even_without_area(
        self, _allowed, _businesses, _branches, sales, scope, render, paginator, _rows
    ):
        paginator.return_value.get_page.return_value.object_list = []
        request = RequestFactory().get("/sales/selling-out/transactions/", {
            "display": "1", "date_from": "2026-09-01", "date_to": "2026-09-24",
        })
        request.user = SimpleNamespace(is_authenticated=True)

        sellingout_transactions(request)

        sales.assert_called_once()
        self.assertEqual(scope.call_args.args[1], {"1"})
        self.assertEqual(scope.call_args.kwargs["field"], "item__product__business_id")
        self.assertTrue(render.call_args.args[2]["ready"])

    def test_missing_outlet_is_visible_as_unidentified(self):
        sale = SimpleNamespace(outlet_id=None, customer_id=None, item_id=None, branch=None)

        row = _transaction_rows([sale], date(2026, 9, 24))[0]

        self.assertEqual(row["mr"], "Outlet missing")
        self.assertIn("Customer missing", row["issues"])
        self.assertIn("Area unknown", row["issues"])

    @patch("apps.sales.views.sellingout_transaction_views.Assignment.objects.filter")
    @patch("apps.sales.views.sellingout_transaction_views.TerritoryAssignment.objects.filter")
    def test_current_holder_is_shown_even_when_customer_missing(self, territories, assignments):
        territories.return_value.filter.return_value.filter.return_value.select_related.return_value = [
            SimpleNamespace(outlet_id=4, assignment=SimpleNamespace(position_id=11))
        ]
        assignments.return_value.filter.return_value.filter.return_value.select_related.return_value = [
            SimpleNamespace(position_id=11, employee=SimpleNamespace(name="Alice"))
        ]
        sale = SimpleNamespace(
            outlet_id=4, customer_id=None, item_id=None, item=None, branch=None,
            outlet=SimpleNamespace(branch=SimpleNamespace(shortname="Jakarta")),
        )

        row = _transaction_rows([sale], date(2026, 9, 24))[0]

        self.assertEqual(row["mr"], "Alice")
        self.assertEqual(row["issues"], ["Customer missing"])

    @patch("apps.sales.views.sellingout_transaction_views.Assignment.objects.filter")
    @patch("apps.sales.views.sellingout_transaction_views.TerritoryAssignment.objects.filter")
    def test_multiple_territories_are_not_assigned_to_an_arbitrary_mr(self, territories, assignments):
        territories.return_value.filter.return_value.filter.return_value.select_related.return_value = [
            SimpleNamespace(outlet_id=4, assignment=SimpleNamespace(position_id=11)),
            SimpleNamespace(outlet_id=4, assignment=SimpleNamespace(position_id=12)),
        ]
        assignments.return_value.filter.return_value.filter.return_value.select_related.return_value = [
            SimpleNamespace(position_id=11, employee=SimpleNamespace(name="Alice")),
            SimpleNamespace(position_id=12, employee=SimpleNamespace(name="Bob")),
        ]
        sale = SimpleNamespace(
            outlet_id=4, customer_id=7, item_id=None, item=None, branch=None,
            outlet=SimpleNamespace(customer_id=7, branch=SimpleNamespace(shortname="Jakarta")),
        )

        row = _transaction_rows([sale], date(2026, 9, 24))[0]

        self.assertEqual(row["mr"], "Multiple assignments")
