"""Turns device events into attendance. Knows nothing about how events were transported."""

import hashlib
import logging
from datetime import datetime, timedelta

from django.conf import settings
from django.db import InterfaceError, OperationalError, transaction
from django.utils import timezone

from apps.devices.models import AttendanceDevice, DeviceSyncLog, DeviceUser
from apps.devices.services import open_device
from apps.employees.models import Employee
from integrations.dahua.base import DahuaError

from .models import AttendanceRecord, AuthMethod, DeviceEvent, Direction

logger = logging.getLogger(__name__)
Processing = DeviceEvent.Processing
DirectionMode = AttendanceDevice.DirectionMode

ATTENDANCE_METHODS = {AuthMethod.FACE, AuthMethod.CARD, AuthMethod.PIN, AuthMethod.MIXED}
CLOCK_TOLERANCE = timedelta(minutes=10)
# Re-read a little before the cursor: records can be stored late or share a second.
CURSOR_OVERLAP = timedelta(minutes=5)
FIRST_PULL = timedelta(days=1)


def _dedup_key(event):
    """Identical for the live event and the stored record of one punch, over either transport.

    The record number is not used: it restarts after a factory reset.
    """
    person = event.user_id or f"card:{event.card_number}"
    parts = (
        int(event.occurred_at.timestamp()),
        person,
        str(event.auth_method),
        event.success,
        event.door,
    )
    return hashlib.sha256(repr(parts).encode()).hexdigest()


@transaction.atomic
def ingest_event(device, event, source):
    """Store one AccessEvent and derive attendance. Safe to repeat and to run in parallel."""
    row, created = DeviceEvent.objects.get_or_create(
        device=device,
        dedup_key=_dedup_key(event),
        defaults={
            "source": source,
            "occurred_at": event.occurred_at,
            "device_user_id": event.user_id[:64],
            "card_number": event.card_number[:64],
            "auth_method": str(event.auth_method),
            "method_code": event.method_code,
            "outcome": DeviceEvent.Outcome.SUCCESS
            if event.success
            else DeviceEvent.Outcome.FAILURE,
            "error_code": event.error_code,
            "direction": str(event.direction),
            "door": event.door,
            "record_number": event.record_number,
            "raw": event.raw,
            "processing": Processing.UNKNOWN_USER,
        },
    )
    # A person may be mapped after the fact; reading the same event again then settles it.
    if created or row.processing == Processing.UNKNOWN_USER:
        row.processing = _process(device, row, log_unknown=created)
        row.save(update_fields=["processing", "employee"])
    return row, created


def _process(device, row, log_unknown):
    device_user = (
        DeviceUser.objects.filter(device=device, device_user_id=row.device_user_id).first()
        if row.device_user_id
        else None
    )
    if device_user:
        row.employee_id = device_user.employee_id
    if row.outcome == DeviceEvent.Outcome.FAILURE:
        return Processing.FAILED_AUTH
    if row.auth_method not in ATTENDANCE_METHODS:
        return Processing.NOT_ATTENDANCE
    if row.occurred_at > timezone.now() + CLOCK_TOLERANCE:
        logger.warning("Device %s: event %s is in the future; check its clock", device.pk, row.pk)
        return Processing.INVALID_TIME
    if device_user is None:
        if log_unknown:
            logger.warning(
                "Device %s: event %s has unknown person ID %r",
                device.pk,
                row.pk,
                row.device_user_id,
            )
        return Processing.UNKNOWN_USER

    # The lock serializes near-simultaneous punches of one person.
    employee = (
        Employee.objects.select_for_update(of=("self",))
        .select_related("schedule")
        .get(pk=device_user.employee_id)
    )
    local = row.occurred_at.astimezone(device.zone)
    direction = _resolve_direction(device, employee.schedule, row, local)
    window = timedelta(seconds=settings.ATTENDANCE_DUPLICATE_WINDOW_SECONDS)
    if AttendanceRecord.objects.filter(
        employee=employee,
        device=device,
        direction=direction,
        occurred_at__gt=row.occurred_at - window,
        occurred_at__lt=row.occurred_at + window,
    ).exists():
        return Processing.REPEATED
    AttendanceRecord.objects.create(
        event=row,
        employee=employee,
        device=device,
        occurred_at=row.occurred_at,
        attendance_date=_attendance_date(employee.schedule, local),
        direction=direction,
        auth_method=row.auth_method,
    )
    return Processing.RECORDED


def _attendance_date(schedule, local):
    if schedule and local.time() < schedule.day_starts_at:
        return local.date() - timedelta(days=1)
    return local.date()


def _in_window(moment, start, end):
    if start is None or end is None:
        return False
    if start <= end:
        return start <= moment <= end
    return moment >= start or moment <= end  # The window spans midnight.


def _resolve_direction(device, schedule, row, local):
    """Direction comes from configuration only. It is never guessed by alternating in and out."""
    if device.direction_mode == DirectionMode.ENTRY:
        return Direction.IN
    if device.direction_mode == DirectionMode.EXIT:
        return Direction.OUT
    if device.direction_mode == DirectionMode.DEVICE:
        return row.direction
    if device.direction_mode == DirectionMode.SCHEDULE and schedule:
        if _in_window(local.time(), schedule.check_in_from, schedule.check_in_until):
            return Direction.IN
        if _in_window(local.time(), schedule.check_out_from, schedule.check_out_until):
            return Direction.OUT
    return Direction.UNSPECIFIED


# --- Historical synchronization -------------------------------------------------


def pull_events(device, adapter, source, start=None, end=None):
    """Read stored records. Without `start`, continue after the last complete pull."""
    continuing = start is None
    if continuing:
        start = (
            device.event_cursor - CURSOR_OVERLAP
            if device.event_cursor
            else timezone.now() - FIRST_PULL
        )
    # The device clock may be ahead of ours, so an open end reaches into the future.
    end = end or timezone.now() + timedelta(days=1)
    counts = {"events_fetched": 0, "events_created": 0, "events_failed": 0}
    newest = device.event_cursor
    for event in adapter.iter_events(start, end):
        counts["events_fetched"] += 1
        try:
            row, created = ingest_event(device, event, source)
        except (OperationalError, InterfaceError):
            raise  # The database is gone: stop, and re-read everything next time.
        except Exception:
            counts["events_failed"] += 1
            logger.exception("Device %s: could not store an event", device.pk)
            continue
        counts["events_created"] += created
        if row.processing != Processing.INVALID_TIME:
            newest = max(newest or row.occurred_at, row.occurred_at)
    if continuing and newest and not counts["events_failed"] and newest != device.event_cursor:
        AttendanceDevice.objects.filter(pk=device.pk).update(event_cursor=newest)
        device.event_cursor = newest
    return counts


def request_event_sync(device, trigger, *, start=None, end=None, user=None):
    from .tasks import sync_device_events

    log = DeviceSyncLog.objects.create(
        device=device, trigger=trigger, range_start=start, range_end=end, requested_by=user
    )
    transaction.on_commit(lambda: sync_device_events.delay(log.pk), robust=True)
    return log


def run_event_sync(log, adapter=None):
    """Execute a DeviceSyncLog, over `adapter` when the caller is already connected."""
    log.status, log.started_at = DeviceSyncLog.Status.RUNNING, timezone.now()
    log.save(update_fields=["status", "started_at"])
    source = DeviceEvent.Source.HISTORY
    try:
        if adapter:
            counts = pull_events(log.device, adapter, source, log.range_start, log.range_end)
        else:
            with open_device(log.device) as adapter:
                counts = pull_events(log.device, adapter, source, log.range_start, log.range_end)
    except Exception as exc:
        log.status = DeviceSyncLog.Status.FAILED
        log.error = (
            str(exc)[:300] if isinstance(exc, DahuaError) else "Internal error; see the log."
        )
        log.finished_at = timezone.now()
        log.save(update_fields=["status", "error", "finished_at"])
        raise
    for name, value in counts.items():
        setattr(log, name, value)
    log.status, log.finished_at = DeviceSyncLog.Status.SUCCEEDED, timezone.now()
    if log.events_failed:
        log.error = "Some events could not be stored; see the log."
    log.save()


# --- Summaries --------------------------------------------------------------------


def today():
    import zoneinfo

    return timezone.now().astimezone(zoneinfo.ZoneInfo(settings.ATTENDANCE_TIME_ZONE)).date()


def _minutes(delta):
    return int(delta.total_seconds() // 60)


def summarize_day(employee, date, records):
    """First check-in and last check-out of one working day.

    shortcut: worked time is the span between them, so breaks are not deducted; pair entry and
    exit punches once breaks have to be tracked.
    """
    schedule = employee.schedule
    records = sorted(records, key=lambda record: record.occurred_at)
    check_in = next((r for r in records if r.direction != Direction.OUT), None)
    check_out = next((r for r in reversed(records) if r.direction != Direction.IN), None)
    if check_in and check_out and check_out.occurred_at <= check_in.occurred_at:
        check_out = None
    is_work_day = schedule is None or date.weekday() in schedule.work_days
    summary = {
        "employee": employee.pk,
        "employee_code": employee.employee_code,
        "employee_name": employee.full_name,
        "department": employee.department_id,
        "department_name": employee.department.name if employee.department else None,
        "date": date,
        "is_work_day": is_work_day,
        "status": "day_off",
        "check_in": check_in.occurred_at if check_in else None,
        "check_out": check_out.occurred_at if check_out else None,
        "worked_minutes": None,
        "late_minutes": 0,
        "early_leave_minutes": 0,
        "punches": len(records),
    }
    if check_in and check_out:
        summary["status"] = "present"
        summary["worked_minutes"] = _minutes(check_out.occurred_at - check_in.occurred_at)
    elif records:
        summary["status"] = "incomplete"
    elif is_work_day:
        summary["status"] = "absent"

    if schedule and is_work_day:
        overnight = schedule.end_time <= schedule.start_time
        if check_in:
            zone = check_in.device.zone
            start = datetime.combine(date, schedule.start_time, zone)
            late = _minutes(check_in.occurred_at - start)
            if late > schedule.late_grace_minutes:
                summary["late_minutes"] = late
        if check_out:
            zone = check_out.device.zone
            end = datetime.combine(date + timedelta(days=overnight), schedule.end_time, zone)
            summary["early_leave_minutes"] = max(0, _minutes(end - check_out.occurred_at))
    return summary


def summarize(employees, first, last):
    """Yield (employee, [day summaries]) for a page of employees, using a single query."""
    employees = list(employees)
    grouped = {}
    for record in AttendanceRecord.objects.filter(
        employee__in=employees, attendance_date__range=(first, last)
    ).select_related("device"):
        grouped.setdefault((record.employee_id, record.attendance_date), []).append(record)
    days = [first + timedelta(days=offset) for offset in range((last - first).days + 1)]
    for employee in employees:
        zone = timezone.get_default_timezone()
        left = employee.deactivated_at.astimezone(zone).date() if employee.deactivated_at else None
        yield (
            employee,
            [
                summarize_day(employee, day, grouped.get((employee.pk, day), []))
                for day in days
                # Days outside the employment are not absences, but punches always show.
                if (employee.pk, day) in grouped
                or not ((employee.hire_date and day < employee.hire_date) or (left and day > left))
            ],
        )
