from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.employees.models import Employee

from .models import AttendanceDevice, DeviceSyncLog, DeviceUser

CONNECTION_FIELDS = {
    "transport", "host", "sdk_port", "http_port", "use_https", "username", "password", "is_active",
}  # fmt: skip


class DeviceSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        max_length=63,
        trim_whitespace=False,
        style={"input_type": "password"},
        help_text="Stored encrypted and never returned.",
    )

    class Meta:
        model = AttendanceDevice
        fields = [
            "id",
            "name",
            "location",
            "model_name",
            "serial_number",
            "firmware",
            "transport",
            "host",
            "sdk_port",
            "http_port",
            "use_https",
            "username",
            "password",
            "timezone",
            "clock_is_utc",
            "direction_mode",
            "is_active",
            "status",
            "last_error",
            "last_seen_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "model_name", "serial_number", "firmware", "status", "last_error", "last_seen_at",
        ]  # fmt: skip

    def validate(self, attrs):
        # Otherwise a stored password could be sent to a server of the caller's choosing.
        if self.instance and "password" not in attrs:
            changed = [
                name
                for name in ("host", "username")
                if name in attrs and attrs[name] != getattr(self.instance, name)
            ]
            if changed:
                raise serializers.ValidationError(
                    {"password": "Enter the password again when changing the host or user name."}
                )
        return attrs

    def update(self, instance, validated_data):
        if CONNECTION_FIELDS & validated_data.keys():
            instance.status, instance.last_error = AttendanceDevice.Status.UNKNOWN, ""
        return super().update(instance, validated_data)


class SyncLogSerializer(serializers.ModelSerializer):
    device_name = serializers.CharField(source="device.name", read_only=True)

    class Meta:
        model = DeviceSyncLog
        fields = [
            "id",
            "device",
            "device_name",
            "trigger",
            "status",
            "range_start",
            "range_end",
            "events_fetched",
            "events_created",
            "events_failed",
            "error",
            "created_at",
            "started_at",
            "finished_at",
        ]


class DeviceStatusSerializer(serializers.ModelSerializer):
    last_sync = serializers.SerializerMethodField()

    class Meta:
        model = AttendanceDevice
        fields = [
            "id",
            "status",
            "last_error",
            "last_seen_at",
            "listener_heartbeat_at",
            "event_cursor",
            "last_sync",
        ]

    @extend_schema_field(SyncLogSerializer(allow_null=True))
    def get_last_sync(self, device):
        log = device.sync_logs.first()
        return SyncLogSerializer(log).data if log else None


class ConnectionTestSerializer(serializers.Serializer):
    ok = serializers.BooleanField()
    error = serializers.CharField(allow_blank=True)
    device_time = serializers.DateTimeField(allow_null=True)
    clock_drift_seconds = serializers.IntegerField(
        allow_null=True, help_text="Large values mean a wrong device clock or `timezone`."
    )
    device = DeviceSerializer()


class DeviceSyncResultSerializer(serializers.Serializer):
    queued_people = serializers.IntegerField()
    sync_log = SyncLogSerializer()


class DeviceUserSerializer(serializers.ModelSerializer):
    employee_code = serializers.CharField(source="employee.employee_code", read_only=True)
    employee_name = serializers.CharField(source="employee.full_name", read_only=True)
    device_name = serializers.CharField(source="device.name", read_only=True)

    class Meta:
        model = DeviceUser
        fields = [
            "id",
            "device",
            "device_name",
            "employee",
            "employee_code",
            "employee_name",
            "device_user_id",
            "status",
            "message",
            "requested_at",
            "synced_at",
        ]


class AssignEmployeeSerializer(serializers.Serializer):
    employee = serializers.PrimaryKeyRelatedField(queryset=Employee.objects.filter(is_active=True))
    device_user_id = serializers.CharField(
        required=False,
        max_length=30,
        validators=DeviceUser._meta.get_field("device_user_id").validators,
        help_text="Person ID on the device. Defaults to the employee code. Give the existing ID "
        "when the person is already enrolled on the device.",
    )

    def validate(self, attrs):
        device, employee = self.context["device"], attrs["employee"]
        user_id = attrs.get("device_user_id") or employee.employee_code
        current = DeviceUser.objects.filter(device=device, employee=employee).first()
        if current and "device_user_id" in attrs and current.device_user_id != user_id:
            raise serializers.ValidationError(
                {"device_user_id": f"The employee already has ID {current.device_user_id} here."}
            )
        if (
            not current
            and DeviceUser.objects.filter(device=device, device_user_id=user_id).exists()
        ):
            raise serializers.ValidationError(
                {"device_user_id": "This ID is or was used by another employee on this device."}
            )
        return attrs
