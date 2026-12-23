import uuid
from datetime import timedelta

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

from apps.common.crypto import decrypt, encrypt
from apps.devices.models import AttendanceDevice, DeviceUser, SyncState
from apps.employees.models import Employee

card_number_validator = RegexValidator(
    r"^[0-9A-F]{4,31}$", "Use the 4-31 digit (hexadecimal) number printed or read from the card."
)
pin_validator = RegexValidator(r"^[0-9]{4,8}\Z", "Use 4 to 8 digits.")


class EmployeeFace(models.Model):
    """The current reference photo, encrypted. It is never returned by the API."""

    employee = models.OneToOneField(Employee, on_delete=models.CASCADE, related_name="face")
    image_encrypted = models.BinaryField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def jpeg(self):
        return decrypt(self.image_encrypted)

    @jpeg.setter
    def jpeg(self, value):
        self.image_encrypted = encrypt(value)


class FaceCapture(models.Model):
    """A photo taken by a device for someone who is not saved yet. Encrypted and short-lived."""

    LIFETIME = timedelta(minutes=30)

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    device = models.ForeignKey(AttendanceDevice, on_delete=models.CASCADE, related_name="+")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    image_encrypted = models.BinaryField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    @property
    def expires_at(self):
        return self.created_at + self.LIFETIME

    @classmethod
    def usable(cls):
        return cls.objects.filter(created_at__gt=timezone.now() - cls.LIFETIME)

    @classmethod
    def delete_expired(cls):
        cls.objects.filter(created_at__lte=timezone.now() - cls.LIFETIME).delete()


class EmployeeCard(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="cards")
    card_number = models.CharField(max_length=31, validators=[card_number_validator])
    label = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    removed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["card_number"],
                condition=models.Q(is_active=True),
                name="uniq_active_card_number",
            )
        ]


class EmployeePIN(models.Model):
    """Encrypted rather than hashed: a device needs the real PIN whenever it is (re)provisioned."""

    employee = models.OneToOneField(Employee, on_delete=models.CASCADE, related_name="pin")
    pin_encrypted = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def value(self):
        return decrypt(self.pin_encrypted).decode()

    @value.setter
    def value(self, pin):
        self.pin_encrypted = encrypt(pin).decode()


class CredentialEnrollment(SyncState):
    """State of one credential on one device."""

    class Kind(models.TextChoices):
        FACE = "face", "Face"
        CARD = "card", "Card"
        PIN = "pin", "PIN"

    device_user = models.ForeignKey(
        DeviceUser, on_delete=models.CASCADE, related_name="enrollments"
    )
    kind = models.CharField(max_length=4, choices=Kind.choices)
    card = models.ForeignKey(
        EmployeeCard, null=True, blank=True, on_delete=models.CASCADE, related_name="enrollments"
    )

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["device_user", "card"], name="uniq_card_per_device_user"
            ),
            # Separate, because NULL cards never collide on SQLite and older PostgreSQL.
            models.UniqueConstraint(
                fields=["device_user", "kind"],
                condition=models.Q(card__isnull=True),
                name="uniq_face_and_pin_per_device_user",
            ),
            models.CheckConstraint(
                name="card_set_only_for_card_kind",
                condition=models.Q(kind="card", card__isnull=False)
                | (~models.Q(kind="card") & models.Q(card__isnull=True)),
            ),
        ]
        indexes = [models.Index(fields=["status"])]
