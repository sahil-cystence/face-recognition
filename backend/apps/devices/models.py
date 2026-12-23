import re
import zoneinfo

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, validate_ipv46_address
from django.db import models
from django.utils import timezone

from apps.common.crypto import decrypt, encrypt
from apps.employees.models import Employee, employee_code_validator


def validate_host(value):
    try:
        validate_ipv46_address(value)
    except ValidationError:
        label = r"(?!-)[A-Za-z0-9-]{1,63}(?<!-)"
        if not re.fullmatch(rf"{label}(\.{label})*", value) or re.fullmatch(r"[\d.]+", value):
            raise ValidationError("Enter a valid IP address or host name.") from None


def validate_timezone(value):
    if value not in zoneinfo.available_timezones():
        raise ValidationError("Enter a valid IANA time zone, e.g. Asia/Karachi.")


def default_timezone():
    return settings.ATTENDANCE_TIME_ZONE


PORT_VALIDATORS = [MinValueValidator(1), MaxValueValidator(65535)]


class AttendanceDevice(models.Model):
    class Transport(models.TextChoices):
        NETSDK = "netsdk", "Dahua NetSDK (real-time push)"
        CGI = "cgi", "HTTP CGI (polling)"

    class DirectionMode(models.TextChoices):
        UNSPECIFIED = "unspecified", "Single device: first punch in, last punch out"
        ENTRY = "entry", "Entry device: every punch is a check-in"
        EXIT = "exit", "Exit device: every punch is a check-out"
        DEVICE = "device", "Use the direction the device reports"
        SCHEDULE = "schedule", "Use the employee's schedule windows"

    class Status(models.TextChoices):
        UNKNOWN = "unknown", "Not checked yet"
        ONLINE = "online", "Online"
        OFFLINE = "offline", "Offline"
        # Background jobs stop here, because Dahua locks an account after a few bad logins.
        AUTH_FAILED = "auth_failed", "Login rejected; correct the credentials"

    name = models.CharField(max_length=100, unique=True)
    location = models.CharField(max_length=200, blank=True)
    model_name = models.CharField(max_length=64, blank=True)
    serial_number = models.CharField(max_length=64, blank=True)
    firmware = models.CharField(max_length=128, blank=True)

    transport = models.CharField(max_length=10, choices=Transport.choices, default=Transport.NETSDK)
    host = models.CharField(max_length=253, validators=[validate_host])
    sdk_port = models.PositiveIntegerField(default=37777, validators=PORT_VALIDATORS)
    http_port = models.PositiveIntegerField(default=80, validators=PORT_VALIDATORS)
    use_https = models.BooleanField(default=False)
    username = models.CharField(max_length=63)
    password_encrypted = models.TextField(editable=False)

    timezone = models.CharField(
        max_length=64, default=default_timezone, validators=[validate_timezone]
    )
    clock_is_utc = models.BooleanField(
        default=False,
        help_text="Set when the device reports zone-less timestamps in UTC instead of local time.",
    )
    direction_mode = models.CharField(
        max_length=12, choices=DirectionMode.choices, default=DirectionMode.UNSPECIFIED
    )
    is_active = models.BooleanField(default=True)

    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.UNKNOWN, editable=False
    )
    last_error = models.CharField(max_length=300, blank=True, editable=False)
    last_seen_at = models.DateTimeField(null=True, editable=False)
    listener_heartbeat_at = models.DateTimeField(null=True, editable=False)
    # Newest event already pulled, on the device's own clock. Only a complete pull advances it.
    event_cursor = models.DateTimeField(null=True, editable=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def password(self):
        return decrypt(self.password_encrypted).decode()

    @password.setter
    def password(self, value):
        self.password_encrypted = encrypt(value).decode()

    @property
    def zone(self):
        return zoneinfo.ZoneInfo(self.timezone)

    def mark(self, status, error=""):
        """Store the connection state without touching `updated_at` or concurrent edits."""
        values = {"status": status, "last_error": error[:300]}
        if status == self.Status.ONLINE:
            values["last_seen_at"] = timezone.now()
        type(self).objects.filter(pk=self.pk).update(**values)
        for name, value in values.items():
            setattr(self, name, value)


class SyncState(models.Model):
    """Desired state of something on a device, and whether the device has it yet."""

    class Status(models.TextChoices):
        PENDING = "pending", "Waiting to be written to the device"
        SYNCED = "synced", "On the device"
        FAILED = "failed", "Rejected by the device"
        REMOVING = "removing", "Waiting to be removed from the device"
        REMOVED = "removed", "Removed from the device"

    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    message = models.CharField(max_length=300, blank=True)
    requested_at = models.DateTimeField(default=timezone.now)
    synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True

    def request(self, status):
        self.status, self.message, self.requested_at = status, "", timezone.now()
        self.save(update_fields=["status", "message", "requested_at"])

    def finish(self, status, message=""):
        """Store an outcome, unless a newer request arrived while the device was busy."""
        values = {"status": status, "message": message[:300]}
        if status == self.Status.SYNCED:
            values["synced_at"] = timezone.now()
        type(self).objects.filter(pk=self.pk, requested_at=self.requested_at).update(**values)
        for name, value in values.items():
            setattr(self, name, value)


class DeviceUser(SyncState):
    """Maps a person ID on one device to an employee.

    Rows survive removal so that records fetched later still resolve, and so that an ID is never
    reused for someone else.
    """

    device = models.ForeignKey(AttendanceDevice, on_delete=models.PROTECT, related_name="users")
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="device_users")
    device_user_id = models.CharField(max_length=30, validators=[employee_code_validator])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["device_user_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["device", "device_user_id"], name="uniq_device_user_id"
            ),
            models.UniqueConstraint(fields=["device", "employee"], name="uniq_device_employee"),
        ]
        indexes = [models.Index(fields=["status"])]


class DeviceSyncLog(models.Model):
    """One historical attendance synchronization run."""

    class Trigger(models.TextChoices):
        MANUAL = "manual", "Requested through the API"
        SCHEDULED = "scheduled", "Periodic job"
        RECONNECT = "reconnect", "Listener catching up after (re)connecting"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    device = models.ForeignKey(AttendanceDevice, on_delete=models.CASCADE, related_name="sync_logs")
    trigger = models.CharField(max_length=10, choices=Trigger.choices)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    range_start = models.DateTimeField(
        null=True, blank=True, help_text="Empty: continue after the last synchronized event."
    )
    range_end = models.DateTimeField(null=True, blank=True)
    events_fetched = models.PositiveIntegerField(default=0)
    events_created = models.PositiveIntegerField(default=0)
    events_failed = models.PositiveIntegerField(default=0)
    error = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["device", "status"])]
