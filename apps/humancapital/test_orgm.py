"""Organization Management console (Organization / Position / Employee / Assignment / Organogram)."""
import csv
import io
from datetime import timedelta
from importlib import import_module

from django.apps import apps as django_apps
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.base.models import CMSPermission, Role
from apps.base.models.people_models import Gender, Person
from apps.base.models.system_log_models import SystemLog
from apps.cms.models import ApplicationList, MenuItem, ModuleList
from apps.humancapital.models import Assignment, Employee, EmployeeTitle, Organization, OrganizationType, Position
from apps.humancapital.views.orgm_views import VERSION_CACHE_KEY, current_assignments, structure_version


@override_settings(SYSTEM_LOG_SYNC=True)
class OrgmConsoleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_superuser(username="orgm_admin", password="x" * 12, email="orgm@example.com")
        status = self.admin.forcepasswordstatus
        status.must_change_password = False
        status.save()
        self.client.force_login(self.admin)
        today = timezone.localdate()
        self.title = EmployeeTitle.objects.create(name="Manager", code="MGR")
        self.org_type = OrganizationType.objects.create(name="Division", code="DIV")
        self.hq = Organization.objects.create(name="Head Office", code="HQ", type=self.org_type)
        self.it = Organization.objects.create(name="IT Division", code="IT", type=self.org_type, parent=self.hq)
        self.ceo = Position.objects.create(name="Chief Executive", code="CEO", organization=self.hq, level=1)
        self.cio = Position.objects.create(name="IT Head", code="CIO", organization=self.it, parent=self.ceo, level=2)
        self.dev = Position.objects.create(name="Developer", code="DEV", organization=self.it, parent=self.cio, level=3)
        self.ann = self._employee("Ann", "Lee", "E001", "ann@example.com")
        self.bob = self._employee("Bob", "Ray", "E002", "bob@example.com")
        self.cat = self._employee("Cat", "Ng", "E003", "cat@example.com")
        self.a_ceo = Assignment.objects.create(employee=self.ann, position=self.ceo, title=self.title, effective=today - timedelta(days=400))
        self.a_cio = Assignment.objects.create(employee=self.bob, position=self.cio, effective=today - timedelta(days=10))
        Assignment.objects.create(employee=self.cat, position=self.dev, effective=today - timedelta(days=300),
                                  terminated=today - timedelta(days=5))  # ended: Developer is vacant, Cat unassigned

    def _employee(self, first, last, code, email):
        person = Person.objects.create(first_name=first, last_name=last, name=f"{first} {last}")
        return Employee.objects.create(person=person, code=code, name=f"{first} {last}", email=email)

    def ajax(self, entity, **params):
        query = {"draw": 1, "start": 0, "length": 50, "order[0][column]": 0, "order[0][dir]": "asc"} | params
        return self.client.get(reverse(f"humancapital:orgm-{entity}-ajax"), query).json()["data"]

    # --- pages
    def test_console_pages_render_with_tabs(self):
        for name in ("organization-list", "position-list", "employee-list", "assignment-list", "organogram"):
            response = self.client.get(reverse(f"humancapital:orgm-{name}"))
            self.assertEqual(response.status_code, 200, name)
            self.assertContains(response, "Organization Management")
        self.assertRedirects(self.client.get(reverse("humancapital:orgm-home")), reverse("humancapital:orgm-organization-list"))

    def test_detail_pages_render(self):
        checks = [("organization", self.it, "IT Head"), ("position", self.cio, "Bob Ray"),
                  ("employee", self.bob, "IT Head"), ("assignment", self.a_cio, "IT Head")]
        for entity, obj, text in checks:
            response = self.client.get(reverse(f"humancapital:orgm-{entity}-detail", args=[obj.pk]))
            self.assertContains(response, text, msg_prefix=entity)

    def test_console_requires_login(self):
        self.client.logout()
        for name in ("orgm-position-list", "orgm-organogram", "orgm-organogram-version", "orgm-position-add"):
            self.assertEqual(self.client.get(reverse(f"humancapital:{name}")).status_code, 302, name)

    # --- lists
    def test_position_list_shows_holders_and_vacant_filter(self):
        rows = {r["code"]: r for r in self.ajax("position")}
        self.assertEqual([h["name"] for h in rows["CIO"]["holders"]], ["Bob Ray"])
        self.assertEqual(rows["CIO"]["parent"]["name"], "Chief Executive")
        self.assertEqual([r["code"] for r in self.ajax("position", vacant="1")], ["DEV"])

    def test_organization_headcount_and_type_filter(self):
        rows = {r["code"]: r for r in self.ajax("organization")}
        self.assertEqual((rows["IT"]["position_count"], rows["IT"]["headcount"]), (2, 1))
        other = OrganizationType.objects.create(name="Branch", code="BR")
        Organization.objects.create(name="Branch A", code="BRA", type=other)
        self.assertEqual([r["code"] for r in self.ajax("organization", type=str(other.pk))], ["BRA"])

    def test_employee_filters(self):
        self.assertEqual([r["code"] for r in self.ajax("employee", unassigned="1")], ["E003"])
        Employee.objects.filter(pk=self.bob.pk).update(employment_status=Employee.EMPLOYMENT_PROBATION)
        self.assertEqual([r["code"] for r in self.ajax("employee", probation="1")], ["E002"])

    def test_assignment_state_filter(self):
        self.assertEqual({r["employee"]["code"] for r in self.ajax("assignment", state="current")}, {"E001", "E002"})
        self.assertEqual([r["employee"]["code"] for r in self.ajax("assignment", state="ended")], ["E003"])

    def test_export_includes_holders_and_is_logged(self):
        response = self.client.get(reverse("humancapital:orgm-position-export"), {"fmt": "csv"})
        rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))
        self.assertEqual(dict(zip(rows[0], next(r for r in rows if r[0] == "CIO")))["Holders"], "Bob Ray")
        self.assertTrue(SystemLog.objects.filter(module="Human Capital", feature="Positions").exists())

    # --- forms
    def test_create_organization_saves_logs_and_opens_detail(self):
        response = self.client.post(reverse("humancapital:orgm-organization-add"), {
            "code": "FIN", "name": "Finance", "parent": self.hq.pk, "status": "1", "action": "save"})
        org = Organization.objects.get(code="FIN")
        self.assertRedirects(response, reverse("humancapital:orgm-organization-detail", args=[org.pk]), fetch_redirect_response=False)
        self.assertEqual(org.parent, self.hq)
        self.assertTrue(SystemLog.objects.filter(module="Human Capital", feature="Organization Create").exists())

    def test_apply_stays_on_the_form(self):
        response = self.client.post(reverse("humancapital:orgm-position-edit", args=[self.dev.pk]), {
            "code": "DEV", "name": "Software Developer", "organization": self.it.pk, "parent": self.cio.pk,
            "status": "1", "action": "apply", "next": "/en/humancapital/orgm/positions/"})
        self.assertRedirects(response, reverse("humancapital:orgm-position-edit", args=[self.dev.pk]) + "?next=%2Fen%2Fhumancapital%2Forgm%2Fpositions%2F",
                             fetch_redirect_response=False)
        self.dev.refresh_from_db()
        self.assertEqual(self.dev.name, "Software Developer")

    def test_form_prefills_from_query(self):
        response = self.client.get(reverse("humancapital:orgm-position-add"), {"parent": self.cio.pk, "organization": self.it.pk})
        self.assertEqual(response.context["form"].initial["parent"], str(self.cio.pk))

    def test_cancel_and_save_return_to_the_page_the_form_was_opened_from(self):
        origin = reverse("humancapital:orgm-position-detail", args=[self.cio.pk])
        add_url = reverse("humancapital:orgm-assignment-add")
        response = self.client.get(add_url, {"position": self.dev.pk}, HTTP_REFERER=f"http://testserver{origin}")
        self.assertEqual(response.context["back_url"], origin)
        # Off-site referers are ignored
        response = self.client.get(add_url, HTTP_REFERER="http://evil.example.com/x/")
        self.assertEqual(response.context["back_url"], reverse("humancapital:orgm-assignment-list"))
        response = self.client.post(add_url, {"employee": self.cat.pk, "position": self.dev.pk, "effective": timezone.localdate().isoformat(),
                                              "status": 1, "employment_status": "permanent", "next": origin, "action": "save"})
        self.assertRedirects(response, origin, fetch_redirect_response=False)

    def test_headcount_link_filters_employees_by_organization(self):
        rows = self.ajax("employee", organization=self.it.pk)
        self.assertEqual([r["id"] for r in rows], [self.bob.pk])  # Cat's IT seat ended
        self.it.status = 0
        self.it.save()
        response = self.client.get(reverse("humancapital:orgm-position-list"), {"organization": self.it.pk})
        self.assertIn(self.it, response.context["organizations"])  # inactive, but picked by the link

    def test_length_of_service_in_years_and_months(self):
        from datetime import date
        from apps.humancapital.views.orgm_views import service_length
        today = date(2026, 10, 9)
        self.assertEqual(service_length(date(2006, 9, 11), today), [(20, "years")])  # 11 Oct not reached yet
        self.assertEqual(service_length(date(2006, 9, 9), today), [(20, "years"), (1, "month")])
        self.assertEqual(service_length(date(2025, 2, 28), today), [(1, "year"), (7, "months")])
        self.assertEqual(service_length(date(2026, 9, 20), today), [(0, "months")])
        self.assertEqual(service_length(None, today), [])
        self.assertEqual(service_length(date(2027, 1, 1), today), [])

    def test_reporting_line_lists_direct_reports(self):
        response = self.client.get(reverse("humancapital:orgm-position-detail", args=[self.cio.pk]))
        chain = response.content.decode().split('class="orgm-chain"', 1)[1].split("</ol>", 1)[0]
        self.assertIn("Developer", chain)
        self.assertIn("Vacant", chain)  # Developer has no current holder
        self.assertIn(reverse("humancapital:orgm-position-detail", args=[self.dev.pk]), chain)

    def test_company_uses_its_brand_colour(self):
        from apps.humancapital.templatetags.orgm_tags import org_style
        from apps.humancapital.views.orgm_views import COMPANY_ORG_STYLE
        response = self.client.get(reverse("humancapital:orgm-organization-list"))
        palette = response.context["orgm_palette"]
        self.assertIn(self.hq.pk, palette["company"])
        self.assertNotIn(self.it.pk, palette["company"])
        self.assertEqual(org_style(self.hq), COMPANY_ORG_STYLE)
        self.assertTrue(org_style(self.it).startswith("--org-h:"))

    def test_form_dropdowns_list_options_without_typing(self):
        from apps.humancapital.forms.organization_forms import OrganizationForm
        form = self.client.get(reverse("humancapital:orgm-organization-add")).context["form"]
        for name in ("type", "parent"):
            self.assertEqual(form.fields[name].widget.attrs["data-minimum-input-length"], 0)
        # The legacy form is untouched.
        self.assertEqual(OrganizationForm().fields["parent"].widget.attrs["data-minimum-input-length"], 2)

    def test_assigning_an_occupied_position_replaces_the_holder(self):
        start = timezone.localdate()
        data = {"employee": self.cat.pk, "position": self.cio.pk, "status": "1", "effective": start.isoformat(),
                "employment_status": "permanent", "holder_action": "replace", "action": "save"}
        response = self.client.post(reverse("humancapital:orgm-assignment-add"), data)
        self.assertEqual(response.status_code, 302)
        self.a_cio.refresh_from_db()
        self.assertEqual(self.a_cio.terminated, start - timedelta(days=1))
        self.assertEqual(list(current_assignments().filter(position=self.cio).values_list("employee", flat=True)), [self.cat.pk])
        self.assertIn("Replaced Bob Ray", " ".join(str(m) for m in response.wsgi_request._messages))

    def test_keep_adds_another_holder(self):
        data = {"employee": self.cat.pk, "position": self.cio.pk, "status": "1", "effective": timezone.localdate().isoformat(),
                "employment_status": "permanent", "holder_action": "keep", "action": "save"}
        self.assertEqual(self.client.post(reverse("humancapital:orgm-assignment-add"), data).status_code, 302)
        self.a_cio.refresh_from_db()
        self.assertIsNone(self.a_cio.terminated)
        self.assertEqual(current_assignments().filter(position=self.cio).count(), 2)

    def test_editing_without_moving_replaces_nobody(self):
        Assignment.objects.create(employee=self.cat, position=self.cio, effective=timezone.localdate())  # second holder
        self.client.post(reverse("humancapital:orgm-assignment-edit", args=[self.a_cio.pk]), {
            "employee": self.bob.pk, "position": self.cio.pk, "status": "1", "effective": self.a_cio.effective.isoformat(),
            "employment_status": "permanent", "movement_type": "join", "action": "save"})
        self.assertEqual(current_assignments().filter(position=self.cio).count(), 2)

    def test_suggest_lists_the_current_holders(self):
        url = reverse("humancapital:orgm-assignment-suggest")
        data = self.client.get(url, {"position": self.cio.pk, "effective": "2030-01-10"}).json()
        self.assertEqual((data["holders"], data["ends"]), (["Bob Ray"], "Jan 09, 2030"))
        self.assertEqual(self.client.get(url, {"position": self.cio.pk, "exclude": self.a_cio.pk}).json()["holders"], [])

    def test_vacant_position_assigns_without_warning(self):
        response = self.client.post(reverse("humancapital:orgm-assignment-add"), {
            "employee": self.cat.pk, "position": self.dev.pk, "status": "1", "effective": timezone.localdate().isoformat(),
            "employment_status": "permanent", "action": "save"})
        self.assertEqual(response.status_code, 302)

    def test_new_employee_needs_a_free_email(self):
        gender = Gender.objects.create(name="Female", code="F")
        base = {"first_name": "Dee", "last_name": "Kim", "code": "E004", "gender": gender.pk, "status": "1",
                "employment_status": "regular", "action": "save"}
        response = self.client.post(reverse("humancapital:orgm-employee-add"), base)
        self.assertIn("email", response.context["form"].errors)
        response = self.client.post(reverse("humancapital:orgm-employee-add"), base | {"email": "ann@example.com"})
        self.assertIn("email", response.context["form"].errors)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse("humancapital:orgm-employee-add"), base | {"email": "dee@example.com"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Employee.objects.filter(code="E004", email="dee@example.com", user__isnull=False).exists())

    def test_new_employee_login_gets_a_random_password(self):
        with self.captureOnCommitCallbacks(execute=True):
            dee = self._employee("Dee", "Kim", "E004", "dee@example.com")
            eve = self._employee("Eve", "Lo", "E005", "eve@example.com")
        dee_user, eve_user = User.objects.get(pk=dee.user_id), User.objects.get(pk=eve.user_id)
        self.assertFalse(dee_user.check_password("h!v3f0r35t"))
        self.assertNotEqual(dee_user.password, eve_user.password)
        self.assertTrue(dee_user.forcepasswordstatus.must_change_password)
        from django.core import mail
        self.assertTrue(any("dee@example.com" in m.to for m in mail.outbox))

    def test_delete_returns_to_the_console(self):
        response = self.client.post(reverse("humancapital:orgm-position-delete", args=[self.dev.pk]))
        self.assertRedirects(response, reverse("humancapital:orgm-position-list"), fetch_redirect_response=False)
        self.assertTrue(Position.objects.get(pk=self.dev.pk).deleted)

    # --- organogram
    def test_organogram_data_has_the_tree(self):
        data = self.client.get(reverse("humancapital:orgm-organogram-data")).json()
        tree = data["chart"]["trees"][0]
        self.assertEqual((tree["name"], tree["children"][0]["name"]), ("Chief Executive", "IT Head"))
        self.assertEqual(tree["children"][0]["incumbents"][0]["name"], "Bob Ray")
        self.assertEqual(tree["children"][0]["children"][0]["incumbent_count"], 0)  # Developer is vacant

    def test_version_changes_when_an_assignment_changes(self):
        before = self.client.get(reverse("humancapital:orgm-organogram-version")).json()["version"]
        self.a_cio.terminated = timezone.localdate()
        self.a_cio.save()
        cache.delete(VERSION_CACHE_KEY)
        self.assertNotEqual(structure_version(), before)

    def test_original_organogram_still_renders(self):
        self.assertEqual(self.client.get(reverse("humancapital:organogram")).status_code, 200)


    # --- track record (movement type, employment status, termination)

    def test_movement_rule_priority(self):
        from apps.humancapital.models.structure_models import classify_movement
        base = {"level": 4, "organization_id": 1, "site_id": 1}
        prev = dict(base, left_company=False)
        self.assertEqual(classify_movement(None, base), "join")
        self.assertEqual(classify_movement(dict(prev, left_company=True), base), "rejoin")
        self.assertEqual(classify_movement(prev, dict(base, level=3)), "promotion")
        self.assertEqual(classify_movement(prev, dict(base, level=5)), "demotion")
        self.assertEqual(classify_movement(prev, dict(base, level=3, organization_id=2)), "promotion")  # promotion + mutation
        self.assertEqual(classify_movement(prev, dict(base, level=3, site_id=2)), "promotion")  # promotion + relocation
        self.assertEqual(classify_movement(prev, dict(base, site_id=2, organization_id=2)), "relocation")  # relocation + mutation
        self.assertEqual(classify_movement(prev, dict(base, organization_id=2)), "mutation")
        self.assertEqual(classify_movement(prev, dict(base, site_id=None)), "")  # location unknown: not a relocation
        self.assertEqual(classify_movement(prev, base), "")

    def test_new_assignment_fills_its_track_record(self):
        from apps.base.models.site_models import Sites
        site = Sites.objects.create(name="Head Office", code="HO")
        self.a_cio.site = site
        self.a_cio.employment_status = Assignment.STATUS_CONTRACT
        self.a_cio.save()
        self.assertEqual(self.a_ceo.movement_type, "join")
        moved = Assignment.objects.create(employee=self.bob, position=self.dev, effective=timezone.localdate())
        self.assertEqual(moved.movement_type, "demotion")  # L2 -> L3
        self.assertEqual(moved.site, site)  # location carried over
        self.assertEqual(moved.employment_status, Assignment.STATUS_CONTRACT)

    def test_employee_probation_flag_follows_current_assignment(self):
        Assignment.objects.create(employee=self.cat, position=self.dev, effective=timezone.localdate(),
                                  employment_status=Assignment.STATUS_PROBATION)
        self.cat.refresh_from_db()
        self.assertEqual(self.cat.employment_status, Employee.EMPLOYMENT_PROBATION)

    def test_leaving_needs_a_last_day_and_records_the_reason(self):
        url = reverse("humancapital:orgm-assignment-edit", args=[self.a_cio.pk])
        data = {"employee": self.bob.pk, "position": self.cio.pk, "status": "1", "effective": self.a_cio.effective.isoformat(),
                "employment_status": "permanent", "movement_type": "join", "termination_reason": "resign", "action": "save"}
        response = self.client.post(url, data)
        self.assertIn("terminated", response.context["form"].errors)
        response = self.client.post(url, data | {"terminated": timezone.localdate().isoformat()})
        self.assertEqual(response.status_code, 302)
        self.a_cio.refresh_from_db()
        self.assertEqual(self.a_cio.termination_reason, "resign")
        # Coming back later is a rejoin
        back = Assignment.objects.create(employee=self.bob, position=self.dev, effective=timezone.localdate() + timedelta(days=30))
        self.assertEqual(back.movement_type, "rejoin")

    def test_suggest_endpoint(self):
        data = self.client.get(reverse("humancapital:orgm-assignment-suggest"),
                               {"employee": self.bob.pk, "position": self.ceo.pk, "effective": timezone.localdate().isoformat()}).json()
        self.assertEqual(data["movement_type"], "promotion")  # L2 -> L1
        self.assertEqual(data["previous"]["position"], "IT Head")
        self.assertEqual(self.client.get(reverse("humancapital:orgm-assignment-suggest")).json()["movement_type"], "")

    def test_employee_page_shows_track_record(self):
        Assignment.objects.filter(pk=self.a_cio.pk).update(terminated=timezone.localdate() - timedelta(days=1))
        Assignment.objects.create(employee=self.bob, position=self.ceo, effective=timezone.localdate())
        events = self.client.get(reverse("humancapital:orgm-employee-detail", args=[self.bob.pk])).context["events"]
        self.assertEqual([e["kind"] for e in events], ["promotion", "join"])
        self.assertIn({"label": "Level", "before": "L2", "after": "L1"}, events[0]["changes"])

    def test_assignment_list_movement_filters(self):
        self.a_cio.termination_reason, self.a_cio.terminated = "retired", timezone.localdate()
        self.a_cio.save()
        self.assertEqual({r["id"] for r in self.ajax("assignment", movement="termination")}, {self.a_cio.pk})
        self.assertEqual(len(self.ajax("assignment", movement="join")), 3)
        self.assertEqual(len(self.ajax("assignment", employment="contract")), 0)

    def test_organogram_mark_vacant_records_leaving_reason(self):
        response = self.client.post(reverse("humancapital:assignment-quick-assign", args=[self.a_cio.pk]),
                                    {"terminated": timezone.localdate().isoformat(), "termination_reason": "end_of_contract"})
        self.assertEqual(response.status_code, 200)
        self.a_cio.refresh_from_db()
        self.assertEqual(self.a_cio.termination_reason, "end_of_contract")

    def test_blank_rows_are_not_movements(self):
        Assignment.objects.create(employee=self.bob, position=None)  # leftover row with no position
        moved = Assignment.objects.create(employee=self.bob, position=self.ceo, effective=timezone.localdate())
        self.assertEqual(moved.movement_type, "promotion")  # compared with IT Head, not the blank row
        events = self.client.get(reverse("humancapital:orgm-employee-detail", args=[self.bob.pk])).context["events"]
        self.assertEqual([e["kind"] for e in events], ["promotion", "join"])
        Assignment.objects.update(movement_type="")
        import_module("apps.humancapital.migrations.0047_backfill_assignment_track_record").backfill(django_apps, None)
        self.assertEqual(Assignment.objects.get(employee=self.bob, position__isnull=True).movement_type, "")
        self.assertEqual(Assignment.objects.get(pk=self.a_cio.pk).movement_type, "join")

    def test_backfill_migration(self):
        Assignment.objects.update(movement_type="", employment_status="")
        import_module("apps.humancapital.migrations.0047_backfill_assignment_track_record").backfill(django_apps, None)
        self.a_ceo.refresh_from_db()
        self.assertEqual((self.a_ceo.movement_type, self.a_ceo.employment_status), ("join", "permanent"))

    def test_position_page_highlights_the_current_holder(self):
        Assignment.objects.create(employee=self.cat, position=self.cio, effective=self.a_cio.effective - timedelta(days=200),
                                  terminated=self.a_cio.effective - timedelta(days=1))
        response = self.client.get(reverse("humancapital:orgm-position-detail", args=[self.cio.pk]))
        current, past = response.context["history"]
        self.assertEqual((current.state, past.state), ("current", "ended"))
        self.assertTrue(past.first_past)
        self.assertContains(response, "Previous holders")

    # --- related records follow an update
    def employee_form(self, emp, **extra):
        gender = Gender.objects.get_or_create(name="Female", code="F")[0]
        data = {"first_name": emp.person.first_name, "last_name": emp.person.last_name, "code": emp.code, "gender": gender.pk,
                "status": "1", "email": emp.email, "employment_status": "regular", "action": "save"} | extra
        return self.client.post(reverse("humancapital:orgm-employee-edit", args=[emp.pk]), data)

    def test_deactivating_an_employee_ends_seats_and_login(self):
        self.client.post(reverse("humancapital:orgm-employee-toggle", args=[self.bob.pk]), {"next": "/en/humancapital/orgm/employees/"})
        self.a_cio.refresh_from_db(), self.bob.refresh_from_db()
        self.assertEqual((self.bob.status, self.a_cio.terminated), (0, timezone.localdate()))
        self.assertFalse(User.objects.get(pk=self.bob.user_id).is_active)
        self.client.post(reverse("humancapital:orgm-employee-toggle", args=[self.bob.pk]))  # rehire
        self.assertTrue(User.objects.get(pk=self.bob.user_id).is_active)

    def test_future_last_day_ends_seats_then_close_leavers_finishes(self):
        last_day = timezone.localdate() + timedelta(days=20)
        later = Assignment.objects.create(employee=self.bob, position=self.dev, effective=last_day + timedelta(days=5))
        self.assertEqual(self.employee_form(self.bob, terminated=last_day.isoformat()).status_code, 302)
        self.a_cio.refresh_from_db(), later.refresh_from_db(), self.bob.refresh_from_db()
        self.assertEqual((self.a_cio.terminated, later.status, self.bob.status), (last_day, 0, 1))
        self.assertTrue(User.objects.get(pk=self.bob.user_id).is_active)  # still working until then
        Employee.objects.filter(pk=self.bob.pk).update(terminated=timezone.localdate() - timedelta(days=1))
        call_command("close_leavers", stdout=io.StringIO())
        self.bob.refresh_from_db()
        self.assertEqual(self.bob.status, 0)
        self.assertFalse(User.objects.get(pk=self.bob.user_id).is_active)

    def test_leaving_reason_on_an_assignment_closes_the_employee(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        other = Assignment.objects.create(employee=self.bob, position=self.dev, effective=yesterday - timedelta(days=3))
        self.a_cio.terminated, self.a_cio.termination_reason = yesterday, "resign"
        self.a_cio.save()
        self.bob.refresh_from_db(), other.refresh_from_db()
        self.assertEqual((self.bob.terminated, self.bob.status, other.terminated), (yesterday, 0, yesterday))
        self.assertFalse(User.objects.get(pk=self.bob.user_id).is_active)

    def test_leaving_then_placed_again_keeps_the_employee(self):
        Assignment.objects.create(employee=self.bob, position=self.dev, effective=timezone.localdate() + timedelta(days=10))
        self.a_cio.terminated, self.a_cio.termination_reason = timezone.localdate(), "resign"
        self.a_cio.save()
        self.bob.refresh_from_db()
        self.assertEqual((self.bob.terminated, self.bob.status), (None, 1))

    def test_deactivating_something_in_use_is_refused(self):
        for entity, obj in (("organization", self.it), ("position", self.cio)):
            self.client.post(reverse(f"humancapital:orgm-{entity}-toggle", args=[obj.pk]))
            obj.refresh_from_db()
            self.assertEqual(obj.status, 1, entity)
        self.client.post(reverse("humancapital:orgm-position-toggle", args=[self.dev.pk]))  # vacant, nothing under it
        self.dev.refresh_from_db()
        self.assertEqual(self.dev.status, 0)
        response = self.client.post(reverse("humancapital:orgm-organization-edit", args=[self.it.pk]), {
            "name": "IT Division", "code": "IT", "type": self.org_type.pk, "parent": self.hq.pk, "status": "0", "action": "save"})
        self.assertIn("status", response.context["form"].errors)

    def test_parent_loop_is_refused(self):
        response = self.client.post(reverse("humancapital:orgm-organization-edit", args=[self.hq.pk]), {
            "name": "Head Office", "code": "HQ", "type": self.org_type.pk, "parent": self.it.pk, "status": "1", "action": "save"})
        self.assertIn("parent", response.context["form"].errors)
        self.hq.refresh_from_db()
        self.assertIsNone(self.hq.parent_id)

    def test_renames_reach_the_copies(self):
        self.cio.name = "Chief Information Officer"
        self.cio.save()
        self.a_cio.refresh_from_db()
        self.assertEqual(self.a_cio.name, "Bob Ray, Chief Information Officer")
        self.assertEqual(self.employee_form(self.bob, first_name="Robert").status_code, 302)
        self.bob.refresh_from_db(), self.a_cio.refresh_from_db()
        self.assertEqual((self.bob.person.name, self.bob.name, self.a_cio.name),
                         ("Robert Ray", "Robert Ray", "Robert Ray, Chief Information Officer"))
        self.assertEqual(User.objects.get(pk=self.bob.user_id).first_name, "Robert")

    def test_email_change_moves_the_login(self):
        self.assertIn("email", self.employee_form(self.bob, email="ann@example.com").context["form"].errors)  # Ann's login
        self.assertEqual(self.employee_form(self.bob, email="robert@example.com").status_code, 302)
        user = User.objects.get(pk=Employee.objects.get(pk=self.bob.pk).user_id)
        self.assertEqual((user.username, user.email), ("robert@example.com", "robert@example.com"))

    def employee_changes(self, emp):
        """Fields in the model's own UPDATE logs for this employee."""
        logs = SystemLog.objects.filter(feature="Employee", action="UPDATE", object_id=str(emp.pk))
        return {k for log in logs for k in (log.metadata or {}).get("changes", {})}

    def test_related_updates_are_in_the_activity_log(self):
        self.a_cio.terminated, self.a_cio.termination_reason = timezone.localdate() - timedelta(days=1), "resign"
        self.a_cio.save()
        logs = SystemLog.objects.filter(module="Human Capital")
        self.assertIn("status", self.employee_changes(self.bob))  # logged by the model (SystemLogModelMixin)
        self.assertTrue(logs.filter(feature="Employee Login", description__startswith="Deactivated").exists())
        self.cio.name = "CIO"
        self.cio.save()
        self.assertTrue(logs.filter(feature="Assignment", description__startswith="Refreshed").exists())
        self.employee_form(self.ann, first_name="Anne")
        self.assertTrue(logs.filter(feature="Employee Person").exists())

    def test_login_email_change_reaches_the_employee(self):
        user = User.objects.get(pk=self.bob.user_id)
        self.client.post(reverse("user_edit", args=[user.pk]), {"username": user.username, "email": "bob.ray@example.com",
                                                                "first_name": "Bob", "last_name": "Ray", "is_active": "True"})
        self.bob.refresh_from_db()
        self.assertEqual(self.bob.email, "bob.ray@example.com")
        self.assertIn("email", self.employee_changes(self.bob))
        log = SystemLog.objects.filter(module="BASE", feature="Users", action="UPDATE").order_by("-pk").first()
        self.assertEqual(log.old_data["email"], "bob@example.com")  # the real before value

    def test_employee_list_links_to_assign_a_position(self):
        response = self.client.get(reverse("humancapital:orgm-employee-list"))
        self.assertContains(response, f'data-link-assign="{reverse("humancapital:orgm-assignment-add")}"')
        form = self.client.get(reverse("humancapital:orgm-assignment-add"), {"employee": self.cat.pk}).context["form"]
        self.assertEqual(str(form.initial["employee"]), str(self.cat.pk))

    # --- access, delete guards, ended state, generated fields
    def test_console_needs_the_organization_management_menu(self):
        user = User.objects.create_user(username="orgm_viewer", password="x" * 12)
        user.forcepasswordstatus.must_change_password = False
        user.forcepasswordstatus.save()
        self.client.force_login(user)
        urls = [reverse("humancapital:orgm-position-list"), reverse("humancapital:orgm-organogram-version"),
                reverse("humancapital:orgm-position-export"), reverse("humancapital:orgm-home")]
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.assertEqual(self.client.post(reverse("humancapital:orgm-assignment-delete", args=[self.a_cio.pk])).status_code, 403)
        app = ApplicationList.objects.create(name="Human Capital", code="HC")
        menu = MenuItem.objects.create(application=app, name="Organization Management", code="CMS-MENU-HCD-ORGM", url="/humancapital/orgm/")
        role = Role.objects.create(name="HR")
        role.user.add(user)
        CMSPermission.objects.create(role=role, apps_state="allow_all", mods_state="allow_all", menu_state="allow").menu.add(menu)
        cache.clear()
        self.assertEqual(self.client.get(urls[0]).status_code, 200)

    def test_delete_is_refused_while_others_depend_on_it(self):
        for entity, obj in (("organization", self.it), ("position", self.cio), ("employee", self.bob)):
            response = self.client.post(reverse(f"humancapital:orgm-{entity}-delete", args=[obj.pk]))
            self.assertRedirects(response, reverse(f"humancapital:orgm-{entity}-detail", args=[obj.pk]), fetch_redirect_response=False)
            obj.refresh_from_db()
            self.assertFalse(obj.deleted, entity)
        # Developer is vacant with nothing under it, Cat holds no seat: both can go
        self.client.post(reverse("humancapital:orgm-position-delete", args=[self.dev.pk]))
        self.client.post(reverse("humancapital:orgm-employee-delete", args=[self.cat.pk]))
        self.dev.refresh_from_db(), self.cat.refresh_from_db()
        self.assertTrue(self.dev.deleted and self.cat.deleted)

    def test_inactive_assignments_count_as_ended(self):
        Assignment.objects.filter(pk=self.a_cio.pk).update(status=0)
        ended = {r["id"] for r in self.ajax("assignment", state="ended")}
        self.assertIn(self.a_cio.pk, ended)
        self.assertEqual(len(ended), 2)  # plus Cat's finished one
        self.assertEqual(self.client.get(reverse("humancapital:orgm-assignment-list")).context["ended"], 2)

    def test_assignment_code_and_name_are_generated(self):
        response = self.client.post(reverse("humancapital:orgm-assignment-edit", args=[self.a_cio.pk]), {
            "employee": self.bob.pk, "position": self.cio.pk, "status": "1", "effective": self.a_cio.effective.isoformat(),
            "employment_status": "permanent", "movement_type": "join", "code": "HACK", "name": "Typed name", "action": "save"})
        self.assertEqual(response.status_code, 302)
        self.a_cio.refresh_from_db()
        self.assertEqual(self.a_cio.name, "Bob Ray, IT Head")
        self.assertNotEqual(self.a_cio.code, "HACK")


class OrgmTranslationTests(TestCase):
    def test_console_and_form_labels_are_seeded_in_indonesian(self):
        from django.utils import translation
        from apps.base.utils.console_i18n_utils import ct
        from apps.base.templatetags.console_i18n_tags import ct_filter
        import_module("apps.humancapital.migrations.0045_seed_orgm_console_translations").seed(django_apps, None)
        with translation.override("id"):
            self.assertEqual(ct("Organization Management"), "Manajemen Organisasi")
            self.assertEqual(ct_filter("Reports to"), "Melapor ke")  # {{ field.label|ct }} on the forms
            self.assertEqual(ct("{n} people").replace("{n}", "3"), "3 orang")
        import_module("apps.humancapital.migrations.0048_seed_track_record_translations").seed(django_apps, None)
        with translation.override("id"):
            self.assertEqual(ct("Promotion"), "Promosi")
            self.assertEqual(ct("Track record"), "Riwayat karier")
            self.assertEqual(ct("Length of service"), "Masa kerja")
        import_module("apps.base.migrations.0125_seed_console_account_guard").seed(django_apps, None)
        import_module("apps.humancapital.migrations.0051_seed_orgm_guard_translations").seed(django_apps, None)
        with translation.override("id"):
            self.assertEqual(ct("Filled in automatically."), "Diisi otomatis.")
            self.assertEqual(ct("You can't do this to your own account."), "Anda tidak dapat melakukan ini pada akun Anda sendiri.")


class OrgmSidebarMigrationTests(TestCase):
    def test_link_is_granted_to_roles_that_see_the_organization_module(self):
        app = ApplicationList.objects.create(name="Human Capital Development", code="HC", shortname="Human Capital")
        module = ModuleList.objects.create(name="Organization Module", initial="ORG", application=app)  # code becomes HC-ORG
        positions_menu = MenuItem.objects.create(name="Positions", url="/humancapital/position", application=app, module=module)
        role, other = Role.objects.create(name="HR"), Role.objects.create(name="Sales")
        hr_perm = CMSPermission.objects.create(role=role, menu_state="allow")
        hr_perm.menu.add(positions_menu)
        sales_perm = CMSPermission.objects.create(role=other, menu_state="allow")

        migration = import_module("apps.cms.migrations.0032_organization_management_link")
        migration.add_link(django_apps, None)
        self.assertEqual(module.code, "HC-ORG")
        link = MenuItem.objects.get(code=migration.CODE)
        self.assertEqual((link.url, link.module_id, link.application_id), ("/humancapital/orgm/", None, app.pk))
        self.assertIn(link, hr_perm.menu.all())
        self.assertNotIn(link, sales_perm.menu.all())
        migration.add_link(django_apps, None)  # running twice changes nothing
        self.assertEqual(MenuItem.objects.filter(code=migration.CODE).count(), 1)
        migration.remove_link(django_apps, None)
        self.assertFalse(MenuItem.objects.filter(code=migration.CODE).exists())
