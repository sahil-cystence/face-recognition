import json
from datetime import timedelta

from rest_framework import serializers

from apps.devices.models import AttendanceDevice
from integrations.dahua import base
from integrations.dahua.redact import redact

from .models import AttendanceRecord, AuthMethod, DeviceEvent, Direction

MAX_SYNC_DAYS = 31


class AttendanceRecordSerializer(serializers.ModelSerializer):
    employee_code = serializers.CharField(source="employee.employee_code", read_only=True)
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    department = serializers.IntegerField(
        source="employee.department_id", read_only=True, allow_null=True
    )
    device_name = serializers.CharField(source="device.name", read_only=True)

    class Meta:
        model = AttendanceRecord
        fields = [
            "id",
            "employee",
            "employee_code",
            "employee_name",
            "department",
            "device",
            "device_name",
            "occurred_at",
            "attendance_date",
            "direction",
            "auth_method",
            "event",
        ]


class DeviceEventSerializer(serializers.ModelSerializer):
    device_name = serializers.CharField(source="device.name", read_only=True)
    employee_name = serializers.CharField(
        source="employee.full_name", read_only=True, default=None, allow_null=True
    )

    class Meta:
        model = DeviceEvent
        fields = [
            "id",
            "device",
            "device_name",
            "source",
            "occurred_at",
            "received_at",
            "device_user_id",
            "card_number",
            "employee",
            "employee_name",
            "auth_method",
            "method_code",
            "outcome",
            "error_code",
            "direction",
            "door",
            "record_number",
            "processing",
        ]


class DeviceEventDetailSerializer(DeviceEventSerializer):
    class Meta(DeviceEventSerializer.Meta):
        fields = [*DeviceEventSerializer.Meta.fields, "raw"]


class IncomingEventSerializer(serializers.Serializer):
    occurred_at = serializers.DateTimeField(help_text="ISO 8601 with a UTC offset.")
    device_user_id = serializers.CharField(max_length=64, allow_blank=True, default="")
    card_number = serializers.CharField(max_length=64, allow_blank=True, default="")
    auth_method = serializers.ChoiceField(choices=AuthMethod.choices)
    method_code = serializers.IntegerField(
        default=-1, min_value=-1, max_value=9999, help_text="The device's own code, if known."
    )
    success = serializers.BooleanField()
    error_code = serializers.IntegerField(default=0, min_value=0, max_value=2**31 - 1)
    direction = serializers.ChoiceField(choices=Direction.choices, default=Direction.UNSPECIFIED)
    door = serializers.IntegerField(default=0, min_value=0, max_value=1000)
    record_number = serializers.IntegerField(
        allow_null=True, default=None, min_value=0, max_value=2**63 - 1
    )
    raw = serializers.DictField(default=dict, help_text="Original data; passwords are dropped.")

    def validate_raw(self, value):
        if "\\u0000" in json.dumps(value):  # PostgreSQL cannot store NUL in JSON.
            raise serializers.ValidationError("Must not contain NUL characters.")
        return value

    def to_event(self, data):
        return base.AccessEvent(
            occurred_at=data["occurred_at"],
            user_id=data["device_user_id"],
            card_number=data["card_number"],
            auth_method=base.AuthMethod(data["auth_method"]),
            method_code=data["method_code"],
            success=data["success"],
            error_code=data["error_code"],
            direction=base.Direction(data["direction"]),
            door=data["door"],
            record_number=data["record_number"],
            raw=redact(data["raw"]),
        )


class IngestSerializer(serializers.Serializer):
    device = serializers.PrimaryKeyRelatedField(
        queryset=AttendanceDevice.objects.filter(is_active=True)
    )
    events = IncomingEventSerializer(many=True, allow_empty=False, max_length=500)


class IngestResultSerializer(serializers.Serializer):
    received = serializers.IntegerField()
    created = serializers.IntegerField(help_text="New events; the rest were already known.")
    recorded = serializers.IntegerField(help_text="Events that became attendance records.")


class HistorySyncSerializer(serializers.Serializer):
    device = serializers.PrimaryKeyRelatedField(
        queryset=AttendanceDevice.objects.filter(is_active=True)
    )
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()

    def validate(self, attrs):
        if attrs["end"] <= attrs["start"]:
            raise serializers.ValidationError({"end": "Must be after start."})
        if attrs["end"] - attrs["start"] > timedelta(days=MAX_SYNC_DAYS):
            raise serializers.ValidationError(
                {"end": f"Request at most {MAX_SYNC_DAYS} days at a time."}
            )
        return attrs


class DailySummarySerializer(serializers.Serializer):
    employee = serializers.IntegerField()
    employee_code = serializers.CharField()
    employee_name = serializers.CharField()
    department = serializers.IntegerField(allow_null=True)
    department_name = serializers.CharField(allow_null=True)
    date = serializers.DateField()
    is_work_day = serializers.BooleanField()
    status = serializers.ChoiceField(
        choices=["present", "incomplete", "absent", "day_off"],
        help_text="`incomplete`: a check-in or a check-out is missing.",
    )
    check_in = serializers.DateTimeField(allow_null=True)
    check_out = serializers.DateTimeField(allow_null=True)
    worked_minutes = serializers.IntegerField(
        allow_null=True, help_text="From first check-in to last check-out, breaks included."
    )
    late_minutes = serializers.IntegerField()
    early_leave_minutes = serializers.IntegerField()
    punches = serializers.IntegerField()


class MonthlySummarySerializer(serializers.Serializer):
    employee = serializers.IntegerField()
    employee_code = serializers.CharField()
    employee_name = serializers.CharField()
    department = serializers.IntegerField(allow_null=True)
    department_name = serializers.CharField(allow_null=True)
    month = serializers.CharField()
    work_days = serializers.IntegerField(help_text="Scheduled days so far in this month.")
    present_days = serializers.IntegerField(help_text="Days with any punch.")
    absent_days = serializers.IntegerField()
    incomplete_days = serializers.IntegerField()
    late_days = serializers.IntegerField()
    late_minutes = serializers.IntegerField()
    early_leave_minutes = serializers.IntegerField()
    worked_minutes = serializers.IntegerField()


class SummaryQuerySerializer(serializers.Serializer):
    employee = serializers.IntegerField(required=False)
    department = serializers.IntegerField(required=False)
    device = serializers.IntegerField(
        required=False, help_text="Only employees assigned to this device."
    )


class DailyQuerySerializer(SummaryQuerySerializer):
    date = serializers.DateField(required=False, help_text="Defaults to today.")


class MonthlyQuerySerializer(SummaryQuerySerializer):
    month = serializers.RegexField(
        r"^[0-9]{4}-(0[1-9]|1[0-2])\Z", required=False, help_text="YYYY-MM. Defaults to this month."
    )
