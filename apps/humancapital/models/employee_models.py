from django.db import models, transaction
from django.conf import settings
from django.core.mail import send_mail
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from apps.base.models.abstract_models import GenericAbstract
from apps.base.models.people_models import Person, Gender
from apps.base.mixins import SystemLogModelMixin

def log_related_update(obj, feature, description, old, new):
    """Activity log for a related-record update written without save() (which SystemLogModelMixin logs itself)."""
    from apps.base.services.system_log_service import SystemLogService, get_changes
    from apps.base.models.system_log_models import LogAction
    SystemLogService.log(action=LogAction.UPDATE, module='Human Capital', feature=feature, obj=obj, description=description,
                         old_data=old, new_data=new, metadata={'changes': get_changes(old, new)}, log_type='SYSTEM')


class Employee(SystemLogModelMixin, GenericAbstract):
    EMPLOYMENT_REGULAR = 'regular'
    EMPLOYMENT_PROBATION = 'probation'
    EMPLOYMENT_STATUS_CHOICES = (
        (EMPLOYMENT_REGULAR, _('Regular')),
        (EMPLOYMENT_PROBATION, _('Probation')),
    )
    person = models.OneToOneField(Person, on_delete=models.CASCADE, null=True, blank=True, verbose_name='Person')
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='employee',
        verbose_name='User',
        db_column='user_id'
    )
    # Email field: prefer explicit email on Employee to drive automatic User creation.
    # Kept nullable for migration safety; application enforces presence on create.
    email = models.EmailField(max_length=254, null=True, blank=True, verbose_name='Email')
    code = models.CharField(max_length=10, null=False, default="", verbose_name='Code')
    employee_level = models.ForeignKey(
        'EmployeeLevel',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='employees',
        verbose_name='Employee Level',
    )
    hired = models.DateField(null=True, blank=True, verbose_name='Hired')
    terminated = models.DateField(null=True, blank=True, verbose_name='Terminated')
    employment_status = models.CharField(
        max_length=12,
        choices=EMPLOYMENT_STATUS_CHOICES,
        default=EMPLOYMENT_REGULAR,
        verbose_name=_('Employment status'),
    )

    class Meta:
        verbose_name = 'Employee'
        verbose_name_plural = 'Employees'
        ordering = ('name',)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # Ensure name derived from person if not provided
        if not self.name and self.person:
            self.name = f"{self.person.name}"

        # If creating new Employee, enforce email and auto-create User+Profile inside a transaction
        is_create = self.pk is None
        if is_create:
            if not getattr(self, 'email', None):
                raise ValueError('Email is required when creating Employee')
            with transaction.atomic():
                super().save(*args, **kwargs)
                # create_user_account will set the user field without triggering recursive save
                self.create_user_account(send_email=True)
        else:
            before = type(self).objects.filter(pk=self.pk).values('status', 'terminated', 'email', 'deleted').first()
            with transaction.atomic():
                super().save(*args, **kwargs)
                if before:
                    self._update_related(before)

    def _update_related(self, before):
        """Keep related records in step after an update: leaving ends the seats and switches the login off,
        rehiring switches it back on, a deleted employee loses the login, a changed email moves to the login,
        and the assignments' copied name/code follow."""
        from apps.humancapital.models.structure_models import refresh_assignment_labels
        today = timezone.localdate()
        refresh_assignment_labels(self.assignment_set.all())
        if self.deleted and not before['deleted']:
            self.set_login_active(False)
        elif before['status'] != 1 and self.status == 1:  # reactivated (rehired)
            if self.terminated and self.terminated < today:
                self.terminated = None
                self._save_fields(['terminated'])
            self.set_login_active(True)
        elif (before['status'] == 1 and self.status != 1) or (self.terminated and self.terminated != before['terminated']):
            self.apply_leaving(self.terminated or today)
        if self.email and (self.email or '').lower() != (before['email'] or '').lower():
            self._move_login_email(before['email'])

    def apply_leaving(self, last_day):
        """The employee leaves after last_day: their seats end that day (later ones are cancelled). Once the day
        has passed, or when deactivated, the employee is inactive with that end date and the login is switched off.
        A future last day is finished by the close_leavers command."""
        from apps.humancapital.models.structure_models import Assignment
        for a in Assignment.objects.filter(employee=self, deleted=False, status=1).filter(
                Q(terminated__isnull=True) | Q(terminated__gt=last_day)):
            if a.effective and a.effective > last_day:
                a.status = 0  # hasn't started yet: cancelled
            else:
                a.terminated = last_day
            a.save()
        if self.status == 1 and last_day >= timezone.localdate():
            return
        self.status, self.terminated = 0, self.terminated or last_day
        self._save_fields(['status', 'terminated'])
        self.set_login_active(False)

    def _save_fields(self, fields):
        """Save without re-running the cascade above; SystemLogModelMixin still logs the change."""
        super(Employee, self).save(update_fields=fields)

    def set_login_active(self, active):
        if not self.user_id:
            return
        if get_user_model().objects.filter(pk=self.user_id).exclude(is_active=active).update(is_active=active):
            log_related_update(self, 'Employee Login',
                               f"{'Activated' if active else 'Deactivated'} the login of employee '{self.name}' (user ID {self.user_id}).",
                               {'is_active': not active}, {'is_active': active})

    def _move_login_email(self, old_email):
        """The login keeps the employee's email; its username follows when it was the old email (auto-created logins)."""
        if not self.user_id:
            return
        User = get_user_model()
        user = User.objects.filter(pk=self.user_id).first()
        if not user or User.objects.filter(username__iexact=self.email).exclude(pk=user.pk).exists():
            return
        changes = {'email': self.email}
        if old_email and user.username.lower() == old_email.lower():
            changes['username'] = self.email
        User.objects.filter(pk=user.pk).update(**changes)
        log_related_update(self, 'Employee Login', f"Moved the login of employee '{self.name}' to the new email.",
                           {k: getattr(user, k) for k in changes}, changes)

    def create_user_account(self, email=None, password=None, send_email=True):
        """Create linked User and rely on existing UserProfile signal.

        This method will:
        - validate email
        - create User with username=email
        - set a random first-login password (same generator as User Access) unless one is given
        - link `user` to created user
        - update user.userprofile.person to this.employee.person
        - schedule notification email to be sent after commit

        Raises exceptions on failure to allow caller to rollback transaction.
        """
        # Prefer explicit email provided or Employee.email, fallback to EmailContact
        if not email:
            email = getattr(self, 'email', None)
        if not email and self.person:
            from apps.base.models.contact_models import EmailContact
            emails = EmailContact.objects.filter(person=self.person)
            email = emails.first().email if emails.exists() else None

        if not email:
            raise ValueError("Employee must have an email to create user account")

        User = get_user_model()
        if User.objects.filter(username=email).exists():
            raise ValueError("User with this username/email already exists")

        with transaction.atomic():
            user = User.objects.create(username=email, email=email)  # signal: must change password on first login
            if not password:
                from apps.base.utils.authentication_utils import generate_initial_password
                password = generate_initial_password(user)
            user.set_password(password)
            user.save()

            # link without invoking Employee.save() to avoid recursion
            if self.pk:
                type(self).objects.filter(pk=self.pk).update(user=user)
                self.user = user  # keep this instance in step, or its next save() would unlink the login
            else:
                # if not saved yet, assign and let caller persist
                self.user = user

            # ensure UserProfile.person is set (post_save signal creates profile)
            from apps.base.models.userprofile_models import UserProfile
            profile, created = UserProfile.objects.get_or_create(user=user, defaults={"person": self.person or None})
            if not created and self.person:
                profile.person = self.person
                profile.save()

            # send email notification after successful commit
            if send_email:
                def _send():
                    from apps.base.services.security_notification_service import send_user_created_notification
                    try:
                        send_user_created_notification(None, user, raw_password=password)
                    except Exception:
                        import logging
                        logging.exception('Failed to send account creation email to %s', email)

                transaction.on_commit(_send)

            return user


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: EmployeeTitle                                       ║
# ║  Type: Model                                               ║
# ║  Purpose: Contain title of employee like Staff, Manager    ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\humancapital\models\employee_models.py         ║
# ║  Created: ? by Setiadji                                    ║
# ║  Updates: May/23-2025 by Setiadji                          ║
# ╚════════════════════════════════════════════════════════════╝                
class EmployeeTitle(SystemLogModelMixin, GenericAbstract):
    code = models.CharField(max_length=10, null=False, default='', verbose_name='Code')
    initial = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name='Initial')
    shortname = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name='Shortname')

    class Meta:
        verbose_name = 'Employee Title'
        verbose_name_plural = 'Employee Titles'
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]
    # May/23-2025
    def __str__(self):
        return self.name


class EmployeeLevel(GenericAbstract):
    code = models.CharField(max_length=10, null=False, default='', verbose_name='Code')
    initial = models.CharField(max_length=50, null=True, blank=True, default='', verbose_name='Initial')
    shortname = models.CharField(max_length=50, null=True, blank=True, default='', verbose_name='Shortname')
    sort_rank = models.PositiveSmallIntegerField(
        default=0,
        verbose_name='Rank',
        help_text='Higher = more senior (used for ordering and cascade rules).',
    )

    class Meta:
        verbose_name = 'Employee Level'
        verbose_name_plural = 'Employee Levels'
        ordering = ('sort_rank', 'name')
        permissions = [
            ('soft_delete', 'Can delete items'),
            ('soft_restore', 'Can restore deleted items'),
        ]

    def __str__(self):
        return self.name
