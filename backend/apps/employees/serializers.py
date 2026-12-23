from django.db import transaction
from rest_framework import serializers

from apps.devices.models import DeviceUser
from apps.enrollment.models import FaceCapture
from apps.enrollment.services import use_capture

from .models import Department, Employee, WorkSchedule


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "name", "created_at", "updated_at"]


class WorkScheduleSerializer(serializers.ModelSerializer):
    work_days = serializers.ListField(
        child=serializers.IntegerField(min_value=0, max_value=6),
        required=False,
        help_text="Weekday numbers, 0 = Monday to 6 = Sunday.",
    )

    class Meta:
        model = WorkSchedule
        fields = "__all__"

    def validate_work_days(self, value):
        return sorted(set(value))

    def validate(self, attrs):
        for start, end in (
            ("check_in_from", "check_in_until"),
            ("check_out_from", "check_out_until"),
        ):
            values = [attrs.get(name, getattr(self.instance, name, None)) for name in (start, end)]
            if (values[0] is None) != (values[1] is None):
                raise serializers.ValidationError({end: f"Set both {start} and {end}, or neither."})
        return attrs


class EmployeeSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", default=None, read_only=True)
    schedule_name = serializers.CharField(source="schedule.name", default=None, read_only=True)
    face_capture = serializers.UUIDField(
        write_only=True,
        required=False,
        allow_null=True,
        help_text="Only when creating: `id` of a scan made with `/devices/{id}/capture-face/`. It "
        "becomes the employee's face, and the person is assigned to that device.",
    )

    class Meta:
        model = Employee
        fields = [
            "id",
            "employee_code",
            "full_name",
            "email",
            "phone",
            "job_title",
            "department",
            "department_name",
            "schedule",
            "schedule_name",
            "hire_date",
            "is_active",
            "deactivated_at",
            "created_at",
            "updated_at",
            "face_capture",
        ]
        read_only_fields = ["is_active", "deactivated_at"]

    def validate_face_capture(self, value):
        if value is None:
            return None
        if self.instance:
            raise serializers.ValidationError("A scan can only be used for a new employee.")
        captures = FaceCapture.usable().filter(created_by=self.context["request"].user)
        capture = captures.select_related("device").filter(pk=value).first()
        if capture is None:
            raise serializers.ValidationError("This scan has expired. Scan the person again.")
        return capture

    def validate(self, attrs):
        capture = attrs.get("face_capture")
        if capture:
            if not capture.device.is_active:
                raise serializers.ValidationError(
                    {"face_capture": "The device that took this scan is not active."}
                )
            used = DeviceUser.objects.filter(
                device=capture.device, device_user_id=attrs["employee_code"]
            )
            if used.exists():
                raise serializers.ValidationError(
                    {"employee_code": "This ID is or was used by another employee on this device."}
                )
        return attrs

    def update(self, instance, validated_data):
        validated_data.pop("face_capture", None)  # Null is accepted and means nothing here.
        return super().update(instance, validated_data)

    @transaction.atomic
    def create(self, validated_data):
        capture = validated_data.pop("face_capture", None)
        employee = super().create(validated_data)
        if capture:
            use_capture(employee, capture)
        return employee
