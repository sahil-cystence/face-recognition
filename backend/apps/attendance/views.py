import calendar
from datetime import date

import django_filters
from django.db.models import Exists, OuterRef, Q
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import generics, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.audit.services import record
from apps.devices.models import DeviceSyncLog
from apps.devices.serializers import SyncLogSerializer
from apps.employees.models import Employee

from .models import AttendanceRecord, DeviceEvent
from .serializers import (
    AttendanceRecordSerializer,
    DailyQuerySerializer,
    DailySummarySerializer,
    DeviceEventDetailSerializer,
    DeviceEventSerializer,
    HistorySyncSerializer,
    IngestResultSerializer,
    IngestSerializer,
    MonthlyQuerySerializer,
    MonthlySummarySerializer,
)
from .services import ingest_event, request_event_sync, summarize, today


class AttendanceFilter(django_filters.FilterSet):
    date = django_filters.DateFilter(field_name="attendance_date")
    date_from = django_filters.DateFilter(field_name="attendance_date", lookup_expr="gte")
    date_to = django_filters.DateFilter(field_name="attendance_date", lookup_expr="lte")
    department = django_filters.NumberFilter(field_name="employee__department")

    class Meta:
        model = AttendanceRecord
        fields = ["employee", "device", "direction", "auth_method"]


@extend_schema(tags=["Attendance"])
@extend_schema_view(
    list=extend_schema(
        summary="List attendance records",
        description="Accepted punches, newest first. `date`, `date_from` and `date_to` are "
        "working days.",
    ),
    retrieve=extend_schema(summary="Get an attendance record"),
)
class AttendanceRecordViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AttendanceRecord.objects.select_related("employee", "device")
    serializer_class = AttendanceRecordSerializer
    filterset_class = AttendanceFilter
    search_fields = ["employee__employee_code", "employee__full_name"]
    ordering_fields = ["occurred_at", "attendance_date"]


@extend_schema(tags=["Attendance"])
class EmployeeAttendanceView(generics.ListAPIView):
    queryset = AttendanceRecord.objects.select_related("employee", "device")
    serializer_class = AttendanceRecordSerializer
    filterset_class = AttendanceFilter
    ordering_fields = ["occurred_at", "attendance_date"]

    @extend_schema(summary="Get an employee's attendance history")
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return super().get_queryset().none()
        employee = generics.get_object_or_404(Employee, pk=self.kwargs["employee_id"])
        return super().get_queryset().filter(employee=employee)


class SummaryView(generics.GenericAPIView):
    filter_backends = []
    queryset = Employee.objects.none()

    def parse(self, serializer_class):
        serializer = serializer_class(data=self.request.query_params)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def employees(self, query, first, last):
        """Current staff, plus leavers who were still employed or punched in the period."""
        punched = AttendanceRecord.objects.filter(
            employee=OuterRef("pk"), attendance_date__range=(first, last)
        )
        employees = Employee.objects.select_related("department", "schedule").filter(
            (Q(is_active=True) | Q(deactivated_at__date__gte=first))
            & (Q(hire_date=None) | Q(hire_date__lte=last))
            | Exists(punched)
        )
        if "employee" in query:
            employees = employees.filter(pk=query["employee"])
        if "department" in query:
            employees = employees.filter(department=query["department"])
        if "device" in query:
            employees = employees.filter(device_users__device=query["device"])
        return employees

    @staticmethod
    def reject_future(field, first):
        if first > today():
            raise ValidationError({field: "Must not be in the future."})


@extend_schema(tags=["Attendance"])
class DailySummaryView(SummaryView):
    serializer_class = DailySummarySerializer

    @extend_schema(
        summary="Get the daily summary",
        description="One entry per employee: first check-in, last check-out, worked, late and "
        "early-leave minutes. Employees without a schedule are expected every day and are never "
        "late.",
        parameters=[DailyQuerySerializer],
        responses=DailySummarySerializer(many=True),
    )
    def get(self, request):
        query = self.parse(DailyQuerySerializer)
        day = query.get("date") or today()
        self.reject_future("date", day)
        page = self.paginate_queryset(self.employees(query, day, day))
        rows = [row for _, days in summarize(page, day, day) for row in days]
        return self.get_paginated_response(DailySummarySerializer(rows, many=True).data)


@extend_schema(tags=["Attendance"])
class MonthlySummaryView(SummaryView):
    serializer_class = MonthlySummarySerializer

    @extend_schema(
        summary="Get the monthly summary",
        description="One entry per employee with totals. The current month is counted up to today.",
        parameters=[MonthlyQuerySerializer],
        responses=MonthlySummarySerializer(many=True),
    )
    def get(self, request):
        query = self.parse(MonthlyQuerySerializer)
        month = query.get("month") or f"{today():%Y-%m}"
        year, number = map(int, month.split("-"))
        if year < 1970:
            raise ValidationError({"month": "Must be 1970-01 or later."})
        first = date(year, number, 1)
        self.reject_future("month", first)
        last = min(date(year, number, calendar.monthrange(year, number)[1]), today())
        page = self.paginate_queryset(self.employees(query, first, last))
        rows = [
            {
                "employee": employee.pk,
                "employee_code": employee.employee_code,
                "employee_name": employee.full_name,
                "department": employee.department_id,
                "department_name": employee.department.name if employee.department else None,
                "month": month,
                "work_days": sum(day["is_work_day"] for day in days),
                "present_days": sum(day["punches"] > 0 for day in days),
                "absent_days": sum(day["status"] == "absent" for day in days),
                "incomplete_days": sum(day["status"] == "incomplete" for day in days),
                "late_days": sum(day["late_minutes"] > 0 for day in days),
                "late_minutes": sum(day["late_minutes"] for day in days),
                "early_leave_minutes": sum(day["early_leave_minutes"] for day in days),
                "worked_minutes": sum(day["worked_minutes"] or 0 for day in days),
            }
            for employee, days in summarize(page, first, last)
        ]
        return self.get_paginated_response(MonthlySummarySerializer(rows, many=True).data)


@extend_schema(tags=["Synchronization"])
class HistorySyncView(generics.GenericAPIView):
    serializer_class = HistorySyncSerializer

    @extend_schema(
        summary="Fetch historical attendance",
        description="Administrators only. Reads up to 31 days of stored records from a device in "
        "the background. Repeating a period is safe: known events are skipped, and events of "
        "people who have been mapped since then are processed.",
        request=HistorySyncSerializer,
        responses={202: SyncLogSerializer},
        examples=[
            OpenApiExample(
                "One week",
                request_only=True,
                value={
                    "device": 1,
                    "start": "2026-12-01T00:00:00Z",
                    "end": "2026-12-08T00:00:00Z",
                },
            )
        ],
    )
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        log = request_event_sync(
            data["device"],
            DeviceSyncLog.Trigger.MANUAL,
            start=data["start"],
            end=data["end"],
            user=request.user,
        )
        record(request, "attendance.sync", data["device"], sync_log=log.pk)
        log.refresh_from_db()
        return Response(SyncLogSerializer(log).data, status=status.HTTP_202_ACCEPTED)


class DeviceEventFilter(django_filters.FilterSet):
    occurred_after = django_filters.IsoDateTimeFilter(field_name="occurred_at", lookup_expr="gte")
    occurred_before = django_filters.IsoDateTimeFilter(field_name="occurred_at", lookup_expr="lte")

    class Meta:
        model = DeviceEvent
        fields = [
            "device",
            "employee",
            "device_user_id",
            "outcome",
            "auth_method",
            "processing",
            "source",
        ]


@extend_schema(tags=["Device events"])
@extend_schema_view(
    list=extend_schema(
        summary="List device events",
        description="Everything the devices reported, including failures "
        "(`outcome=failure`) and unknown people (`processing=unknown_user`).",
    ),
    retrieve=extend_schema(
        summary="Get a device event", description="Includes the original device data in `raw`."
    ),
)
class DeviceEventViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = DeviceEvent.objects.select_related("device", "employee")
    filterset_class = DeviceEventFilter
    ordering_fields = ["occurred_at", "received_at"]

    def get_queryset(self):
        queryset = super().get_queryset()
        return queryset if self.action == "retrieve" else queryset.defer("raw")

    def get_serializer_class(self):
        return DeviceEventDetailSerializer if self.action == "retrieve" else DeviceEventSerializer


@extend_schema(tags=["Device events"])
class IngestView(generics.GenericAPIView):
    serializer_class = IngestSerializer
    write_roles = {Role.ADMIN, Role.INTEGRATION}

    @extend_schema(
        summary="Push device events",
        description="For an on-site bridge that reads a device this server cannot reach. Not "
        "needed by the frontend. Requires the `integration` or `admin` role. Sending the same "
        "event again is safe.",
        request=IngestSerializer,
        responses=IngestResultSerializer,
        examples=[
            OpenApiExample(
                "Face punch",
                request_only=True,
                value={
                    "device": 1,
                    "events": [
                        {
                            "occurred_at": "2026-12-23T08:58:12+05:00",
                            "device_user_id": "EMP-0001",
                            "auth_method": "face",
                            "success": True,
                        }
                    ],
                },
            )
        ],
    )
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        device = serializer.validated_data["device"]
        to_event = serializer.fields["events"].child.to_event
        results = [
            ingest_event(device, to_event(data), DeviceEvent.Source.BRIDGE)
            for data in serializer.validated_data["events"]
        ]
        return Response(
            {
                "received": len(results),
                "created": sum(created for _, created in results),
                "recorded": sum(
                    created and row.processing == DeviceEvent.Processing.RECORDED
                    for row, created in results
                ),
            }
        )
