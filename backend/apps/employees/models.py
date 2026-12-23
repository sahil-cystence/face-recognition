from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models

# Doubles as the default person ID on devices: NetSDK allows 31 characters, device menus 30.
employee_code_validator = RegexValidator(
    r"^[A-Za-z0-9_-]{1,30}$", "Use 1-30 letters, digits, hyphens or underscores."
)


class Department(models.Model):
    name = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


def default_work_days():
    return [0, 1, 2, 3, 4]


def validate_work_days(value):
    if not isinstance(value, list) or not all(type(d) is int and 0 <= d <= 6 for d in value):
        raise ValidationError("Provide a list of weekday numbers, 0 (Monday) to 6 (Sunday).")


class WorkSchedule(models.Model):
    """Working hours in the device's local time. An end before the start means a night shift."""

    name = models.CharField(max_length=100, unique=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    work_days = models.JSONField(default=default_work_days, validators=[validate_work_days])
    late_grace_minutes = models.PositiveSmallIntegerField(default=0)
    day_starts_at = models.TimeField(
        default="00:00",
        help_text="Punches before this time belong to the previous day. "
        "Set it between two shifts, e.g. 12:00 for a 22:00-06:00 night shift.",
    )
    # Used by devices whose direction mode is "schedule".
    check_in_from = models.TimeField(null=True, blank=True)
    check_in_until = models.TimeField(null=True, blank=True)
    check_out_from = models.TimeField(null=True, blank=True)
    check_out_until = models.TimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                name="schedule_check_in_window_complete",
                condition=models.Q(check_in_from__isnull=True, check_in_until__isnull=True)
                | models.Q(check_in_from__isnull=False, check_in_until__isnull=False),
            ),
            models.CheckConstraint(
                name="schedule_check_out_window_complete",
                condition=models.Q(check_out_from__isnull=True, check_out_until__isnull=True)
                | models.Q(check_out_from__isnull=False, check_out_until__isnull=False),
            ),
        ]

    def __str__(self):
        return self.name


class Employee(models.Model):
    employee_code = models.CharField(
        max_length=30, unique=True, validators=[employee_code_validator]
    )
    full_name = models.CharField(max_length=100)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=32, blank=True)
    job_title = models.CharField(max_length=100, blank=True)
    department = models.ForeignKey(
        Department, null=True, blank=True, on_delete=models.PROTECT, related_name="employees"
    )
    schedule = models.ForeignKey(
        WorkSchedule, null=True, blank=True, on_delete=models.PROTECT, related_name="employees"
    )
    hire_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    deactivated_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["employee_code"]
        indexes = [models.Index(fields=["is_active", "department"])]

    def __str__(self):
        return f"{self.employee_code} {self.full_name}"
