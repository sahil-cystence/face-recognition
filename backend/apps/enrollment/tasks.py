from celery import shared_task
from django.db.models import Q

from apps.devices.models import AttendanceDevice, DeviceUser

from .models import FaceCapture
from .services import UNFINISHED, reconcile


@shared_task
def sync_device_user(device_user_id):
    reconcile(device_user_id)


@shared_task
def delete_expired_captures():
    FaceCapture.delete_expired()


@shared_task
def retry_pending():
    """Pick up work left over from offline devices, a missing broker or a restarted worker."""
    pending = (
        DeviceUser.objects.filter(device__is_active=True)
        .exclude(device__status=AttendanceDevice.Status.AUTH_FAILED)
        .exclude(device__status=AttendanceDevice.Status.OFFLINE)
        .filter(Q(status__in=UNFINISHED) | Q(enrollments__status__in=UNFINISHED))
        .values_list("pk", flat=True)
        .distinct()
    )
    for pk in pending:
        sync_device_user.delay(pk)
