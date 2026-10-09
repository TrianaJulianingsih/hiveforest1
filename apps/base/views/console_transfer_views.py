"""Export (CSV / Excel / JSON-for-PDF) and bulk Import for the Users, Groups and Roles lists."""
import csv
import io
import logging

from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import Group, User
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.urls import reverse_lazy
from django.utils import timezone
from apps.base.utils.console_i18n import ct as _
from django.views import View
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from apps.base.forms.group_forms import GroupForm
from apps.base.forms.role_forms import RoleForm
from apps.base.forms.user_forms import UserAccountForm
from apps.base.mixins import SystemLogMixin
from apps.base.models import Role
from apps.base.models.system_log_models import LogAction
from apps.base.user_models import ForcePasswordStatus
from apps.base.views.group_views import GroupAjax
from apps.base.views.role_views import RoleAjax, RoleList
from apps.base.views.user_console_views import LOG_MODULE, UserAjax, _send_credentials_email

logger = logging.getLogger(__name__)

IMPORT_MAX_ROWS = 1000


def _date(dt, fmt="%Y-%m-%d"):
    return timezone.localtime(dt).strftime(fmt) if dt else ""


def xlsx_response(filename, title, headers, rows, widths=None):
    wb = Workbook()
    ws = wb.active
    ws.title = title
    ws.append(headers)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="4A6CC4")
    for row in rows:
        ws.append(row)
    for i, header in enumerate(headers, start=1):
        longest = max([len(header)] + [len(str(r[i - 1] or "")) for r in rows[:500]])
        ws.column_dimensions[get_column_letter(i)].width = (widths or {}).get(header, min(max(longest + 2, 10), 50))
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    response = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


# ---------------------------------------------------------------- Export

class ConsoleExport(LoginRequiredMixin, SystemLogMixin, View):
    """?fmt=csv|xlsx|json, honouring the list's current search, filters and sort. PDF is drawn client-side from json."""
    login_url = reverse_lazy("login")
    log_module = LOG_MODULE
    ajax_class = None
    headers = ()
    name = ""

    def ajax(self):
        return self.ajax_class()

    def row(self, obj):
        raise NotImplementedError

    def get(self, request):
        rows = [self.row(obj) for obj in self.ajax().filtered_queryset(request)]
        stamp = timezone.localtime().strftime("%Y%m%d_%H%M")
        filename = f"{self.name}_{stamp}"
        fmt = request.GET.get("fmt", "csv")
        self.log_action(LogAction.EXPORT, feature=self.name.title(),
                        description=f"Exported {len(rows)} {self.name} ({'pdf' if fmt == 'json' else fmt})",
                        metadata={"format": "pdf" if fmt == "json" else fmt, "rows": len(rows)})
        if fmt == "json":
            return JsonResponse({"title": self.name.title(), "headers": list(self.headers), "rows": rows, "filename": f"{filename}.pdf"})
        if fmt == "xlsx":
            return xlsx_response(f"{filename}.xlsx", self.name.title(), list(self.headers), rows)
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{filename}.csv"'
        response.write("﻿")  # BOM so Excel reads UTF-8
        writer = csv.writer(response)
        writer.writerow(self.headers)
        writer.writerows(rows)
        return response


class UserExport(ConsoleExport):
    ajax_class = UserAjax
    name = "users"
    headers = ("Full Name", "Username", "Email", "Work Groups", "Roles", "Roles via Group", "Status", "Admin",
               "Date Joined", "Last Login")

    def row(self, u):
        inherited = [r for r in UserAjax.effective_roles(u) if not r["direct"]]
        return [
            u.get_full_name(), u.username, u.email,
            ", ".join(g.name for g in u.groups.all()),
            ", ".join(r.name for r in u.role.all()),
            ", ".join(f"{r['name']} ({', '.join(r['via'])})" for r in inherited),
            "Active" if u.is_active else "Inactive",
            "Yes" if u.is_superuser else "",
            _date(u.date_joined), _date(u.last_login, "%Y-%m-%d %H:%M") or "Never",
        ]


class GroupExport(ConsoleExport):
    ajax_class = GroupAjax
    name = "groups"
    headers = ("Group Name", "Department", "Members", "Member Usernames", "Linked Roles", "Status", "Last Updated", "Updated By")

    def row(self, g):
        profile = getattr(g, "profile", None)
        uby = profile.uby if profile else None
        return [
            g.name, profile.department if profile else "", g.member_count,
            ", ".join(u.username for u in g.user_set.all()),
            ", ".join(r.name for r in g.role.all()),
            "Active" if not profile or profile.status == 1 else "Inactive",
            _date(profile.uat, "%Y-%m-%d %H:%M") if profile else "",
            (uby.get_full_name() or uby.username) if uby else "",
        ]


class RoleExport(ConsoleExport):
    ajax_class = RoleAjax
    name = "roles"
    headers = ("Code", "Role Name", "Initial", "Shortname", "Functional Groups", "Linked Users", "Status", "Description")

    def ajax(self):
        view = RoleAjax()
        view.columns = RoleList.columns  # RoleAjax sets these in dispatch()
        return view

    def row(self, r):
        return [
            r.code, r.name, r.initial, r.shortname,
            ", ".join(g.name for g in r.group.all()),
            r.linked_users, "Active" if r.status == 1 else "Inactive", r.description or "",
        ]


# ---------------------------------------------------------------- Import

def read_import_file(upload, required):
    """Rows as dicts keyed by lower-cased header, from a .csv or .xlsx upload."""
    name = upload.name.lower()
    if name.endswith(".xlsx"):
        ws = load_workbook(upload, read_only=True, data_only=True).active
        table = [["" if v is None else str(v).strip() for v in row] for row in ws.iter_rows(values_only=True)]
    elif name.endswith(".csv"):
        text = upload.read().decode("utf-8-sig", errors="replace")
        table = [[c.strip() for c in row] for row in csv.reader(io.StringIO(text))]
    else:
        raise ValueError(_("Upload a .csv or .xlsx file."))
    table = [r for r in table if any(r)]
    if not table:
        raise ValueError(_("The file is empty."))
    headers = [h.strip().lower() for h in table[0]]
    missing = [h for h in required if h.lower() not in headers]
    if missing:
        raise ValueError(_("Missing column(s): %(cols)s. Please use the template.") % {"cols": ", ".join(missing)})
    return [dict(zip(headers, r + [""] * (len(headers) - len(r)))) for r in table[1:]]


def split_names(value):
    return [p.strip() for p in str(value or "").replace(",", ";").split(";") if p.strip()]


def resolve(value, lookup, label, errors):
    """Names from a ';'-separated cell -> objects; unknown names are added to errors."""
    found = []
    for n in split_names(value):
        obj = lookup.get(n.lower())
        if obj is None:
            errors.append(_("Unknown %(label)s '%(name)s'.") % {"label": label, "name": n})
        elif obj not in found:
            found.append(obj)
    return found


def form_errors(form):
    return [f"{form.fields[f].label}: {e}" if f in form.fields else str(e) for f, errs in form.errors.items() for e in errs]


def parse_status(row, errors):
    status = (row.get("status") or "Active").strip().lower()
    if status not in ("active", "inactive"):
        errors.append(_("Status must be Active or Inactive."))
    return status != "inactive"


def role_lookup(**filters):
    roles = {}
    for r in Role.objects.filter(deleted=False, **filters):
        roles.setdefault(r.name.lower(), r)
        if r.code:
            roles[r.code.lower()] = r
    return roles


def user_lookup(**filters):
    users = {}
    for u in User.objects.filter(**filters):
        if u.email:
            users.setdefault(u.email.lower(), u)
        users[u.username.lower()] = u
    return users


class ConsoleImportTemplate(LoginRequiredMixin, View):
    login_url = reverse_lazy("login")
    importer = None

    def get(self, request):
        imp = self.importer
        return xlsx_response(f"{imp.name}_import_template.xlsx", imp.name.title(), list(imp.headers), [list(imp.example)],
                             widths={h: 30 for h in imp.headers})


class ConsoleImport(LoginRequiredMixin, SystemLogMixin, View):
    """Validates every row first; any error means nothing is saved. Rows whose key already exists are skipped."""
    login_url = reverse_lazy("login")
    log_module = LOG_MODULE
    name = ""
    headers = ()
    required = ()
    key_header = ""
    example = ()

    def prepare(self, request):
        """Lookups shared by every row, plus the set of keys that already exist."""
        raise NotImplementedError

    def validate(self, row, ctx, errors):
        """Return a payload for save_one; append problems to errors."""
        raise NotImplementedError

    def save_one(self, payload, request, ctx):
        raise NotImplementedError

    def after_commit(self, saved, request, ctx):
        pass

    def post(self, request):
        upload = request.FILES.get("file")
        if not upload:
            return JsonResponse({"ok": False, "error": _("Choose a file to import.")}, status=400)
        try:
            rows = read_import_file(upload, self.required)
        except ValueError as e:
            return JsonResponse({"ok": False, "error": str(e)}, status=400)
        except Exception:
            logger.exception("%s import: unreadable file", self.name)
            return JsonResponse({"ok": False, "error": _("The file couldn't be read. Please use the template.")}, status=400)
        if not rows:
            return JsonResponse({"ok": False, "error": _("The file has no data rows.")}, status=400)
        if len(rows) > IMPORT_MAX_ROWS:
            return JsonResponse({"ok": False, "error": _("Import at most %(n)s rows at a time.") % {"n": IMPORT_MAX_ROWS}}, status=400)

        ctx = self.prepare(request)
        key_col = self.key_header.lower()
        errors, skipped, pending, seen = [], [], [], set()
        for line, row in enumerate(rows, start=2):  # line 1 is the header
            key = (row.get(key_col) or "").strip()
            if key and key.lower() in ctx["existing"]:
                skipped.append(key)
                continue
            if key and key.lower() in seen:
                errors.append({"row": line, "message": _("%(field)s '%(value)s' appears more than once in the file.") % {"field": _(self.key_header), "value": key}})
                continue
            seen.add(key.lower())
            row_errors = []
            payload = self.validate(row, ctx, row_errors)
            if row_errors:
                errors.append({"row": line, "message": " ".join(row_errors)})
            else:
                pending.append(payload)

        if errors:
            self.log_action(LogAction.IMPORT, feature=f"{self.name.title()}s", status="ERROR",
                            description=f"{self.name.title()} import rejected: {len(errors)} invalid rows in '{upload.name}'",
                            metadata={"file": upload.name, "rows": len(rows), "error_total": len(errors), "errors": errors[:50]})
            return JsonResponse({
                "ok": False, "error": _("Nothing was imported. Fix these rows and try again."),
                "errors": errors[:50], "error_total": len(errors),
            }, status=400)

        with transaction.atomic():
            saved = [self.save_one(p, request, ctx) for p in pending]
            transaction.on_commit(lambda: self.after_commit(saved, request, ctx))
        self.log_action(LogAction.IMPORT, feature=f"{self.name.title()}s",
                        description=f"Imported {len(saved)} {self.name}s from '{upload.name}' ({len(skipped)} skipped)",
                        new_data={"created": [getattr(o, "username", None) or str(o) for o in saved]},
                        metadata={"file": upload.name, "rows": len(rows), "created": len(saved), "skipped": skipped})
        return JsonResponse({"ok": True, "created": len(saved), "skipped": skipped, "emailed": ctx.get("send_email", False)})


class UserImport(ConsoleImport):
    name = "user"
    headers = ("First Name", "Last Name", "Username", "Email", "Work Groups", "Roles", "Status")
    required = ("First Name", "Last Name", "Username", "Email")
    key_header = "Username"
    example = ("Jane", "Doe", "jane.doe@ho.otsuka.co.id", "jane.doe@ho.otsuka.co.id", "CIBG Sales; BOM Admin", "CIBG KAM", "Active")

    def prepare(self, request):
        return {
            "groups": {g.name.lower(): g for g in Group.objects.all()},
            "roles": role_lookup(),
            "existing": {u.lower() for u in User.objects.values_list("username", flat=True)},
            "send_email": request.POST.get("send_credentials") == "on",
        }

    def validate(self, row, ctx, errors):
        is_active = parse_status(row, errors)
        form = UserAccountForm(data={
            "first_name": row.get("first name", ""), "last_name": row.get("last name", ""),
            "username": (row.get("username") or "").strip(), "email": row.get("email", ""),
            "is_active": "True" if is_active else "False",
            "send_credentials": "on" if ctx["send_email"] else "",
        })
        errors.extend(form_errors(form))
        groups = resolve(row.get("work groups"), ctx["groups"], _("work group"), errors)
        roles = resolve(row.get("roles"), ctx["roles"], _("role"), errors)
        return form, groups, roles

    def save_one(self, payload, request, ctx):
        form, groups, roles = payload
        user = form.save()
        user.groups.set(groups)
        user.role.set(roles)
        ForcePasswordStatus.objects.update_or_create(user=user, defaults={"must_change_password": True})
        return user, form.generated_password

    def after_commit(self, saved, request, ctx):
        if ctx["send_email"]:
            for user, password in saved:
                _send_credentials_email(request, user, password)


class GroupImport(ConsoleImport):
    name = "group"
    headers = ("Group Name", "Department", "Members", "Linked Roles", "Status")
    required = ("Group Name",)
    key_header = "Group Name"
    example = ("CIBG Sales-AM", "Sales", "jane.doe@ho.otsuka.co.id; john.smith", "CIBG KAM; R26001", "Active")

    def prepare(self, request):
        return {
            "users": user_lookup(is_active=True),
            "roles": role_lookup(status=1),
            "existing": {n.lower() for n in Group.objects.values_list("name", flat=True)},
        }

    def validate(self, row, ctx, errors):
        is_active = parse_status(row, errors)
        users = resolve(row.get("members"), ctx["users"], _("active user"), errors)
        roles = resolve(row.get("linked roles"), ctx["roles"], _("active role"), errors)
        form = GroupForm(data={
            "name": (row.get("group name") or "").strip(), "department": row.get("department", ""),
            "status": "1" if is_active else "0",
            "user": [u.pk for u in users], "role": [r.pk for r in roles],
        })
        errors.extend(form_errors(form))
        return form

    def save_one(self, form, request, ctx):
        return form.save(user=request.user)


class RoleImport(ConsoleImport):
    name = "role"
    headers = ("Role Name", "Initial", "Shortname", "Description", "Functional Groups", "Users", "Status")
    required = ("Role Name", "Initial", "Shortname")
    key_header = "Role Name"
    example = ("CIBG Sales Admin", "CSA", "CIBG Sales Adm", "Optional", "CIBG Sales; BOM Admin", "jane.doe@ho.otsuka.co.id", "Active")

    def prepare(self, request):
        return {
            "groups": {g.name.lower(): g for g in Group.objects.all()},
            "users": user_lookup(),
            "existing": {n.lower() for n in Role.objects.filter(deleted=False).values_list("name", flat=True)},
        }

    def validate(self, row, ctx, errors):
        is_active = parse_status(row, errors)
        groups = resolve(row.get("functional groups"), ctx["groups"], _("group"), errors)
        users = resolve(row.get("users"), ctx["users"], _("user"), errors)
        form = RoleForm(data={
            "name": (row.get("role name") or "").strip(), "initial": row.get("initial", ""),
            "shortname": row.get("shortname", ""), "description": row.get("description", ""),
            "status": "1" if is_active else "0",
            "group": [g.pk for g in groups], "user": [u.pk for u in users],
        })
        errors.extend(form_errors(form))
        return form

    def save_one(self, form, request, ctx):
        return form.save()  # code assigned by next_role_code(); access is set later on the Role page
