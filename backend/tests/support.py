"""Shared helpers. FakeAdapter stands in for a device: these tests involve no hardware."""

import io
from contextlib import contextmanager
from datetime import UTC, datetime
from unittest.mock import patch

from PIL import Image
from rest_framework.test import APIClient, APITestCase

from apps.accounts.models import Role, User
from apps.devices.models import AttendanceDevice
from apps.employees.models import Employee
from integrations.dahua.base import AccessEvent, AuthMethod, DeviceAdapter, DeviceInfo, Direction


class FakeAdapter(DeviceAdapter):
    """Remembers what was written to it. Exceptions can be planted per method name."""

    supports_push = False

    def __init__(self):
        super().__init__(config=None)
        self.people, self.faces, self.cards = {}, {}, {}
        self.events, self.calls, self.errors = [], [], {}

    def _call(self, name, *args):
        self.calls.append((name, *args))
        if name in self.errors:
            raise self.errors[name]

    def connect(self):
        self._call("connect")

    def disconnect(self):
        self._call("disconnect")

    def get_info(self):
        self._call("get_info")
        return DeviceInfo("SN-1", "ASI3213A-W", "1.0", datetime.now(UTC))

    def upsert_person(self, person):
        self._call("upsert_person", person.user_id)
        self.people[person.user_id] = person

    def remove_person(self, user_id):
        self._call("remove_person", user_id)
        self.people.pop(user_id, None)

    def set_face(self, user_id, jpeg):
        self._call("set_face", user_id)
        self.faces[user_id] = jpeg

    def capture_face(self, timeout):
        self._call("capture_face", timeout)
        return photo()

    def remove_face(self, user_id):
        self._call("remove_face", user_id)
        self.faces.pop(user_id, None)

    def add_card(self, user_id, card_number):
        self._call("add_card", user_id, card_number)
        self.cards[card_number] = user_id

    def remove_card(self, card_number):
        self._call("remove_card", card_number)
        self.cards.pop(card_number, None)

    def iter_events(self, start, end):
        self._call("iter_events", start, end)
        yield from (event for event in self.events if start <= event.occurred_at <= end)


def access_event(occurred_at, user_id="E1", **changes):
    if isinstance(occurred_at, str):
        occurred_at = datetime.fromisoformat(occurred_at)
    values = {
        "card_number": "",
        "auth_method": AuthMethod.FACE,
        "method_code": 16,
        "success": True,
        "error_code": 0,
        "direction": Direction.UNSPECIFIED,
        "door": 0,
        "record_number": None,
        "raw": {"szUserID": user_id},
    }
    return AccessEvent(occurred_at=occurred_at, user_id=user_id, **{**values, **changes})


def photo(size=(400, 500), fmt="JPEG", **save):
    output = io.BytesIO()
    Image.new("RGB", size, "tan").save(output, fmt, **save)
    return output.getvalue()


def make_device(name="Gate", **values):
    device = AttendanceDevice(
        **{"name": name, "host": "192.0.2.10", "username": "admin", "timezone": "Asia/Karachi"}
        | values
    )
    device.password = "device-secret"
    device.save()
    return device


def make_employee(code="E1", **values):
    return Employee.objects.create(employee_code=code, **{"full_name": f"Person {code}"} | values)


class APITest(APITestCase):
    """Client signed in as `role`; background jobs run inline once a transaction commits."""

    role = Role.ADMIN

    def setUp(self):
        self.user = User.objects.create(username="tester", role=self.role)
        self.client.force_authenticate(self.user)

    def client_as(self, role):
        client = APIClient()
        client.force_authenticate(User.objects.create(username=f"user-{role}", role=role))
        return client

    @contextmanager
    def device_online(self, adapter=None):
        """Connect devices to a FakeAdapter and run the queued background work."""
        adapter = adapter or FakeAdapter()
        with (
            patch("apps.devices.services.create_adapter", return_value=adapter),
            self.captureOnCommitCallbacks(execute=True),
        ):
            yield adapter

    def assertStatus(self, response, expected):
        self.assertEqual(response.status_code, expected, getattr(response, "data", None))
        return response.data
