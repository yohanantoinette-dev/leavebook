from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeBoundary, RangeOperators
from django.db import models
from django.db.models import F, Func, Q


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **fields):
        user = self.model(email=self.normalize_email(email).lower(), **fields)
        user.set_password(password)
        user.save(using=self._db)
        return user


class User(AbstractBaseUser):
    class Role(models.TextChoices):
        EMPLOYEE = "employee"
        MANAGER = "manager"

    email = models.EmailField(unique=True)
    name = models.CharField(max_length=100)
    role = models.CharField(max_length=10, choices=Role.choices)
    # The one person who decides this employee's requests.
    manager = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="reports"
    )
    annual_allowance = models.PositiveSmallIntegerField(default=22)
    is_active = models.BooleanField(default=True)

    objects = UserManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]

    class Meta:
        constraints = [
            models.CheckConstraint(
                name="employee_has_manager",
                condition=Q(role="manager") | Q(manager__isnull=False),
            ),
        ]

    def __str__(self):
        return self.name


class LeaveRequest(models.Model):
    class Type(models.TextChoices):
        ANNUAL = "annual"
        SICK = "sick"
        UNPAID = "unpaid"

    class Status(models.TextChoices):
        PENDING = "pending"
        APPROVED = "approved"
        REJECTED = "rejected"
        CANCELLED = "cancelled"

    # Statuses that hold the dates and, for annual leave, the balance.
    ACTIVE = [Status.PENDING, Status.APPROVED]

    employee = models.ForeignKey(User, on_delete=models.PROTECT, related_name="leave_requests")
    leave_type = models.CharField(max_length=10, choices=Type.choices)
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField()
    # True from the moment a manager decides until the employee opens the request.
    decision_unread = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                name="end_not_before_start", condition=Q(end_date__gte=F("start_date"))
            ),
            # Safety net under the application check: PostgreSQL itself refuses two active
            # requests from the same person that share a day.
            ExclusionConstraint(
                name="no_overlapping_active_requests",
                expressions=[
                    ("employee", RangeOperators.EQUAL),
                    (
                        Func(
                            "start_date",
                            "end_date",
                            RangeBoundary(inclusive_lower=True, inclusive_upper=True),
                            function="daterange",
                            output_field=DateRangeField(),
                        ),
                        RangeOperators.OVERLAPS,
                    ),
                ],
                condition=Q(status__in=["pending", "approved"]),
            ),
        ]


class RequestEvent(models.Model):
    """What happened to a request, by whom and when. Rows are only ever added."""

    class Action(models.TextChoices):
        SUBMITTED = "submitted"
        APPROVED = "approved"
        REJECTED = "rejected"
        CANCELLED = "cancelled"

    request = models.ForeignKey(LeaveRequest, on_delete=models.CASCADE, related_name="history")
    actor = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    action = models.CharField(max_length=10, choices=Action.choices)
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField()

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(
                name="rejection_has_note", condition=~Q(action="rejected") | ~Q(note="")
            ),
        ]
