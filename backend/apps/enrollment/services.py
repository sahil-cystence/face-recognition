"""Enrollment works on desired state.

API calls only record what should be on a device; `reconcile` makes the device match and stores
the outcome. A device that is offline therefore just catches up later.
"""

import io
import logging

from django.db import transaction
from PIL import Image, ImageOps, UnidentifiedImageError

from apps.common.crypto import encrypt
from apps.common.locks import try_lock
from apps.devices.models import AttendanceDevice, DeviceUser, SyncState
from apps.devices.services import open_device
from integrations.dahua.base import DahuaError, DeviceRejected, Person

from .models import CredentialEnrollment, EmployeeFace, EmployeePIN, FaceCapture

logger = logging.getLogger(__name__)
Kind = CredentialEnrollment.Kind
Status = SyncState.Status

ON_DEVICE = [Status.PENDING, Status.SYNCED, Status.FAILED]
UNFINISHED = [Status.PENDING, Status.REMOVING]

FACE_MAX_BYTES = 100 * 1024  # NetSDK accepts at most 120 KB per photo.
FACE_MIN_SIDE = 200
FACE_MAX_SIDE = 1080
CAPTURE_SECONDS = 20


class InvalidPhoto(ValueError):
    pass


def prepare_photo(data):
    """Validate an upload and re-encode it, which also drops metadata such as GPS position."""
    try:
        image = Image.open(io.BytesIO(data), formats=["JPEG", "PNG"])
        if min(image.size) < FACE_MIN_SIDE:
            raise InvalidPhoto(f"The photo must be at least {FACE_MIN_SIDE} pixels on each side.")
        if image.width * image.height > 40_000_000:
            raise InvalidPhoto("The photo has too many pixels.")
        image = ImageOps.exif_transpose(image).convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise InvalidPhoto("The file is not a readable JPEG or PNG image.") from exc
    image.thumbnail((FACE_MAX_SIDE, FACE_MAX_SIDE))
    for quality in (92, 85, 75, 65, 50):
        output = io.BytesIO()
        image.save(output, "JPEG", quality=quality)
        if output.tell() <= FACE_MAX_BYTES:
            return output.getvalue()
    raise InvalidPhoto("The photo is too detailed to fit the device's size limit.")


# --- Scanning a person who is not saved yet ------------------------------------


def capture_face(device, user):
    """Let the device photograph whoever faces it. Raises DahuaError or InvalidPhoto."""
    FaceCapture.delete_expired()
    with try_lock(f"capture:{device.pk}") as acquired:
        if not acquired:
            raise DeviceRejected("Another scan is running on this device. Wait until it ends.")
        with open_device(device) as adapter:
            jpeg = adapter.capture_face(CAPTURE_SECONDS)
    return FaceCapture.objects.create(
        device=device, created_by=user, image_encrypted=encrypt(prepare_photo(jpeg))
    )


@transaction.atomic
def use_capture(employee, capture):
    """Make the scan the new employee's face and put the person on the device that took it."""
    EmployeeFace.objects.create(employee=employee, image_encrypted=bytes(capture.image_encrypted))
    device = capture.device
    capture.delete()
    enroll_face(employee, [device])


# --- Recording what should be on the devices ----------------------------------


def _queue(device_user):
    from .tasks import sync_device_user

    # robust: with the broker down the request still succeeds and `retry_pending` picks it up.
    transaction.on_commit(lambda: sync_device_user.delay(device_user.pk), robust=True)


def _want(device_user, kind, card=None):
    enrollment, _ = CredentialEnrollment.objects.get_or_create(
        device_user=device_user, kind=kind, card=card
    )
    enrollment.request(Status.PENDING)


def _assigned(employee):
    return employee.device_users.filter(status__in=ON_DEVICE)


@transaction.atomic
def assign_to_device(employee, device, device_user_id=""):
    """Put the person and every credential they have on a device."""
    device_user, _ = DeviceUser.objects.get_or_create(
        employee=employee,
        device=device,
        defaults={"device_user_id": device_user_id or employee.employee_code},
    )
    device_user.request(Status.PENDING)
    if EmployeeFace.objects.filter(employee=employee).exists():
        _want(device_user, Kind.FACE)
    if EmployeePIN.objects.filter(employee=employee).exists():
        _want(device_user, Kind.PIN)
    for card in employee.cards.filter(is_active=True):
        _want(device_user, Kind.CARD, card)
    _queue(device_user)
    return device_user


@transaction.atomic
def remove_from_device(device_user):
    if device_user.status != Status.REMOVED:
        device_user.request(Status.REMOVING)
        _queue(device_user)


def remove_from_all_devices(employee):
    for device_user in employee.device_users.exclude(status=Status.REMOVED):
        remove_from_device(device_user)


@transaction.atomic
def refresh_person(employee):
    """Push changed master data (the display name) to the employee's devices."""
    for device_user in _assigned(employee):
        device_user.request(Status.PENDING)
        _queue(device_user)


@transaction.atomic
def credential_changed(employee, kind, card=None):
    """A new PIN or card goes to every assigned device."""
    for device_user in _assigned(employee):
        _want(device_user, kind, card)
        _queue(device_user)


@transaction.atomic
def credential_removed(employee, kind, card=None):
    enrollments = CredentialEnrollment.objects.filter(
        device_user__employee=employee, kind=kind, card=card, status__in=ON_DEVICE
    ).select_related("device_user")
    for enrollment in enrollments:
        enrollment.request(Status.REMOVING)
        _queue(enrollment.device_user)


@transaction.atomic
def enroll_face(employee, devices):
    """Write the face to the given devices, assigning the employee where necessary."""
    for device in devices:
        device_user = _assigned(employee).filter(device=device).first()
        if device_user is None:
            assign_to_device(employee, device)
        else:
            _want(device_user, Kind.FACE)
            _queue(device_user)


@transaction.atomic
def face_replaced(employee):
    """A new photo replaces the old one wherever the face is already enrolled."""
    enrollments = CredentialEnrollment.objects.filter(
        device_user__in=_assigned(employee), kind=Kind.FACE, status__in=ON_DEVICE
    ).select_related("device_user")
    for enrollment in enrollments:
        enrollment.request(Status.PENDING)
        _queue(enrollment.device_user)


# --- Making a device match ----------------------------------------------------


def reconcile(device_user_id):
    with try_lock(f"device-user:{device_user_id}") as acquired:
        if not acquired:
            return  # Another worker is on it; anything new stays pending for `retry_pending`.
        device_user = DeviceUser.objects.select_related("device", "employee").get(pk=device_user_id)
        device = device_user.device
        if not device.is_active or device.status == AttendanceDevice.Status.AUTH_FAILED:
            return
        enrollments = list(device_user.enrollments.select_related("card"))
        unfinished = any(state.status in UNFINISHED for state in (device_user, *enrollments))
        if device_user.status == Status.REMOVED or not unfinished:
            return
        try:
            with open_device(device) as adapter:
                if device_user.status == Status.REMOVING:
                    _remove_person(adapter, device_user, enrollments)
                else:
                    _push_person(adapter, device_user, enrollments)
        except DahuaError as exc:
            # Not the device's verdict on the data: keep the request open and say why it waits.
            logger.warning("Device %s: person sync postponed: %s", device.pk, exc)
            for state in (device_user, *enrollments):
                if state.status in UNFINISHED:
                    state.finish(state.status, str(exc))


def _remove_person(adapter, device_user, enrollments):
    user_id = device_user.device_user_id
    try:
        for enrollment in enrollments:
            # Only what was on the device at some point needs its own delete.
            if enrollment.status != Status.REMOVED and enrollment.synced_at:
                if enrollment.kind == Kind.FACE:
                    adapter.remove_face(user_id)
                elif enrollment.kind == Kind.CARD:
                    adapter.remove_card(enrollment.card.card_number)
            enrollment.finish(Status.REMOVED)
        adapter.remove_person(user_id)
    except DeviceRejected as exc:
        if device_user.synced_at:
            # Stay in "removing": treating this as final would leave a leaver with access.
            logger.error("Device %s refused to remove %s: %s", device_user.device_id, user_id, exc)
            device_user.finish(Status.REMOVING, str(exc))
            return
    device_user.finish(Status.REMOVED)


def _push_person(adapter, device_user, enrollments):
    employee, user_id = device_user.employee, device_user.device_user_id
    pin_enrollment = next((e for e in enrollments if e.kind == Kind.PIN), None)
    pin = ""
    if pin_enrollment and pin_enrollment.status in ON_DEVICE:
        stored = EmployeePIN.objects.filter(employee=employee).first()
        pin = stored.value if stored else ""
    try:
        adapter.upsert_person(Person(user_id=user_id, name=employee.full_name, pin=pin))
    except DeviceRejected as exc:
        device_user.finish(Status.FAILED, str(exc))
        for enrollment in enrollments:
            if enrollment.status == Status.PENDING:
                enrollment.finish(Status.FAILED, f"The person was rejected: {exc}")
        return
    device_user.finish(Status.SYNCED)

    for enrollment in enrollments:
        if enrollment.status not in UNFINISHED:
            continue
        adding = enrollment.status == Status.PENDING
        try:
            if enrollment.kind == Kind.FACE:
                if adding:
                    adapter.set_face(user_id, EmployeeFace.objects.get(employee=employee).jpeg)
                else:
                    adapter.remove_face(user_id)
            elif enrollment.kind == Kind.CARD:
                if adding:
                    adapter.add_card(user_id, enrollment.card.card_number)
                else:
                    adapter.remove_card(enrollment.card.card_number)
            # The PIN travelled with the person above.
        except EmployeeFace.DoesNotExist:
            continue  # Deleted meanwhile; its removal request is already queued.
        except DeviceRejected as exc:
            enrollment.finish(Status.FAILED if adding else Status.REMOVING, str(exc))
        else:
            enrollment.finish(Status.SYNCED if adding else Status.REMOVED)


def resync_device(device):
    """Retry everything the device lacks, including what it rejected earlier."""
    count = 0
    for device_user in device.users.exclude(status=Status.REMOVED):
        with transaction.atomic():
            rejected = [
                state
                for state in (device_user, *device_user.enrollments.all())
                if state.status == Status.FAILED
            ]
            for state in rejected:
                state.request(Status.PENDING)
            if (
                device_user.status in UNFINISHED
                or device_user.enrollments.filter(status__in=UNFINISHED).exists()
            ):
                _queue(device_user)
                count += 1
    return count
