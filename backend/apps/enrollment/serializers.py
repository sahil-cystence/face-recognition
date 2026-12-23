from django.conf import settings
from rest_framework import serializers

from apps.devices.models import AttendanceDevice

from .models import (
    CredentialEnrollment,
    EmployeeCard,
    EmployeeFace,
    FaceCapture,
    card_number_validator,
    pin_validator,
)
from .services import InvalidPhoto, prepare_photo


class EnrollmentSerializer(serializers.ModelSerializer):
    device = serializers.IntegerField(source="device_user.device_id", read_only=True)
    device_name = serializers.CharField(source="device_user.device.name", read_only=True)
    device_user_id = serializers.CharField(source="device_user.device_user_id", read_only=True)

    class Meta:
        model = CredentialEnrollment
        fields = [
            "id",
            "kind",
            "card",
            "device",
            "device_name",
            "device_user_id",
            "status",
            "message",
            "requested_at",
            "synced_at",
        ]


class FaceSerializer(serializers.ModelSerializer):
    """Metadata only. The photo itself never leaves the server through the API."""

    class Meta:
        model = EmployeeFace
        fields = ["employee", "created_at", "updated_at"]


class FaceCaptureSerializer(serializers.ModelSerializer):
    """A receipt for the scan. Like every photo, the picture itself is never returned."""

    expires_at = serializers.DateTimeField(read_only=True)

    class Meta:
        model = FaceCapture
        fields = ["id", "device", "created_at", "expires_at"]


class FaceUploadSerializer(serializers.Serializer):
    image = serializers.FileField(
        help_text="JPEG or PNG, up to 5 MB, one person facing the camera."
    )

    def validate_image(self, upload):
        if upload.size > settings.FACE_UPLOAD_MAX_BYTES:
            raise serializers.ValidationError("The photo must not be larger than 5 MB.")
        try:
            return prepare_photo(upload.read())
        except InvalidPhoto as exc:
            raise serializers.ValidationError(str(exc)) from exc


class FaceEnrollSerializer(serializers.Serializer):
    devices = serializers.PrimaryKeyRelatedField(
        many=True,
        allow_empty=False,
        queryset=AttendanceDevice.objects.filter(is_active=True),
        help_text="IDs of the active devices that should recognize this face.",
    )


class CardSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmployeeCard
        fields = ["id", "employee", "card_number", "label", "created_at"]
        read_only_fields = ["employee"]
        extra_kwargs = {"card_number": {"validators": []}}

    def validate_card_number(self, value):
        value = value.strip().upper()
        card_number_validator(value)
        if EmployeeCard.objects.filter(card_number=value, is_active=True).exists():
            raise serializers.ValidationError("This card is already assigned.")
        return value


class PinSerializer(serializers.Serializer):
    pin = serializers.CharField(
        write_only=True,
        validators=[pin_validator],
        style={"input_type": "password"},
        help_text="4 to 8 digits.",
    )


class PinStatusSerializer(serializers.Serializer):
    is_set = serializers.BooleanField()
    updated_at = serializers.DateTimeField(allow_null=True)
