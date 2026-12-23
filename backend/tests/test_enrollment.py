import io
import json
import threading
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from PIL import Image

from apps.accounts.models import Role
from apps.audit.models import AuditLog
from apps.common.locks import try_lock
from apps.devices.models import AttendanceDevice, DeviceUser
from apps.enrollment.models import CredentialEnrollment, EmployeeFace, EmployeePIN, FaceCapture
from apps.enrollment.services import FACE_MAX_BYTES, reconcile
from apps.enrollment.tasks import delete_expired_captures, retry_pending
from integrations.dahua.base import DeviceRejected, DeviceUnreachable

from .support import APITest, FakeAdapter, make_device, make_employee, photo


class EnrollmentTest(APITest):
    def setUp(self):
        super().setUp()
        self.employee, self.device = make_employee(), make_device()
        self.url = f"/api/v1/employees/{self.employee.pk}"
        self.users_url = f"/api/v1/devices/{self.device.pk}/users/"
        self.adapter = FakeAdapter()

    def upload(self, data=None, name="face.jpg"):
        image = SimpleUploadedFile(name, photo() if data is None else data)
        return self.client.put(f"{self.url}/face/", {"image": image}, format="multipart")

    def assign(self):
        with self.device_online(self.adapter):
            return self.assertStatus(
                self.client.post(self.users_url, {"employee": self.employee.pk}), 202
            )

    def statuses(self):
        rows = self.client.get(f"{self.url}/enrollments/").data["results"]
        return {row["kind"]: row["status"] for row in rows}


class FaceCaptureTests(EnrollmentTest):
    """Scan first, then save the employee."""

    def scan(self, client=None, expected=201):
        with self.device_online(self.adapter):
            response = (client or self.client).post(
                f"/api/v1/devices/{self.device.pk}/capture-face/"
            )
        return self.assertStatus(response, expected)

    def save(self, capture, client=None, code="NEW-1", expected=201):
        with self.device_online(self.adapter):
            response = (client or self.client).post(
                "/api/v1/employees/",
                {"employee_code": code, "full_name": "New Person", "face_capture": capture},
            )
        return self.assertStatus(response, expected)

    def test_scan_then_save(self):
        capture = self.scan()
        self.assertEqual(set(capture), {"id", "device", "created_at", "expires_at"})
        self.assertNotIn(b"JFIF", bytes(FaceCapture.objects.get().image_encrypted))
        employee = self.save(capture["id"])
        self.assertNotIn("face_capture", employee)
        self.assertEqual(self.adapter.faces["NEW-1"][:2], b"\xff\xd8")
        rows = self.client.get(f"/api/v1/employees/{employee['id']}/enrollments/").data["results"]
        self.assertEqual([(row["kind"], row["status"]) for row in rows], [("face", "synced")])
        self.assertFalse(FaceCapture.objects.exists())
        self.save(capture["id"], code="NEW-2", expected=400)  # A scan is good for one person.
        log = json.dumps(list(AuditLog.objects.values("action", "detail")))
        self.assertIn("device.capture_face", log)
        self.assertNotIn(capture["id"], log)

    def test_failed_scan_keeps_nothing(self):
        self.adapter.errors["capture_face"] = DeviceRejected("Nobody was scanned.")
        self.assertEqual(self.scan(expected=409)["message"], "Nobody was scanned.")
        del self.adapter.errors["capture_face"]
        with patch.object(self.adapter, "capture_face", return_value=b"not a picture"):
            self.scan(expected=409)
        with try_lock(f"capture:{self.device.pk}"):
            self.assertIn("Another scan", self.scan(expected=409)["message"])
        self.device.is_active = False
        self.device.save()
        self.scan(expected=409)
        self.assertFalse(FaceCapture.objects.exists())

    def test_scan_belongs_to_its_user_and_expires(self):
        capture = self.scan()["id"]
        hr = self.client_as(Role.HR)
        self.save(capture, client=hr, expected=400)
        self.save(self.scan(client=hr)["id"], client=hr, code="NEW-3")
        self.scan(client=self.client_as(Role.VIEWER), expected=403)
        FaceCapture.objects.update(created_at=timezone.now() - FaceCapture.LIFETIME)
        self.save(capture, expected=400)
        delete_expired_captures()
        self.assertFalse(FaceCapture.objects.exists())

    def test_invalid_details_keep_the_scan(self):
        capture = self.scan()["id"]
        self.save(capture, code="E1", expected=400)
        DeviceUser.objects.create(
            device=self.device, employee=self.employee, device_user_id="NEW-1"
        )
        self.assertIn("employee_code", self.save(capture, expected=400)["errors"])
        self.save(capture, code="NEW-2")

    def test_scan_is_only_for_new_employees(self):
        capture = self.scan()["id"]
        url = f"/api/v1/employees/{self.employee.pk}/"
        self.assertStatus(self.client.patch(url, {"face_capture": capture}), 400)


class FaceTests(EnrollmentTest):
    def test_photo_is_normalized_encrypted_and_never_returned(self):
        exif = Image.Exif()
        exif[0x010E] = "secret location"
        original = photo((3000, 4000), exif=exif, quality=100)
        data = self.assertStatus(self.upload(original), 200)
        self.assertEqual(set(data), {"employee", "created_at", "updated_at"})
        face = EmployeeFace.objects.get()
        self.assertNotIn(b"JFIF", bytes(face.image_encrypted))
        self.assertLessEqual(len(face.jpeg), FACE_MAX_BYTES)
        stored = Image.open(io.BytesIO(face.jpeg))
        self.assertEqual(
            (stored.format, stored.size, dict(stored.getexif())), ("JPEG", (810, 1080), {})
        )

    def test_unsuitable_uploads(self):
        for data in (b"", b"<svg/>", photo()[:300], photo((100, 100)), photo(fmt="GIF")):
            self.assertStatus(self.upload(data), 400)
        with self.settings(FACE_UPLOAD_MAX_BYTES=1000):
            self.assertStatus(self.upload(), 400)
        self.assertFalse(EmployeeFace.objects.exists())

    def test_enroll_replace_and_remove(self):
        self.upload()
        with self.device_online(self.adapter):
            data = self.client.post(f"{self.url}/face/enroll/", {"devices": [self.device.pk]})
        self.assertStatus(data, 202)
        self.assertEqual(self.statuses(), {"face": "synced"})
        first = self.adapter.faces["E1"]
        with self.device_online(self.adapter):
            self.upload(photo((600, 600)))
        self.assertNotEqual(self.adapter.faces["E1"], first)
        with self.device_online(self.adapter):
            self.assertStatus(self.client.delete(f"{self.url}/face/"), 204)
        self.assertEqual((self.adapter.faces, self.statuses()), ({}, {"face": "removed"}))
        self.assertFalse(EmployeeFace.objects.exists())

    def test_enroll_requires_a_photo_and_an_active_device(self):
        url = f"{self.url}/face/enroll/"
        self.assertStatus(self.client.post(url, {"devices": [self.device.pk]}), 409)
        self.upload()
        AttendanceDevice.objects.update(is_active=False)
        self.assertStatus(self.client.post(url, {"devices": [self.device.pk]}), 400)

    def test_rejected_photo_reports_the_reason_and_can_be_retried(self):
        self.upload()
        self.adapter.errors["set_face"] = DeviceRejected("no face was found in the photo")
        self.assign()
        row = self.client.get(f"{self.url}/enrollments/").data["results"][0]
        self.assertEqual(
            (row["status"], row["message"]), ("failed", "no face was found in the photo")
        )
        self.adapter.errors.clear()
        with self.device_online(self.adapter):
            data = self.client.post(f"/api/v1/devices/{self.device.pk}/sync/").data
        self.assertEqual((data["queued_people"], self.statuses()), (1, {"face": "synced"}))
        for query, count in (({"device": self.device.pk}, 1), ({"device": 0}, 0)):
            rows = self.client.get(f"{self.url}/enrollments/", query).data
            self.assertEqual(rows["count"], count)


class CardAndPinTests(EnrollmentTest):
    def test_card_lifecycle(self):
        self.assign()
        with self.device_online(self.adapter):
            card = self.client.post(f"{self.url}/cards/", {"card_number": "fb66983b"})
        card = self.assertStatus(card, 201)
        self.assertEqual(self.adapter.cards, {"FB66983B": "E1"})
        other = make_employee("E2")
        other_url = f"/api/v1/employees/{other.pk}/cards/"
        self.assertStatus(self.client.post(other_url, {"card_number": "FB66983B"}), 400)
        with self.device_online(self.adapter):
            self.assertStatus(self.client.delete(f"{self.url}/cards/{card['id']}/"), 204)
        self.assertEqual(self.adapter.cards, {})
        self.assertEqual(self.client.get(f"{self.url}/cards/").data["count"], 0)
        self.assertStatus(self.client.post(other_url, {"card_number": "FB66983B"}), 201)

    def test_several_cards_per_employee(self):
        for number in ("AAAA1111", "BBBB2222"):
            self.assertStatus(self.client.post(f"{self.url}/cards/", {"card_number": number}), 201)
        self.assertStatus(self.client.post(f"{self.url}/cards/", {"card_number": "XYZ"}), 400)
        self.assign()
        self.assertEqual(set(self.adapter.cards), {"AAAA1111", "BBBB2222"})

    def test_card_of_another_employee_cannot_be_removed(self):
        card = self.client.post(f"{self.url}/cards/", {"card_number": "AAAA1111"}).data
        other = make_employee("E2")
        self.assertStatus(
            self.client.delete(f"/api/v1/employees/{other.pk}/cards/{card['id']}/"), 404
        )

    def test_pin_is_encrypted_sent_and_never_shown(self):
        self.assign()
        with self.device_online(self.adapter):
            data = self.assertStatus(self.client.put(f"{self.url}/pin/", {"pin": "482913"}), 200)
        self.assertEqual(set(data), {"is_set", "updated_at"})
        pin = EmployeePIN.objects.get()
        self.assertEqual((pin.value, "482913" in pin.pin_encrypted), ("482913", False))
        self.assertEqual(self.adapter.people["E1"].pin, "482913")
        self.assertNotIn("482913", repr(self.adapter.people["E1"]))
        self.assertNotIn("482913", str(list(AuditLog.objects.values())))
        with self.device_online(self.adapter):
            self.assertStatus(self.client.delete(f"{self.url}/pin/"), 204)
        self.assertEqual(self.adapter.people["E1"].pin, "")
        self.assertEqual(self.statuses(), {"pin": "removed"})

    def test_invalid_pins(self):
        for pin in ("123", "123456789", "12a4", "", "١٢٣٤"):
            self.assertStatus(self.client.put(f"{self.url}/pin/", {"pin": pin}), 400)


class SyncTests(EnrollmentTest):
    def test_offline_device_catches_up_later(self):
        self.adapter.errors["connect"] = DeviceUnreachable("no route")
        self.assertEqual(self.assign()["status"], "pending")
        user = DeviceUser.objects.get()
        self.assertEqual((user.status, user.message), ("pending", "no route"))
        self.adapter.errors.clear()
        with self.device_online(self.adapter):
            retry_pending()  # Still marked offline: not attempted.
        self.assertEqual(self.adapter.people, {})
        self.device.mark("online")
        with self.device_online(self.adapter):
            retry_pending()
        self.assertIn("E1", self.adapter.people)

    def test_connection_loss_keeps_finished_work(self):
        self.client.post(f"{self.url}/cards/", {"card_number": "AAAA1111"})
        self.upload()
        self.adapter.errors["set_face"] = DeviceUnreachable("lost")
        self.assign()
        self.assertEqual(DeviceUser.objects.get().status, "synced")
        self.assertEqual(self.statuses()["face"], "pending")

    def test_change_during_a_sync_is_not_lost(self):
        self.upload()
        self.assign()
        enrollment = CredentialEnrollment.objects.get()
        enrollment.request("pending")

        def replaced_meanwhile(user_id, jpeg):
            CredentialEnrollment.objects.get().request("pending")

        with (
            patch.object(self.adapter, "set_face", replaced_meanwhile),
            self.device_online(self.adapter),
        ):
            reconcile(DeviceUser.objects.get().pk)
        self.assertEqual(self.statuses(), {"face": "pending"})

    def test_refused_removal_is_never_reported_as_done(self):
        self.assign()
        self.adapter.errors["remove_person"] = DeviceRejected("busy")
        url = f"{self.users_url}{self.employee.pk}/"
        with self.device_online(self.adapter):
            self.assertStatus(self.client.delete(url), 202)
        self.assertEqual(DeviceUser.objects.get().status, "removing")
        with self.device_online(self.adapter):  # A device sync must not re-add the person.
            self.client.post(f"/api/v1/devices/{self.device.pk}/sync/")
        self.assertNotIn(("upsert_person", "E1"), self.adapter.calls[2:])
        self.adapter.errors.clear()
        with self.device_online(self.adapter):
            retry_pending()
        self.assertEqual((DeviceUser.objects.get().status, self.adapter.people), ("removed", {}))

    def test_removal_deletes_every_credential(self):
        self.client.post(f"{self.url}/cards/", {"card_number": "AAAA1111"})
        self.upload()
        self.assign()
        with self.device_online(self.adapter):
            self.client.delete(f"{self.users_url}{self.employee.pk}/")
        self.assertEqual(
            (self.adapter.people, self.adapter.faces, self.adapter.cards), ({}, {}, {})
        )
        self.assertEqual(self.statuses(), {"card": "removed", "face": "removed"})

    def test_a_credential_exists_once_per_device(self):
        """Enforced by the database on SQLite as well as PostgreSQL."""
        self.client.post(f"{self.url}/cards/", {"card_number": "AAAA1111"})
        self.upload()
        self.assign()
        for enrollment in CredentialEnrollment.objects.all():
            enrollment.pk = None
            with self.assertRaises(IntegrityError, msg=enrollment.kind), transaction.atomic():
                enrollment.save(force_insert=True)

    def test_only_one_thread_updates_a_person_on_a_device(self):
        results = []

        def attempt():
            with try_lock("person") as acquired:
                results.append(acquired)
            connection.close()

        with try_lock("person") as acquired:
            results.append(acquired)
            thread = threading.Thread(target=attempt)
            thread.start()
            thread.join(10)
        attempt_after = threading.Thread(target=attempt)
        attempt_after.start()
        attempt_after.join(10)
        self.assertEqual(results, [True, False, True])

    def test_device_ids_are_not_shared_or_changed(self):
        body = {"employee": self.employee.pk, "device_user_id": "7"}
        self.assertStatus(self.client.post(self.users_url, body), 202)
        other = make_employee("E2")
        self.assertStatus(
            self.client.post(self.users_url, {"employee": other.pk, "device_user_id": "7"}), 400
        )
        self.assertStatus(self.client.post(self.users_url, {**body, "device_user_id": "8"}), 400)
        self.assertEqual(self.client.get(self.users_url).data["count"], 1)
