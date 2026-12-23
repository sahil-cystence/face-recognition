from datetime import UTC, date, datetime, time, timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import Role
from apps.attendance.models import AttendanceRecord, DeviceEvent
from apps.attendance.services import ingest_event, pull_events, summarize
from apps.attendance.tasks import sync_all_devices
from apps.devices.models import DeviceSyncLog, DeviceUser
from apps.employees.models import WorkSchedule
from integrations.dahua.base import AuthMethod, DeviceUnreachable, Direction

from .support import APITest, FakeAdapter, access_event, make_device, make_employee

REALTIME, HISTORY = DeviceEvent.Source.REALTIME, DeviceEvent.Source.HISTORY


class IngestionTests(TestCase):
    def setUp(self):
        self.device, self.employee = make_device(), make_employee()
        DeviceUser.objects.create(
            device=self.device, employee=self.employee, device_user_id="E1", status="synced"
        )

    def ingest(self, occurred_at="2026-03-02T04:00:00Z", source=REALTIME, device=None, **changes):
        return ingest_event(device or self.device, access_event(occurred_at, **changes), source)[0]

    def test_face_card_and_pin_create_attendance(self):
        for hour, method in enumerate(("face", "card", "pin", "mixed")):
            row = self.ingest(f"2026-03-02T0{hour}:00:00Z", auth_method=AuthMethod(method))
            self.assertEqual((row.processing, row.attendance.auth_method), ("recorded", method))
            self.assertEqual(row.attendance.occurred_at, row.occurred_at)

    def test_failures_and_remote_unlocks_do_not(self):
        failed = self.ingest(success=False, error_code=0x10)
        remote = self.ingest(auth_method=AuthMethod.OTHER, method_code=5)
        self.assertEqual((failed.outcome, failed.processing), ("failure", "failed_auth"))
        self.assertEqual(remote.processing, "not_attendance")
        self.assertFalse(AttendanceRecord.objects.exists())
        self.assertEqual(DeviceEvent.objects.count(), 2)

    def test_live_event_and_stored_record_are_one_event(self):
        self.ingest()
        self.ingest(source=HISTORY, record_number=55, card_number="AA", method_code=99)
        self.assertEqual((DeviceEvent.objects.count(), AttendanceRecord.objects.count()), (1, 1))

    def test_repeated_punches_within_the_window(self):
        times = ("04:00:00", "04:00:30", "04:01:00", "03:59:45")
        results = [self.ingest(f"2026-03-02T{t}Z").processing for t in times]
        self.assertEqual(results, ["recorded", "repeated", "recorded", "repeated"])

    def test_unknown_person_is_logged_and_settled_once_mapped(self):
        event = {"occurred_at": "2026-03-02T04:00:00Z", "user_id": "9"}
        with self.assertLogs("apps.attendance.services", "WARNING") as logs:
            row = self.ingest(**event)
        self.assertEqual((row.processing, row.employee), ("unknown_user", None))
        self.assertIn("unknown person ID '9'", logs.output[0])
        other = make_employee("E9")
        DeviceUser.objects.create(device=self.device, employee=other, device_user_id="9")
        self.assertEqual(self.ingest(source=HISTORY, **event).processing, "recorded")
        self.assertEqual(AttendanceRecord.objects.get().employee, other)

    def test_person_ids_are_per_device(self):
        row = self.ingest(device=make_device("Other"))
        self.assertEqual(row.processing, "unknown_user")

    def test_events_from_the_future_are_kept_but_not_counted(self):
        row = self.ingest(timezone.now() + timedelta(hours=5))
        self.assertEqual(row.processing, "invalid_time")
        self.assertFalse(AttendanceRecord.objects.exists())

    def test_direction_is_configured_never_alternated(self):
        self.employee.schedule = WorkSchedule.objects.create(
            name="Day", start_time="09:00", end_time="17:00",
            check_in_from="07:00", check_in_until="12:00",
            check_out_from="15:00", check_out_until="01:00",
        )  # fmt: skip
        self.employee.save()
        # Local (+05:00): 09:00, 13:00, 18:00 and 00:30.
        times = ("2026-03-02T04:00Z", "2026-03-02T08:00Z", "2026-03-02T13:00Z", "2026-03-02T19:30Z")
        expected = {
            "unspecified": ["unspecified"] * 4,
            "entry": ["in"] * 4,
            "exit": ["out"] * 4,
            "device": ["out"] * 4,
            "schedule": ["in", "unspecified", "out", "out"],
        }
        for mode, directions in expected.items():
            device = make_device(mode, direction_mode=mode)
            DeviceUser.objects.create(device=device, employee=self.employee, device_user_id="E1")
            rows = [self.ingest(t, device=device, direction=Direction.OUT) for t in times]
            self.assertEqual([row.attendance.direction for row in rows], directions, mode)

    def test_working_day_is_local_and_respects_night_shifts(self):
        late_evening_utc = "2026-03-02T20:30:00Z"  # 01:30 on 3 March in Karachi.
        self.assertEqual(self.ingest(late_evening_utc).attendance.attendance_date, date(2026, 3, 3))
        self.employee.schedule = WorkSchedule.objects.create(
            name="Night", start_time="22:00", end_time="06:00", day_starts_at="12:00"
        )
        self.employee.save()
        row = self.ingest("2026-03-03T20:30:00Z")
        self.assertEqual(row.attendance.attendance_date, date(2026, 3, 3))


class PullTests(TestCase):
    def setUp(self):
        self.device, self.adapter = make_device(), FakeAdapter()
        self.now = timezone.now().replace(microsecond=0)

    def pull(self, **span):
        return pull_events(self.device, self.adapter, HISTORY, **span)

    def cursor(self):
        self.device.refresh_from_db()
        return self.device.event_cursor

    def test_cursor_follows_the_newest_event_and_overlaps(self):
        newest = self.now - timedelta(minutes=1)
        self.adapter.events = [access_event(newest), access_event(self.now - timedelta(hours=2))]
        self.assertEqual(self.pull()["events_created"], 2)
        self.assertEqual(self.cursor(), newest)
        self.assertEqual(
            self.pull(), {"events_fetched": 1, "events_created": 0, "events_failed": 0}
        )
        self.assertEqual(self.adapter.calls[-1][1], newest - timedelta(minutes=5))

    def test_cursor_stays_put_when_something_went_wrong(self):
        self.adapter.events = [access_event(self.now)]
        with (
            patch("apps.attendance.services.ingest_event", side_effect=ValueError),
            self.assertLogs(level="ERROR"),
        ):
            self.assertEqual(self.pull()["events_failed"], 1)
        self.assertIsNone(self.cursor())

    def test_explicit_periods_and_future_events_do_not_move_the_cursor(self):
        self.adapter.events = [access_event(self.now - timedelta(days=5))]
        self.pull(start=self.now - timedelta(days=9), end=self.now)
        self.adapter.events = [access_event(self.now + timedelta(hours=5))]
        self.pull()
        self.assertIsNone(self.cursor())


class SyncAPITests(APITest):
    url = "/api/v1/attendance/sync/"

    def test_history_sync(self):
        device, adapter = make_device(), FakeAdapter()
        adapter.events = [access_event("2026-03-02T04:00:00Z")]
        body = {"device": device.pk, "start": "2026-03-01T00:00:00Z", "end": "2026-03-08T00:00:00Z"}
        with self.device_online(adapter):
            log_id = self.assertStatus(self.client.post(self.url, body), 202)["id"]
        log = self.client.get(f"/api/v1/sync-logs/{log_id}/").data
        self.assertEqual((log["status"], log["events_created"]), ("succeeded", 1))
        for end in ("2026-02-01T00:00:00Z", "2026-05-01T00:00:00Z"):
            self.assertStatus(self.client.post(self.url, {**body, "end": end}), 400)

    def test_failure_is_visible_and_scheduled_runs_do_not_pile_up(self):
        device, adapter = make_device(), FakeAdapter()
        adapter.errors["iter_events"] = DeviceUnreachable("lost")
        with self.device_online(adapter):
            sync_all_devices()
        log = DeviceSyncLog.objects.get()
        self.assertEqual((log.status, log.error, log.trigger), ("failed", "lost", "scheduled"))
        DeviceSyncLog.objects.create(device=device, trigger="manual", status="running")
        sync_all_devices()
        self.assertEqual(DeviceSyncLog.objects.count(), 2)

    def test_bridge_ingestion(self):
        client, device, employee = self.client_as(Role.INTEGRATION), make_device(), make_employee()
        DeviceUser.objects.create(device=device, employee=employee, device_user_id="E1")
        event = {
            "occurred_at": "2026-03-02T09:00:00+05:00", "device_user_id": "E1",
            "auth_method": "pin", "success": True, "raw": {"UserID": "E1", "Password": "4829"},
        }  # fmt: skip
        body = {"device": device.pk, "events": [event, event]}
        url = "/api/v1/device-events/ingest/"
        data = self.assertStatus(client.post(url, body), 200)
        self.assertEqual(data, {"received": 2, "created": 1, "recorded": 1})
        row = DeviceEvent.objects.get()
        self.assertEqual((row.raw, row.occurred_at.hour), ({"UserID": "E1"}, 4))
        for bad in ({"events": []}, {"events": [{**event, "raw": {"a": "\0"}}]}, {"device": 0}):
            self.assertStatus(client.post(url, {**body, **bad}), 400)

    def test_event_list_separates_failures(self):
        device = make_device()
        ingest_event(device, access_event("2026-03-02T04:00:00Z", success=False), REALTIME)
        ingest_event(device, access_event("2026-03-02T05:00:00Z"), REALTIME)
        rows = self.client.get("/api/v1/device-events/", {"outcome": "failure"}).data["results"]
        self.assertEqual([row["processing"] for row in rows], ["failed_auth"])
        self.assertNotIn("raw", rows[0])
        self.assertIn("raw", self.client.get(f"/api/v1/device-events/{rows[0]['id']}/").data)


class SummaryTests(APITest):
    """March 2026: the 2nd is a Monday. The device is in Karachi (+05:00)."""

    def setUp(self):
        super().setUp()
        self.schedule = WorkSchedule.objects.create(
            name="Day", start_time=time(9), end_time=time(17), late_grace_minutes=10
        )
        self.employee = make_employee(schedule=self.schedule)
        self.device = make_device()
        DeviceUser.objects.create(device=self.device, employee=self.employee, device_user_id="E1")

    def punch(self, *moments, device=None):
        for moment in moments:
            ingest_event(device or self.device, access_event(f"{moment}+05:00"), REALTIME)

    def day(self, day="2026-03-02", **query):
        data = self.client.get("/api/v1/attendance/summary/daily/", {"date": day, **query})
        return self.assertStatus(data, 200)["results"]

    def test_first_in_last_out(self):
        self.punch("2026-03-02T09:25:00", "2026-03-02T13:00:00", "2026-03-02T16:30:00")
        (row,) = self.day()
        self.assertEqual(
            [
                row[key]
                for key in (
                    "status",
                    "worked_minutes",
                    "late_minutes",
                    "early_leave_minutes",
                    "punches",
                )
            ],
            ["present", 425, 25, 30, 3],
        )
        self.assertEqual(row["check_in"], "2026-03-02T04:25:00Z")

    def test_grace_period_single_punch_absence_and_day_off(self):
        self.punch("2026-03-02T09:10:00")
        self.assertEqual(
            [(r["status"], r["late_minutes"]) for r in self.day()], [("incomplete", 0)]
        )
        self.assertEqual([r["status"] for r in self.day("2026-03-03")], ["absent"])
        self.assertEqual([r["status"] for r in self.day("2026-03-07")], ["day_off"])

    def test_entry_and_exit_devices(self):
        entry, leave = (
            make_device("In", direction_mode="entry"),
            make_device("Out", direction_mode="exit"),
        )
        for device in (entry, leave):
            DeviceUser.objects.create(device=device, employee=self.employee, device_user_id="E1")
        self.punch("2026-03-02T09:00:00", "2026-03-02T14:00:00", device=entry)
        self.punch("2026-03-02T13:00:00", device=leave)
        (row,) = self.day()
        # The last exit is 13:00; the later entry is not mistaken for a check-out.
        self.assertEqual((row["status"], row["worked_minutes"]), ("present", 240))

    def test_night_shift_lateness(self):
        self.employee.schedule = WorkSchedule.objects.create(
            name="Night", start_time=time(22), end_time=time(6), day_starts_at=time(12)
        )
        self.employee.save()
        self.punch("2026-03-02T22:30:00", "2026-03-03T05:30:00")
        (row,) = self.day()
        self.assertEqual(
            (row["worked_minutes"], row["late_minutes"], row["early_leave_minutes"]), (420, 30, 30)
        )

    def test_filters_and_validation(self):
        make_employee("E2")
        self.assertEqual(len(self.day()), 2)
        self.assertEqual([r["employee_code"] for r in self.day(device=self.device.pk)], ["E1"])
        self.assertEqual(self.day(department=999), [])
        for path, query in (
            ("daily", {"date": "2999-01-01"}),
            ("daily", {"date": "nope"}),
            ("monthly", {"month": "2026-13"}),
            ("monthly", {"month": "0000-01"}),
            ("monthly", {"month": "2999-01"}),
        ):
            url = f"/api/v1/attendance/summary/{path}/"
            self.assertStatus(self.client.get(url, query), 400)

    def test_monthly_totals_and_employment_period(self):
        self.employee.hire_date = date(2026, 3, 9)
        self.employee.save()
        self.punch("2026-03-09T09:00:00", "2026-03-09T17:00:00", "2026-03-10T09:30:00")
        url = "/api/v1/attendance/summary/monthly/"
        (row,) = self.client.get(url, {"month": "2026-03"}).data["results"]
        self.assertEqual(
            {
                k: row[k]
                for k in (
                    "work_days",
                    "present_days",
                    "absent_days",
                    "incomplete_days",
                    "late_days",
                    "worked_minutes",
                )
            },
            {
                "work_days": 17,
                "present_days": 2,
                "absent_days": 15,
                "incomplete_days": 1,
                "late_days": 1,
                "worked_minutes": 480,
            },
        )

    def test_a_page_of_summaries_needs_one_query(self):
        employees = [self.employee, make_employee("E2"), make_employee("E3")]
        self.punch("2026-03-02T09:00:00")
        with self.assertNumQueries(1):
            list(summarize(employees, date(2026, 3, 1), date(2026, 3, 31)))

    def test_history_and_date_filters(self):
        self.punch("2026-03-02T09:00:00", "2026-03-03T09:00:00")
        url = f"/api/v1/employees/{self.employee.pk}/attendance/"
        self.assertEqual(self.client.get(url).data["count"], 2)
        self.assertEqual(self.client.get(url, {"date_from": "2026-03-03"}).data["count"], 1)
        self.assertEqual(self.client.get("/api/v1/employees/0/attendance/").status_code, 404)
        records = "/api/v1/attendance/records/"
        self.assertEqual(self.client.get(records, {"date": "2026-03-02"}).data["count"], 1)
        self.assertEqual(
            datetime(2026, 3, 2, 4, tzinfo=UTC), AttendanceRecord.objects.last().occurred_at
        )
