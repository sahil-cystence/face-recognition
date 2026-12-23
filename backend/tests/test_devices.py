import socket
from unittest.mock import patch

from apps.audit.models import AuditLog
from apps.devices.models import AttendanceDevice
from apps.devices.tasks import check_device_health
from integrations.dahua.base import DeviceAuthError, DeviceUnreachable, SDKUnavailable

from .support import APITest, FakeAdapter, make_device, make_employee

URL = "/api/v1/devices/"


class DeviceTests(APITest):
    body = {"name": "Gate", "host": "192.0.2.5", "username": "admin", "password": "s3cret-pw"}

    def test_password_is_encrypted_and_never_returned(self):
        data = self.assertStatus(self.client.post(URL, self.body), 201)
        device = AttendanceDevice.objects.get(pk=data["id"])
        self.assertEqual(device.password, "s3cret-pw")
        self.assertNotIn("s3cret-pw", device.password_encrypted)
        self.assertNotIn("password", data)
        self.assertNotIn("s3cret-pw", str(self.client.get(f"{URL}{device.pk}/").data))
        self.assertNotIn("s3cret-pw", str(list(AuditLog.objects.values())))

    def test_invalid_addresses_and_zones(self):
        for field, value in (
            ("host", "http://x/"),
            ("host", "999.1.1.1"),
            ("host", "a b"),
            ("sdk_port", 70000),
            ("timezone", "Mars/Base"),
        ):
            data = self.assertStatus(self.client.post(URL, {**self.body, field: value}), 400)
            self.assertIn(field, data["errors"])

    def test_moving_a_device_requires_its_password(self):
        """Otherwise the stored password could be sent to an attacker's server."""
        device = make_device()
        url = f"{URL}{device.pk}/"
        self.assertStatus(self.client.patch(url, {"host": "192.0.2.99"}), 400)
        self.assertStatus(self.client.patch(url, {"host": "192.0.2.99", "password": "new"}), 200)

    def test_connection_test_stores_identity(self):
        device = make_device()
        with self.device_online():
            data = self.assertStatus(self.client.post(f"{URL}{device.pk}/test-connection/"), 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["clock_drift_seconds"], 0)
        self.assertEqual(
            (data["device"]["serial_number"], data["device"]["status"]), ("SN-1", "online")
        )

    def test_connection_failures_set_the_right_status(self):
        for error, status in (
            (DeviceAuthError("bad login"), "auth_failed"),
            (DeviceUnreachable("no route"), "offline"),
            (SDKUnavailable("no library"), "unknown"),
        ):
            device, adapter = make_device(name=status), FakeAdapter()
            adapter.errors["connect"] = error
            with self.device_online(adapter):
                data = self.client.post(f"{URL}{device.pk}/test-connection/").data
            self.assertEqual((data["ok"], data["error"]), (False, str(error)))
            self.assertEqual(data["device"]["status"], status)

    def test_background_jobs_stop_after_a_rejected_login(self):
        """Dahua locks an account after repeated failures."""
        device, employee = make_device(status="auth_failed"), make_employee()
        with self.device_online() as adapter:
            self.client.post(f"{URL}{device.pk}/users/", {"employee": employee.pk})
        self.assertEqual(adapter.calls, [])
        self.client.patch(f"{URL}{device.pk}/", {"password": "corrected"})
        with self.device_online(adapter):
            self.client.post(f"{URL}{device.pk}/sync/")
        self.assertIn("E1", adapter.people)

    def test_missing_sdk_does_not_break_the_api(self):
        device = make_device(transport="netsdk")
        with (
            patch(
                "integrations.dahua.netsdk.loader.find_library",
                side_effect=SDKUnavailable("missing"),
            ),
            patch("integrations.dahua.netsdk.sdk._instance", None),
        ):
            data = self.assertStatus(self.client.post(f"{URL}{device.pk}/test-connection/"), 200)
        self.assertEqual((data["ok"], data["error"]), (False, "missing"))

    def test_health_check_probes_without_logging_in(self):
        with socket.create_server(("127.0.0.1", 0)) as server:
            port = server.getsockname()[1]
            up = make_device("up", host="127.0.0.1", sdk_port=port)
            locked = make_device("locked", host="127.0.0.1", sdk_port=port, status="auth_failed")
        with socket.create_server(("127.0.0.1", 0)) as server:
            AttendanceDevice.objects.filter(name="up").update(sdk_port=server.getsockname()[1])
            down = make_device("down", host="127.0.0.1", sdk_port=port)
            check_device_health()
        for device, status in ((up, "online"), (down, "offline"), (locked, "auth_failed")):
            device.refresh_from_db()
            self.assertEqual(device.status, status, device.name)

    def test_status_endpoint(self):
        device = make_device()
        data = self.assertStatus(self.client.get(f"{URL}{device.pk}/status/"), 200)
        self.assertEqual((data["status"], data["last_sync"]), ("unknown", None))
        with self.device_online():
            sync = self.assertStatus(self.client.post(f"{URL}{device.pk}/sync/"), 202)
        self.assertEqual(sync["queued_people"], 0)
        data = self.client.get(f"{URL}{device.pk}/status/").data
        self.assertEqual((data["status"], data["last_sync"]["status"]), ("online", "succeeded"))
