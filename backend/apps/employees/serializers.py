from rest_framework import serializers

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
        ]
        read_only_fields = ["is_active", "deactivated_at"]
