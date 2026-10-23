from django.db import models
from django.utils.translation import gettext_lazy as _
from apps.base.models.abstract_models import GenericAbstract
from apps.humancapital.models.employee_models import EmployeeTitle
from apps.base.mixins import SystemLogModelMixin
from apps.base.models.site_models import Sites

def classify_movement(previous, new):
    """Movement type of a new assignment versus the employee's previous one. Both are dicts with level,
    organization_id, site_id; previous also left_company. Level 1 is the top, so a lower number is a promotion.
    When several things change the highest priority wins: promotion/demotion, then relocation, then mutation."""
    if previous is None:
        return Assignment.MOVE_JOIN
    if previous.get("left_company"):
        return Assignment.MOVE_REJOIN
    old_level, new_level = previous.get("level"), new.get("level")
    if old_level is not None and new_level is not None and old_level != new_level:
        return Assignment.MOVE_PROMOTION if new_level < old_level else Assignment.MOVE_DEMOTION
    if previous.get("site_id") and new.get("site_id") and previous["site_id"] != new["site_id"]:
        return Assignment.MOVE_RELOCATION
    if previous.get("organization_id") != new.get("organization_id"):
        return Assignment.MOVE_MUTATION
    return ""

def refresh_assignment_labels(assignments):
    """Rebuild the code/name assignments copy from their position and employee (Assignment.build_labels) after a
    rename or code change."""
    changed = []
    for a in assignments.filter(deleted=False).select_related("employee__person", "position"):
        before = (a.code, a.name)
        a.build_labels()
        if (a.code, a.name) != before:
            changed.append(a)
    if changed:
        from apps.humancapital.models.employee_models import log_related_update
        Assignment.objects.bulk_update(changed, ["name", "code"], batch_size=500)
        log_related_update(changed[0], "Assignment", f"Refreshed the copied name/code of {len(changed)} assignment(s).",
                           {}, {"assignments": {a.pk: {"name": a.name, "code": a.code} for a in changed}})

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Assignment                                          ║
# ║  Type: Model                                               ║
# ║  Purpose: Contain assignment in the company                ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\humancapital\models\structure_models.py        ║
# ║  Created: ? by Setiadji                                    ║
# ║  Updates: Jul/1-2025 by Setiadji                           ║
# ╚════════════════════════════════════════════════════════════╝      
class Assignment(SystemLogModelMixin, GenericAbstract):
    MOVE_JOIN, MOVE_REJOIN, MOVE_PROMOTION, MOVE_DEMOTION, MOVE_RELOCATION, MOVE_MUTATION = (
        "join", "rejoin", "promotion", "demotion", "relocation", "mutation")
    MOVEMENT_CHOICES = (
        (MOVE_JOIN, _("Join")), (MOVE_REJOIN, _("Rejoin")), (MOVE_PROMOTION, _("Promotion")),
        (MOVE_DEMOTION, _("Demotion")), (MOVE_RELOCATION, _("Relocation")), (MOVE_MUTATION, _("Mutation")),
    )
    STATUS_PROBATION, STATUS_PERMANENT, STATUS_CONTRACT, STATUS_OUTSOURCED, STATUS_INTERNSHIP = (
        "probation", "permanent", "contract", "outsourced", "internship")
    EMPLOYMENT_STATUS_CHOICES = (
        (STATUS_PROBATION, _("Probation")), (STATUS_PERMANENT, _("Permanent")), (STATUS_CONTRACT, _("Contract")),
        (STATUS_OUTSOURCED, _("Outsourced")), (STATUS_INTERNSHIP, _("Internship")),
    )
    TERMINATION_CHOICES = (
        ("end_of_contract", _("End of contract")), ("resign", _("Resign")), ("retired", _("Retired")),
        ("fired", _("Fired")), ("deceased", _("Deceased")),
    )

    code = models.CharField(max_length=30, blank=True, null=True, unique=False, default="", verbose_name="Code")
    initial = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Initial")
    shortname = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Shortname")
    effective = models.DateField(null=True, blank=True, verbose_name= "Effective")
    terminated = models.DateField(null=True, blank=True, verbose_name= "Terminated")
    position = models.ForeignKey('Position', on_delete=models.CASCADE, null=True, blank=True, verbose_name="Position")
    employee = models.ForeignKey('Employee', on_delete=models.CASCADE, null=True, blank=True, verbose_name="Employee")
    title = models.ForeignKey(EmployeeTitle, on_delete=models.CASCADE, null=True, blank=True, verbose_name="Title")
    site = models.ForeignKey(Sites, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Site")
    movement_type = models.CharField(max_length=20, choices=MOVEMENT_CHOICES, blank=True, default="", db_default="", verbose_name="Movement type")
    employment_status = models.CharField(max_length=20, choices=EMPLOYMENT_STATUS_CHOICES, blank=True, default="", db_default="", verbose_name="Employment status")
    termination_reason = models.CharField(max_length=20, choices=TERMINATION_CHOICES, blank=True, default="", db_default="", verbose_name="Termination reason")

    class Meta:
        verbose_name = "Assignment"
        verbose_name_plural = "Assignments"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def build_labels(self):
        """Code and name are copied from the position and employee (refresh_assignment_labels keeps them current)."""
        if self.effective and self.position and self.employee:
            self.code = f"{self.position.code}-{self.employee.code}-{self.effective:%y%m}"
        if self.employee and self.position and getattr(self.employee, 'person', None):
            self.name = f"{self.employee.person.name}, {self.position.name}"

    def save(self, *args, **kwargs):
        self.build_labels()
        if self._state.adding and self.employee_id:
            self._fill_track_record()
        super().save(*args, **kwargs)
        self._sync_employee_status()
        if self.termination_reason and self.terminated and self.employee_id and not self.deleted and self.status == 1:
            self._employee_leaves()

    def _employee_leaves(self):
        """Leaving the company: the employee gets this last day, which ends their other seats and, once it has
        passed, makes them and their login inactive (Employee.apply_leaving). Not when they're placed again later."""
        later = Assignment.objects.filter(employee_id=self.employee_id, deleted=False, status=1,
                                          effective__gt=self.terminated).exclude(pk=self.pk)
        employee = type(self.employee).objects.get(pk=self.employee_id)  # fresh: the cached one may be stale
        if later.exists() or employee.terminated == self.terminated:
            return
        employee.terminated = self.terminated
        employee.save()

    def previous_assignment(self):
        """The employee's latest assignment with a position that started before (or on) this one."""
        qs = Assignment.objects.filter(employee_id=self.employee_id, deleted=False, position__isnull=False).exclude(pk=self.pk)
        if self.effective:
            qs = qs.filter(effective__lte=self.effective)
        return qs.select_related("position").order_by("-effective", "-pk").first()

    def _fill_track_record(self):
        """New rows: keep the previous location, carry the employment status and suggest the movement type."""
        prev = self.previous_assignment()
        if prev and not self.site_id:
            self.site_id = prev.site_id
        if not self.employment_status:
            self.employment_status = (prev.employment_status if prev and prev.employment_status and not prev.termination_reason
                                      else self.STATUS_PROBATION if self.employee.employment_status == "probation"
                                      else self.STATUS_PERMANENT)
        if not self.movement_type and self.position_id:  # a row without a position is no movement
            self.movement_type = classify_movement(
                {"level": prev.position.level if prev.position_id else None,
                 "organization_id": prev.position.organization_id if prev.position_id else None,
                 "site_id": prev.site_id, "left_company": bool(prev.termination_reason)} if prev else None,
                {"level": self.position.level if self.position_id else None,
                 "organization_id": self.position.organization_id if self.position_id else None,
                 "site_id": self.site_id})

    def _sync_employee_status(self):
        """The employee's probation flag follows their current assignment."""
        from django.utils.timezone import localdate
        today = localdate()
        current = (self.employee_id and self.employment_status and not self.deleted and self.status == 1
                   and (not self.effective or self.effective <= today) and (not self.terminated or self.terminated >= today))
        if current:
            flag = "probation" if self.employment_status == self.STATUS_PROBATION else "regular"
            employee = type(self.employee).objects.get(pk=self.employee_id)
            if employee.employment_status != flag:
                employee.employment_status = flag
                employee._save_fields(["employment_status"])

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Position                                            ║
# ║  Type: Model                                               ║
# ║  Purpose: Contain positions in the company                 ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\humancapital\models\structure_models.py        ║
# ║  Created: ? by Setiadji                                    ║
# ║  Updates: Jun/19-2025 by Setiadji                          ║
# ╚════════════════════════════════════════════════════════════╝          
class Position(SystemLogModelMixin, GenericAbstract):
    code = models.CharField(max_length=15, null=False, default="", verbose_name="Code")
    initial = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Initial")
    shortname = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Shortname")
    level = models.IntegerField(null=True, blank=True, default=None, verbose_name="Level")
    title = models.ForeignKey(EmployeeTitle, on_delete=models.CASCADE, null=True, blank=True, verbose_name="Title")
    effective = models.DateField(null=True, blank=True, verbose_name= "Effective")
    terminated = models.DateField(null=True, blank=True, verbose_name= "Terminated")
    parent = models.ForeignKey('Position', on_delete=models.SET_NULL, null=True, blank=True, related_name='children', verbose_name="Parent")
    organization = models.ForeignKey('Organization', on_delete=models.CASCADE, null=True, blank=True, verbose_name="Organization")

    class Meta:
        verbose_name = "Position"
        verbose_name_plural = "Positions"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def save(self, *args, **kwargs):
        adding = self._state.adding
        super().save(*args, **kwargs)
        if not adding:
            refresh_assignment_labels(self.assignment_set.all())  # name/code copied into its assignments

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Organization                                        ║
# ║  Type: Model                                               ║
# ║  Purpose: Contain organization in the company              ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\humancapital\models\structure_models.py        ║
# ║  Created: ? by Setiadji                                    ║
# ║  Updates: Jul/6-2025 by Setiadji                           ║
# ╚════════════════════════════════════════════════════════════╝     
class Organization(SystemLogModelMixin, GenericAbstract):
    code = models.CharField(max_length=10, null=False, default="", verbose_name="Code")
    initial = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Initial")
    shortname = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Shortname")
    type = models.ForeignKey('OrganizationType', on_delete=models.CASCADE, null=True, blank=True, verbose_name="Type")
    parent = models.ForeignKey('Organization', on_delete=models.CASCADE, null=True, blank=True, verbose_name="Parent")
    effective = models.DateField(null=True, blank=True, verbose_name= "Effective")
    terminated = models.DateField(null=True, blank=True, verbose_name= "Terminated")
    
    class Meta:
        verbose_name = "Organization"
        verbose_name_plural = "Organizations"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def get_children_tree(self):
        children = Organization.objects.filter(parent=self, deleted=False, status=1)
        return {
            'id': self.id,
            'name': self.name,
            'children': [child.get_children_tree() for child in children]
        }

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Organization Type                                   ║
# ║  Type: Model                                               ║
# ║  Purpose: Contain organization type  in the company        ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\humancapital\models\structure_models.py        ║
# ║  Created: ? by Setiadji                                    ║
# ║  Updates: ? by Setiadji                                    ║
# ╚════════════════════════════════════════════════════════════╝              
class OrganizationType(SystemLogModelMixin, GenericAbstract):
    code = models.CharField(max_length=10, null=False, default="", verbose_name="Code")
    initial = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Initial")

    class Meta:
        verbose_name = "Organization Type"
        verbose_name_plural = "Organization Types"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]
