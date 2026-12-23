import django_filters
from django.db import IntegrityError, transaction
from django.utils import timezone
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import generics, serializers, status
from rest_framework.generics import get_object_or_404
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.audit.services import record
from apps.common.api import Conflict
from apps.employees.models import Employee

from . import services
from .models import CredentialEnrollment, EmployeeCard, EmployeeFace, EmployeePIN
from .serializers import (
    CardSerializer,
    EnrollmentSerializer,
    FaceEnrollSerializer,
    FaceSerializer,
    FaceUploadSerializer,
    PinSerializer,
    PinStatusSerializer,
)

Kind = CredentialEnrollment.Kind


class EnrollmentFilter(django_filters.FilterSet):
    device = django_filters.NumberFilter(field_name="device_user__device")

    class Meta:
        model = CredentialEnrollment
        fields = ["kind", "status"]


class EmployeeCredentialView(generics.GenericAPIView):
    """Base for /employees/{employee_id}/... endpoints."""

    write_roles = {Role.ADMIN, Role.HR}

    def get_employee(self, *, active=False):
        employee = get_object_or_404(Employee, pk=self.kwargs["employee_id"])
        if active and not employee.is_active:
            raise Conflict("The employee is not active.")
        return employee

    def validated(self, serializer_class):
        serializer = serializer_class(data=self.request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        return serializer


@extend_schema(tags=["Enrollment status"])
class EnrollmentListView(EmployeeCredentialView, generics.ListAPIView):
    serializer_class = EnrollmentSerializer
    queryset = CredentialEnrollment.objects.none()
    filterset_class = EnrollmentFilter
    ordering_fields = ["requested_at"]

    @extend_schema(
        summary="List an employee's credentials per device",
        description="One entry per device and credential. Poll after an enrollment: `pending` "
        "becomes `synced`, or `failed` with the device's reason in `message`.",
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset
        return CredentialEnrollment.objects.filter(
            device_user__employee=self.get_employee()
        ).select_related("device_user__device")


@extend_schema(tags=["Face enrollment"])
class FaceView(EmployeeCredentialView):
    serializer_class = FaceSerializer
    parser_classes = [MultiPartParser]

    @extend_schema(
        summary="Get face photo metadata",
        description="404 when no photo is stored. The photo itself is never returned.",
        responses=FaceSerializer,
    )
    def get(self, request, employee_id):
        return Response(FaceSerializer(get_object_or_404(EmployeeFace, employee=employee_id)).data)

    @extend_schema(
        summary="Upload or replace the face photo",
        description="Send `multipart/form-data`. The photo is stored encrypted. A replacement is "
        "sent to every device where the face is already enrolled; use the enroll endpoint for "
        "new devices.",
        request={"multipart/form-data": FaceUploadSerializer},
        responses=FaceSerializer,
    )
    def put(self, request, employee_id):
        employee = self.get_employee(active=True)
        jpeg = self.validated(FaceUploadSerializer).validated_data["image"]
        with transaction.atomic():
            face = EmployeeFace.objects.filter(employee=employee).first() or EmployeeFace(
                employee=employee
            )
            face.jpeg = jpeg
            face.save()
            services.face_replaced(employee)
            record(request, "face.upload", employee)
        return Response(FaceSerializer(face).data)

    @extend_schema(
        summary="Remove the face",
        description="Deletes the stored photo at once, and the face from every device in the "
        "background.",
        responses={204: None},
    )
    def delete(self, request, employee_id):
        employee = self.get_employee()
        with transaction.atomic():
            EmployeeFace.objects.filter(employee=employee).delete()
            services.credential_removed(employee, Kind.FACE)
            record(request, "face.remove", employee)
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["Face enrollment"])
class FaceEnrollView(EmployeeCredentialView):
    serializer_class = FaceEnrollSerializer
    pagination_class = None
    filter_backends = []

    @extend_schema(
        summary="Enroll the face on devices",
        description="Requires an uploaded photo. An employee who is not on a device yet is "
        "assigned to it first. Poll the enrollment list for the outcome.",
        request=FaceEnrollSerializer,
        responses={202: EnrollmentSerializer(many=True)},
        examples=[OpenApiExample("Two devices", value={"devices": [1, 2]}, request_only=True)],
    )
    def post(self, request, employee_id):
        employee = self.get_employee(active=True)
        devices = self.validated(FaceEnrollSerializer).validated_data["devices"]
        if not EmployeeFace.objects.filter(employee=employee).exists():
            raise Conflict("Upload a face photo first.")
        with transaction.atomic():
            services.enroll_face(employee, devices)
            record(request, "face.enroll", employee, devices=[device.pk for device in devices])
        enrollments = CredentialEnrollment.objects.filter(
            device_user__employee=employee, device_user__device__in=devices, kind=Kind.FACE
        ).select_related("device_user__device")
        return Response(
            EnrollmentSerializer(enrollments, many=True).data, status=status.HTTP_202_ACCEPTED
        )


@extend_schema(tags=["Cards"])
@extend_schema_view(
    get=extend_schema(summary="List an employee's cards"),
    post=extend_schema(
        summary="Assign an RFID card",
        description="Sent to every device the employee is assigned to. A card can belong to only "
        "one employee at a time.",
        examples=[
            OpenApiExample(
                "Card", value={"card_number": "FB66983B", "label": "White card"}, request_only=True
            )
        ],
    ),
)
class CardListView(EmployeeCredentialView, generics.ListCreateAPIView):
    serializer_class = CardSerializer
    queryset = EmployeeCard.objects.none()
    ordering_fields = ["created_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset
        return self.get_employee().cards.filter(is_active=True)

    def perform_create(self, serializer):
        employee = self.get_employee(active=True)
        try:
            with transaction.atomic():
                card = serializer.save(employee=employee)
                services.credential_changed(employee, Kind.CARD, card)
                record(self.request, "card.assign", employee, card=card.pk)
        except IntegrityError as exc:  # Two simultaneous requests for one card.
            raise serializers.ValidationError(
                {"card_number": "This card is already assigned."}
            ) from exc


@extend_schema(tags=["Cards"])
class CardDetailView(EmployeeCredentialView):
    serializer_class = CardSerializer

    @extend_schema(
        summary="Remove an RFID card",
        description="Frees the card for reassignment and deletes it from every device in the "
        "background.",
        responses={204: None},
    )
    def delete(self, request, employee_id, card_id):
        employee = self.get_employee()
        card = get_object_or_404(EmployeeCard, pk=card_id, employee=employee, is_active=True)
        with transaction.atomic():
            card.is_active, card.removed_at = False, timezone.now()
            card.save(update_fields=["is_active", "removed_at"])
            services.credential_removed(employee, Kind.CARD, card)
            record(request, "card.remove", employee, card=card.pk)
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["PIN"])
class PinView(EmployeeCredentialView):
    serializer_class = PinSerializer

    @staticmethod
    def _status(pin):
        return Response({"is_set": pin is not None, "updated_at": pin.updated_at if pin else None})

    @extend_schema(
        summary="Check whether a PIN is set",
        description="The PIN itself is never returned.",
        responses=PinStatusSerializer,
    )
    def get(self, request, employee_id):
        return self._status(EmployeePIN.objects.filter(employee=self.get_employee()).first())

    @extend_schema(
        summary="Set or change the PIN",
        description="Stored encrypted and sent to every device the employee is assigned to.",
        request=PinSerializer,
        responses=PinStatusSerializer,
        examples=[OpenApiExample("PIN", value={"pin": "482913"}, request_only=True)],
    )
    def put(self, request, employee_id):
        employee = self.get_employee(active=True)
        value = self.validated(PinSerializer).validated_data["pin"]
        with transaction.atomic():
            pin = EmployeePIN.objects.filter(employee=employee).first() or EmployeePIN(
                employee=employee
            )
            pin.value = value
            pin.save()
            services.credential_changed(employee, Kind.PIN)
            record(request, "pin.set", employee)
        return self._status(pin)

    @extend_schema(
        summary="Remove the PIN",
        description="Deletes it here at once and from every device in the background.",
        responses={204: None},
    )
    def delete(self, request, employee_id):
        employee = self.get_employee()
        with transaction.atomic():
            EmployeePIN.objects.filter(employee=employee).delete()
            services.credential_removed(employee, Kind.PIN)
            record(request, "pin.remove", employee)
        return Response(status=status.HTTP_204_NO_CONTENT)
