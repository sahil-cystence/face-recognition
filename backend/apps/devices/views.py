from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.attendance.services import request_event_sync
from apps.audit.services import AuditedMixin, record
from apps.common.api import Conflict
from apps.enrollment.serializers import FaceCaptureSerializer
from apps.enrollment.services import (
    InvalidPhoto,
    assign_to_device,
    capture_face,
    remove_from_device,
    resync_device,
)
from integrations.dahua.base import DahuaError

from .models import AttendanceDevice, DeviceSyncLog, DeviceUser
from .serializers import (
    AssignEmployeeSerializer,
    ConnectionTestSerializer,
    DeviceSerializer,
    DeviceStatusSerializer,
    DeviceSyncResultSerializer,
    DeviceUserSerializer,
    SyncLogSerializer,
)
from .services import test_connection


@extend_schema(tags=["Devices"])
@extend_schema_view(
    list=extend_schema(summary="List devices"),
    retrieve=extend_schema(summary="Get a device"),
    create=extend_schema(
        summary="Register a device",
        description="Administrators only. Use `transport: netsdk` (TCP, default port 37777) for "
        "live events, or `cgi` (HTTP) where the native SDK is not available. Set `timezone` to "
        "the zone of the device's clock.",
        examples=[
            OpenApiExample(
                "Main entrance",
                request_only=True,
                value={
                    "name": "Main entrance",
                    "transport": "netsdk",
                    "host": "192.168.1.108",
                    "sdk_port": 37777,
                    "username": "admin",
                    "password": "device-password",
                    "timezone": "Asia/Karachi",
                    "direction_mode": "unspecified",
                },
            )
        ],
    ),
    partial_update=extend_schema(
        summary="Update a device",
        description="Administrators only. Changing `host` or `username` requires `password`. "
        "Set `is_active` to false to retire a device.",
    ),
)
class DeviceViewSet(
    AuditedMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    queryset = AttendanceDevice.objects.all()
    serializer_class = DeviceSerializer
    write_roles = {Role.ADMIN}  # Actions below widen this where HR needs it.
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]
    filterset_fields = ["is_active", "status", "transport"]
    search_fields = ["name", "location", "host", "serial_number"]
    ordering_fields = ["name", "created_at", "last_seen_at"]

    def _active_device(self):
        device = self.get_object()
        if not device.is_active:
            raise Conflict("The device is not active.")
        return device

    @extend_schema(
        summary="Test the connection",
        description="Logs in and reads the identity and clock. Answers 200 with `ok: false` and "
        "an `error` when the device cannot be used. Can take several seconds.",
        request=None,
        responses=ConnectionTestSerializer,
    )
    @action(detail=True, methods=["post"], url_path="test-connection")
    def test_connection(self, request, pk=None):
        device = self.get_object()
        result = test_connection(device)
        record(request, "device.test_connection", device, ok=result["ok"])
        return Response(
            ConnectionTestSerializer(
                {**result, "device": device}, context=self.get_serializer_context()
            ).data
        )

    @extend_schema(
        summary="Scan a face with the device",
        description="The device photographs the next person who faces it. The request waits for "
        "up to 20 seconds and answers 409, with the reason in `message`, when nobody is scanned. "
        "The photo is stored encrypted for 30 minutes. Send the returned `id` as `face_capture` "
        "when creating the employee.",
        tags=["Face enrollment"],
        request=None,
        responses={201: FaceCaptureSerializer},
    )
    @action(
        detail=True,
        methods=["post"],
        url_path="capture-face",
        write_roles={Role.ADMIN, Role.HR},
    )
    def capture_face(self, request, pk=None):
        device = self._active_device()
        try:
            capture = capture_face(device, request.user)
        except (DahuaError, InvalidPhoto) as exc:
            raise Conflict(str(exc)) from exc
        record(request, "device.capture_face", device)
        return Response(FaceCaptureSerializer(capture).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        summary="Get the connection status",
        description="Last known state from background checks; it does not contact the device.",
        responses=DeviceStatusSerializer,
    )
    @action(detail=True, methods=["get"], url_path="status")
    def connection_status(self, request, pk=None):
        return Response(DeviceStatusSerializer(self.get_object()).data)

    @extend_schema(
        summary="Synchronize a device",
        description="Retries every person or credential the device does not have yet, and fetches "
        "new attendance events. Runs in the background; poll the sync log.",
        request=None,
        responses={202: DeviceSyncResultSerializer},
    )
    @action(detail=True, methods=["post"])
    def sync(self, request, pk=None):
        device = self._active_device()
        queued = resync_device(device)
        log = request_event_sync(device, DeviceSyncLog.Trigger.MANUAL, user=request.user)
        record(request, "device.sync", device)
        log.refresh_from_db()
        return Response(
            DeviceSyncResultSerializer({"queued_people": queued, "sync_log": log}).data,
            status=status.HTTP_202_ACCEPTED,
        )

    @extend_schema(
        methods=["get"],
        summary="List the people on a device",
        responses=DeviceUserSerializer(many=True),
    )
    @extend_schema(
        methods=["post"],
        summary="Assign an employee to a device",
        description="Writes the person with their face, cards and PIN to the device in the "
        "background. Poll `status` until it is `synced` or `failed`.",
        request=AssignEmployeeSerializer,
        responses={202: DeviceUserSerializer},
    )
    @action(
        detail=True,
        methods=["get", "post"],
        write_roles={Role.ADMIN, Role.HR},
        filterset_fields=["status"],
        search_fields=["device_user_id", "employee__full_name", "employee__employee_code"],
        ordering_fields=["device_user_id", "requested_at"],
    )
    def users(self, request, pk=None):
        device = get_object_or_404(AttendanceDevice, pk=pk)
        if request.method == "GET":
            people = device.users.select_related("employee", "device")
            page = self.paginate_queryset(self.filter_queryset(people))
            return self.get_paginated_response(DeviceUserSerializer(page, many=True).data)
        if not device.is_active:
            raise Conflict("The device is not active.")
        serializer = AssignEmployeeSerializer(data=request.data, context={"device": device})
        serializer.is_valid(raise_exception=True)
        device_user = assign_to_device(
            serializer.validated_data["employee"],
            device,
            serializer.validated_data.get("device_user_id", ""),
        )
        record(request, "device.assign_employee", device, employee=device_user.employee_id)
        device_user.refresh_from_db()
        return Response(DeviceUserSerializer(device_user).data, status=status.HTTP_202_ACCEPTED)

    @extend_schema(
        summary="Remove an employee from a device",
        description="Deletes the person, face, cards and PIN from the device in the background. "
        "`status` goes from `removing` to `removed`; it stays `removing` until the device "
        "confirms.",
        request=None,
        responses={202: DeviceUserSerializer},
    )
    @action(
        detail=True,
        methods=["delete"],
        url_path=r"users/(?P<employee_id>\d+)",
        write_roles={Role.ADMIN, Role.HR},
    )
    def remove_user(self, request, pk=None, employee_id=None):
        device_user = get_object_or_404(
            DeviceUser.objects.select_related("employee", "device"),
            device_id=pk,
            employee_id=employee_id,
        )
        remove_from_device(device_user)
        record(
            request, "device.remove_employee", device_user.device, employee=device_user.employee_id
        )
        device_user.refresh_from_db()
        return Response(DeviceUserSerializer(device_user).data, status=status.HTTP_202_ACCEPTED)


@extend_schema(tags=["Synchronization"])
@extend_schema_view(
    list=extend_schema(
        summary="List synchronization runs", description="Newest first; filter by `device`."
    ),
    retrieve=extend_schema(
        summary="Get a synchronization run",
        description="Poll this until `status` is `succeeded` or `failed`.",
    ),
)
class SyncLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = DeviceSyncLog.objects.select_related("device")
    serializer_class = SyncLogSerializer
    filterset_fields = ["device", "status", "trigger"]
    ordering_fields = ["created_at"]
