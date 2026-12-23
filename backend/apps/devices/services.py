from contextlib import contextmanager

from django.utils import timezone

from integrations.dahua.base import DahuaError, DeviceAuthError, DeviceConfig, SDKUnavailable
from integrations.dahua.factory import create_adapter

from .models import AttendanceDevice

Status = AttendanceDevice.Status


@contextmanager
def open_device(device):
    """Connect to a device, keeping its stored connection status truthful."""
    adapter = create_adapter(
        device.transport,
        DeviceConfig(
            host=device.host,
            sdk_port=device.sdk_port,
            http_port=device.http_port,
            use_https=device.use_https,
            username=device.username,
            password=device.password,
            timezone=device.zone,
            clock_is_utc=device.clock_is_utc,
        ),
    )
    try:
        adapter.connect()
    except DeviceAuthError as exc:
        device.mark(Status.AUTH_FAILED, str(exc))
        raise
    except SDKUnavailable as exc:
        device.mark(Status.UNKNOWN, str(exc))  # A server problem, not a device problem.
        raise
    except DahuaError as exc:
        device.mark(Status.OFFLINE, str(exc))
        raise
    device.mark(Status.ONLINE)
    try:
        yield adapter
    finally:
        adapter.disconnect()


def test_connection(device):
    """Log in, read identity and clock, and store what the device says about itself."""
    result = {"ok": False, "error": "", "device_time": None, "clock_drift_seconds": None}
    try:
        with open_device(device) as adapter:
            info = adapter.get_info()
    except DahuaError as exc:
        return {**result, "error": str(exc)}
    identity = {
        "serial_number": info.serial_number[:64] or device.serial_number,
        "model_name": info.model[:64] or device.model_name,
        "firmware": info.firmware[:128] or device.firmware,
    }
    AttendanceDevice.objects.filter(pk=device.pk).update(**identity)
    for name, value in identity.items():
        setattr(device, name, value)
    result["ok"] = True
    if info.device_time:
        result["device_time"] = info.device_time
        result["clock_drift_seconds"] = round((info.device_time - timezone.now()).total_seconds())
    return result
