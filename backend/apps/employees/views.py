from django.db import transaction
from django.db.models import ProtectedError
from django.utils import timezone
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.audit.services import AuditedMixin, record
from apps.common.api import Conflict
from apps.enrollment.services import refresh_person, remove_from_all_devices

from .models import Department, Employee, WorkSchedule
from .serializers import DepartmentSerializer, EmployeeSerializer, WorkScheduleSerializer


class ReferenceDataViewSet(AuditedMixin, viewsets.ModelViewSet):
    """Small lookup tables that can only be deleted while unused."""

    write_roles = {Role.ADMIN, Role.HR}
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    search_fields = ["name"]
    ordering_fields = ["name", "created_at"]

    def perform_destroy(self, instance):
        try:
            with transaction.atomic():  # A refused deletion must not leave an audit entry.
                action = f"{instance._meta.model_name}.delete"
                record(self.request, action, instance, name=instance.name)
                instance.delete()
        except ProtectedError as exc:
            raise Conflict("Employees still use this entry; reassign them first.") from exc


@extend_schema(tags=["Departments"])
@extend_schema_view(
    list=extend_schema(summary="List departments"),
    retrieve=extend_schema(summary="Get a department"),
    create=extend_schema(summary="Create a department"),
    partial_update=extend_schema(summary="Rename a department"),
    destroy=extend_schema(
        summary="Delete a department", description="Fails with 409 while employees belong to it."
    ),
)
class DepartmentViewSet(ReferenceDataViewSet):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer


@extend_schema(tags=["Work schedules"])
@extend_schema_view(
    list=extend_schema(summary="List work schedules"),
    retrieve=extend_schema(summary="Get a work schedule"),
    create=extend_schema(
        summary="Create a work schedule",
        description="Times are local to the device. The optional `check_in_*` / `check_out_*` "
        "windows decide the direction of punches on devices in `schedule` direction mode.",
        examples=[
            OpenApiExample(
                "Night shift",
                request_only=True,
                value={
                    "name": "Night",
                    "start_time": "22:00",
                    "end_time": "06:00",
                    "day_starts_at": "12:00",
                    "work_days": [0, 1, 2, 3, 4],
                    "late_grace_minutes": 10,
                    "check_in_from": "20:00",
                    "check_in_until": "01:00",
                    "check_out_from": "04:00",
                    "check_out_until": "09:00",
                },
            )
        ],
    ),
    partial_update=extend_schema(summary="Update a work schedule"),
    destroy=extend_schema(
        summary="Delete a work schedule", description="Fails with 409 while employees use it."
    ),
)
class WorkScheduleViewSet(ReferenceDataViewSet):
    queryset = WorkSchedule.objects.all()
    serializer_class = WorkScheduleSerializer


@extend_schema(tags=["Employees"])
@extend_schema_view(
    list=extend_schema(
        summary="List and search employees",
        description="`search` matches the code, name, email and phone number.",
    ),
    retrieve=extend_schema(summary="Get an employee"),
    create=extend_schema(
        summary="Create an employee",
        examples=[
            OpenApiExample(
                "Employee",
                request_only=True,
                value={
                    "employee_code": "EMP-0001",
                    "full_name": "Sara Khan",
                    "email": "sara@example.com",
                    "department": 1,
                    "schedule": 1,
                    "hire_date": "2026-01-05",
                },
            )
        ],
    ),
    partial_update=extend_schema(
        summary="Update an employee",
        description="`is_active` is changed through the activate / deactivate actions.",
    ),
)
class EmployeeViewSet(
    AuditedMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Employee.objects.select_related("department", "schedule")
    serializer_class = EmployeeSerializer
    write_roles = {Role.ADMIN, Role.HR}
    http_method_names = ["get", "post", "patch", "head", "options"]
    filterset_fields = ["department", "schedule", "is_active"]
    search_fields = ["employee_code", "full_name", "email", "phone"]
    ordering_fields = ["employee_code", "full_name", "hire_date", "created_at"]

    def perform_update(self, serializer):
        old_name = serializer.instance.full_name
        super().perform_update(serializer)
        if serializer.instance.full_name != old_name:
            refresh_person(serializer.instance)

    @extend_schema(
        summary="Deactivate an employee",
        description="Also removes the person, face, cards and PIN from every device, so access "
        "ends too. History is kept.",
        request=None,
        responses=EmployeeSerializer,
    )
    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        employee = self.get_object()
        with transaction.atomic():
            if employee.is_active:
                employee.is_active = False
                employee.deactivated_at = timezone.now()
                employee.save(update_fields=["is_active", "deactivated_at", "updated_at"])
                record(request, "employee.deactivate", employee)
            remove_from_all_devices(employee)
        return Response(self.get_serializer(employee).data)

    @extend_schema(
        summary="Reactivate an employee",
        description="Does not restore device access; assign the employee to devices again.",
        request=None,
        responses=EmployeeSerializer,
    )
    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        employee = self.get_object()
        if not employee.is_active:
            employee.is_active = True
            employee.deactivated_at = None
            employee.save(update_fields=["is_active", "deactivated_at", "updated_at"])
            record(request, "employee.activate", employee)
        return Response(self.get_serializer(employee).data)
