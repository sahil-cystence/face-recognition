"""Long-running event listener. Runs in its own process, never inside a web worker."""

import logging
import queue
import threading
import time

from django.db import close_old_connections, connection
from django.utils import timezone

from apps.devices.models import AttendanceDevice, DeviceSyncLog
from apps.devices.services import open_device
from integrations.dahua.base import DahuaError, DeviceAuthError, DeviceUnreachable

from .models import DeviceEvent
from .services import ingest_event, pull_events, run_event_sync

logger = logging.getLogger(__name__)

REALTIME = DeviceEvent.Source.REALTIME
FIRST_RETRY, MAX_RETRY = 5, 300
HEARTBEAT_SECONDS = 30


class DeviceWorker(threading.Thread):
    """Keeps one device connected, reconnecting with increasing delays."""

    def __init__(self, device_id, poll_seconds):
        super().__init__(name=f"device-{device_id}", daemon=True)
        self.device_id = device_id
        self.poll_seconds = poll_seconds
        self.stopping = threading.Event()

    def run(self):
        delay = FIRST_RETRY
        while not self.stopping.is_set():
            started = time.monotonic()
            close_old_connections()
            try:
                self._session()
            except DeviceAuthError as exc:
                # Another attempt could lock the account; wait for corrected credentials.
                logger.error("Device %s: %s", self.device_id, exc)
                break
            except DahuaError as exc:
                logger.warning("Device %s: %s", self.device_id, exc)
            except Exception:
                logger.exception("Device %s: listener failed", self.device_id)
            if time.monotonic() - started > MAX_RETRY:
                delay = FIRST_RETRY
            self.stopping.wait(delay)
            delay = min(delay * 2, MAX_RETRY)
        connection.close()

    def _session(self):
        device = AttendanceDevice.objects.get(pk=self.device_id)
        with open_device(device) as adapter:
            events = queue.SimpleQueue()
            if adapter.supports_push:
                # Subscribe first, then read history: nothing can fall in between.
                adapter.subscribe(events.put)
            log = DeviceSyncLog.objects.create(
                device=device, trigger=DeviceSyncLog.Trigger.RECONNECT
            )
            run_event_sync(log, adapter)
            logger.info("Device %s: listening", self.device_id)
            heartbeat = 0.0
            while not self.stopping.is_set():
                if time.monotonic() - heartbeat > HEARTBEAT_SECONDS:
                    AttendanceDevice.objects.filter(pk=device.pk).update(
                        listener_heartbeat_at=timezone.now(), last_seen_at=timezone.now()
                    )
                    heartbeat = time.monotonic()
                if adapter.supports_push:
                    self._receive(device, adapter, events)
                else:
                    self.stopping.wait(self.poll_seconds)
                    pull_events(device, adapter, REALTIME)

    @staticmethod
    def _receive(device, adapter, events):
        try:
            event = events.get(timeout=1)
        except queue.Empty:
            if not adapter.is_alive():
                raise DeviceUnreachable("The connection was lost.") from None
            return
        # A failure ends the session; the history read after reconnecting recovers the event.
        ingest_event(device, event, REALTIME)


def run(stopping, poll_seconds, refresh_seconds=15):
    """Keep one worker per listenable device, following configuration changes."""
    workers = {}
    while not stopping.is_set():
        close_old_connections()
        wanted = {
            device.pk: device.updated_at
            for device in AttendanceDevice.objects.filter(is_active=True).exclude(
                status=AttendanceDevice.Status.AUTH_FAILED
            )
        }
        for pk, (worker, version) in list(workers.items()):
            if wanted.get(pk) != version or not worker.is_alive():
                worker.stopping.set()
                del workers[pk]
        for pk, version in wanted.items():
            if pk not in workers:
                worker = DeviceWorker(pk, poll_seconds)
                worker.start()
                workers[pk] = (worker, version)
        stopping.wait(refresh_seconds)
    for worker, _ in workers.values():
        worker.stopping.set()
    for worker, _ in workers.values():
        worker.join(timeout=10)
