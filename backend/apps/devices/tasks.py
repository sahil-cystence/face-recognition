import socket
from concurrent.futures import ThreadPoolExecutor

from celery import shared_task

from .models import AttendanceDevice

Status = AttendanceDevice.Status


def _reachability_error(device):
    port = device.sdk_port if device.transport == "netsdk" else device.http_port
    try:
        with socket.create_connection((device.host, port), timeout=3):
            return ""
    except OSError as exc:
        return f"Cannot reach {device.host}:{port} ({exc.strerror or 'timed out'})"


@shared_task
def check_device_health():
    """Cheap TCP probe. It never logs in, so it cannot lock the device account."""
    devices = list(AttendanceDevice.objects.filter(is_active=True))
    with ThreadPoolExecutor(max_workers=16) as pool:
        errors = list(pool.map(_reachability_error, devices))
    for device, error in zip(devices, errors, strict=True):
        if device.status == Status.AUTH_FAILED:
            continue
        device.mark(Status.OFFLINE if error else Status.ONLINE, error)
