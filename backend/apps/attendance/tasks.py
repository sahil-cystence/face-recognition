from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from apps.devices.models import AttendanceDevice, DeviceSyncLog
from integrations.dahua.base import DahuaError

from .services import request_event_sync, run_event_sync

Status = DeviceSyncLog.Status


@shared_task
def sync_device_events(log_id):
    log = DeviceSyncLog.objects.select_related("device").get(pk=log_id)
    if log.status != Status.QUEUED:
        return
    try:
        run_event_sync(log)
    except DahuaError:
        pass  # Stored on the log and the device; the next scheduled run tries again.


@shared_task
def sync_all_devices():
    """Safety net behind the listener: fetches whatever it could not receive live."""
    stale = timezone.now() - timedelta(hours=1)
    unfinished = DeviceSyncLog.objects.filter(status__in=[Status.QUEUED, Status.RUNNING])
    unfinished.filter(created_at__lt=stale).update(
        status=Status.FAILED, error="Interrupted", finished_at=timezone.now()
    )
    devices = (
        AttendanceDevice.objects.filter(is_active=True)
        .exclude(status__in=[AttendanceDevice.Status.AUTH_FAILED, AttendanceDevice.Status.OFFLINE])
        .exclude(pk__in=unfinished.filter(created_at__gte=stale).values("device"))
    )
    for device in devices:
        request_event_sync(device, DeviceSyncLog.Trigger.SCHEDULED)
