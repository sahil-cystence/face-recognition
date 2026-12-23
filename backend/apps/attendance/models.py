from django.db import models

from apps.devices.models import AttendanceDevice
from apps.employees.models import Employee


class AuthMethod(models.TextChoices):
    FACE = "face", "Face"
    CARD = "card", "Card"
    PIN = "pin", "PIN"
    MIXED = "mixed", "Face, card or PIN (the device did not say which)"
    OTHER = "other", "Other (remote unlock, exit button, ...)"


class Direction(models.TextChoices):
    IN = "in", "Check-in"
    OUT = "out", "Check-out"
    UNSPECIFIED = "unspecified", "Not specified"


class DeviceEvent(models.Model):
    """Every unlock attempt a device reported, successful or not. The audit source of attendance."""

    class Outcome(models.TextChoices):
        SUCCESS = "success", "Authentication succeeded"
        FAILURE = "failure", "Authentication failed"

    class Source(models.TextChoices):
        REALTIME = "realtime", "Received live"
        HISTORY = "history", "Read from the device's records"
        BRIDGE = "bridge", "Pushed through the ingestion API"

    class Processing(models.TextChoices):
        RECORDED = "recorded", "Attendance recorded"
        FAILED_AUTH = "failed_auth", "Authentication failed"
        NOT_ATTENDANCE = "not_attendance", "Not a face, card or PIN punch"
        UNKNOWN_USER = "unknown_user", "The person ID is not mapped to an employee"
        REPEATED = "repeated", "Repeats a punch made moments before"
        INVALID_TIME = "invalid_time", "The device clock is ahead of real time"

    device = models.ForeignKey(AttendanceDevice, on_delete=models.PROTECT, related_name="events")
    dedup_key = models.CharField(max_length=64)
    source = models.CharField(max_length=10, choices=Source.choices)
    occurred_at = models.DateTimeField()
    device_user_id = models.CharField(max_length=64, blank=True)
    card_number = models.CharField(max_length=64, blank=True)
    employee = models.ForeignKey(
        Employee, null=True, blank=True, on_delete=models.PROTECT, related_name="device_events"
    )
    auth_method = models.CharField(max_length=5, choices=AuthMethod.choices)
    method_code = models.IntegerField(help_text="The unlock method exactly as the device sent it.")
    outcome = models.CharField(max_length=7, choices=Outcome.choices)
    error_code = models.IntegerField(default=0)
    direction = models.CharField(
        max_length=11, choices=Direction.choices, default=Direction.UNSPECIFIED
    )
    door = models.IntegerField(default=0)
    record_number = models.BigIntegerField(null=True, blank=True)
    processing = models.CharField(max_length=14, choices=Processing.choices)
    raw = models.JSONField(default=dict, help_text="The device's data, without passwords.")
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-occurred_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["device", "dedup_key"], name="uniq_device_event")
        ]
        indexes = [
            models.Index(fields=["-occurred_at"]),
            models.Index(fields=["device", "-occurred_at"]),
            models.Index(
                fields=["-occurred_at"],
                condition=models.Q(outcome="failure"),
                name="failed_events_by_time",
            ),
            models.Index(
                fields=["device", "device_user_id"],
                condition=models.Q(processing="unknown_user"),
                name="unknown_user_events",
            ),
        ]


class AttendanceRecord(models.Model):
    """One accepted punch. Created only by `services.ingest_event`."""

    event = models.OneToOneField(DeviceEvent, on_delete=models.PROTECT, related_name="attendance")
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="attendance")
    device = models.ForeignKey(AttendanceDevice, on_delete=models.PROTECT, related_name="+")
    occurred_at = models.DateTimeField()
    attendance_date = models.DateField(help_text="Working day in the device's local time.")
    direction = models.CharField(max_length=11, choices=Direction.choices)
    auth_method = models.CharField(max_length=5, choices=AuthMethod.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-occurred_at", "-id"]
        indexes = [
            models.Index(fields=["employee", "occurred_at"]),
            models.Index(fields=["attendance_date", "employee"]),
            models.Index(fields=["device", "-occurred_at"]),
        ]
