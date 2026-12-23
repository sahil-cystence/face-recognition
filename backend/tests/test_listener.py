"""The listener with a fake device, on real threads and connections."""

import threading
import time
from datetime import timedelta
from unittest.mock import patch

from django.db import connection
from django.test import TransactionTestCase
from django.utils import timezone

from apps.attendance import listener
from apps.attendance.models import AttendanceRecord, DeviceEvent
from apps.attendance.services import ingest_event
from apps.devices.models import DeviceUser
from integrations.dahua.base import DeviceAuthError, DeviceUnreachable

from .support import FakeAdapter, access_event, make_device, make_employee


class PushAdapter(FakeAdapter):
    supports_push = True
    alive = True

    def subscribe(self, callback):
        self._call("subscribe")
        self.push = callback

    def is_alive(self):
        return self.alive


class ListenerTests(TransactionTestCase):
    def setUp(self):
        self.device, self.employee = make_device(), make_employee()
        DeviceUser.objects.create(device=self.device, employee=self.employee, device_user_id="E1")
        self.now = timezone.now().replace(microsecond=0)

    def wait_for(self, condition):
        deadline = time.monotonic() + 10
        while not condition():
            self.assertLess(time.monotonic(), deadline, "timed out")
            time.sleep(0.02)

    def listen(self, *adapters):
        """Run the listener; each new connection gets the next adapter."""
        stopping, remaining = threading.Event(), list(adapters)
        create = patch(
            "apps.devices.services.create_adapter",
            side_effect=lambda *_: remaining.pop(0) if len(remaining) > 1 else remaining[0],
        )
        retry = patch.object(listener, "FIRST_RETRY", 0.05)
        logs = self.assertLogs("apps.attendance.listener", "INFO")
        for context in (create, retry, logs):
            context.__enter__()
            self.addCleanup(context.__exit__, None, None, None)

        def main():
            listener.run(stopping, poll_seconds=0.05, refresh_seconds=0.05)
            connection.close()

        thread = threading.Thread(target=main)
        thread.start()
        self.addCleanup(thread.join, 15)
        self.addCleanup(stopping.set)

    def test_push_reconnect_and_catch_up(self):
        first, second = PushAdapter(), PushAdapter()
        self.listen(first, second)
        self.wait_for(lambda: hasattr(first, "push"))
        first.push(access_event(self.now - timedelta(minutes=30)))
        self.wait_for(lambda: AttendanceRecord.objects.count() == 1)
        # A punch during the outage is only in the device's memory.
        second.events = [access_event(self.now - timedelta(minutes=10))]
        first.alive = False
        self.wait_for(lambda: AttendanceRecord.objects.count() == 2)
        names = [call[0] for call in second.calls]
        self.assertLess(names.index("subscribe"), names.index("iter_events"))
        sources = DeviceEvent.objects.order_by("occurred_at").values_list("source", flat=True)
        self.assertEqual(list(sources), ["realtime", "history"])

    def test_devices_without_push_are_polled(self):
        adapter = FakeAdapter()
        self.listen(adapter)
        self.wait_for(lambda: len([c for c in adapter.calls if c[0] == "iter_events"]) > 1)
        adapter.events = [access_event(self.now)]
        self.wait_for(lambda: AttendanceRecord.objects.count() == 1)
        self.device.refresh_from_db()
        self.assertIsNotNone(self.device.listener_heartbeat_at)

    def test_unreachable_is_retried_but_a_rejected_login_is_not(self):
        offline, locked = FakeAdapter(), FakeAdapter()
        offline.errors["connect"] = DeviceUnreachable("no route")
        locked.errors["connect"] = DeviceAuthError("bad login")
        self.listen(offline, locked)
        self.wait_for(lambda: locked.calls)
        time.sleep(0.5)
        logins = [call for call in locked.calls if call[0] == "connect"]
        self.assertEqual(len(logins), 1)
        self.device.refresh_from_db()
        self.assertEqual(self.device.status, "auth_failed")


class ParallelIngestionTests(TransactionTestCase):
    def ingest_together(self, events):
        barrier, results = threading.Barrier(len(events)), []

        def work(event):
            barrier.wait()
            results.append(ingest_event(self.device, event, DeviceEvent.Source.REALTIME)[1])
            connection.close()

        threads = [threading.Thread(target=work, args=(event,)) for event in events]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(15)
        return results

    def test_simultaneous_copies_and_near_duplicates_give_one_record(self):
        self.device, employee = make_device(), make_employee()
        DeviceUser.objects.create(device=self.device, employee=employee, device_user_id="E1")
        moment = timezone.now() - timedelta(hours=1)
        self.assertEqual(
            sorted(self.ingest_together([access_event(moment)] * 4)), [False] * 3 + [True]
        )
        later = [access_event(moment + timedelta(minutes=5, seconds=n)) for n in range(4)]
        self.assertEqual(self.ingest_together(later), [True] * 4)
        self.assertEqual(AttendanceRecord.objects.count(), 2)
