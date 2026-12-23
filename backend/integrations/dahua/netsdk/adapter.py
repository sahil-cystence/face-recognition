"""Dahua NetSDK transport for second-generation access controllers such as the ASI3213A-W.

Follows the "Intelligent Building" programming manual, sections 2.1.6 (events), 2.4.7 (persons,
cards, faces) and 2.3.11 (records), and Dahua's AccessControl2s demo.
"""

import ctypes as c
import logging
from datetime import UTC, datetime

from ..base import (
    AccessEvent,
    AuthMethod,
    DeviceAdapter,
    DeviceInfo,
    DeviceRejected,
    Direction,
)
from ..methods import NETSDK_METHODS
from . import structs as s
from .sdk import NoRecords, get_sdk

logger = logging.getLogger(__name__)

RECORDS_PER_FETCH = 10  # As in Dahua's demo.
ALWAYS_VALID_PERIOD = 255  # As in Dahua's demo.

# NET_ATTENDANCESTATE: sign in, go out, return, sign out, overtime in, overtime out.
_ATTENDANCE_STATES = {
    1: Direction.IN,
    2: Direction.OUT,
    3: Direction.IN,
    4: Direction.OUT,
    5: Direction.IN,
    6: Direction.OUT,
}
_DOOR_DIRECTIONS = {1: Direction.IN, 2: Direction.OUT}


def _text(value):
    return value.decode("utf-8", "replace").strip()


def _utf8(value, size):
    """Encode for a char[size] field, cutting between characters and leaving room for the NUL."""
    return value.encode()[: size - 1].decode("utf-8", "ignore").encode()


def _to_datetime(value, zone):
    """Raises ValueError for the all-zero time of an unset field."""
    return datetime(
        value.year, value.month, value.day, value.hour, value.minute, value.second, tzinfo=zone
    )


def _to_net_time(moment, zone=None):
    local = moment.astimezone(zone) if zone else moment
    return s.NET_TIME(local.year, local.month, local.day, local.hour, local.minute, local.second)


def _raw(struct):
    """Every named field as JSON-safe data. Password fields are not mapped, so cannot leak."""
    result = {}
    for name, _ in struct._fields_:
        if name.startswith("_") or name == "dwSize":
            continue
        value = getattr(struct, name)
        if isinstance(value, bytes):
            value = _text(value)
        elif isinstance(value, c.Structure):
            value = (
                f"{value.year:04}-{value.month:02}-{value.day:02} "
                f"{value.hour:02}:{value.minute:02}:{value.second:02}"
            )
        result[name] = value
    return result


def _direction(attendance_state, door_direction):
    return _ATTENDANCE_STATES.get(attendance_state) or _DOOR_DIRECTIONS.get(
        door_direction, Direction.UNSPECIFIED
    )


def event_from_alarm(info, clock_zone):
    if info.bRealUTC:
        occurred_at = _to_datetime(info.RealUTC, UTC)
    else:
        occurred_at = _to_datetime(info.stuTime, clock_zone).astimezone(UTC)
    return AccessEvent(
        occurred_at=occurred_at,
        user_id=_text(info.szUserID),
        card_number=_text(info.szCardNo),
        auth_method=NETSDK_METHODS.get(info.emOpenMethod, AuthMethod.OTHER),
        method_code=info.emOpenMethod,
        success=bool(info.bStatus),
        error_code=info.nErrorCode,
        direction=_direction(info.emAttendanceState, info.emEventType),
        door=info.nDoor,
        record_number=info.nPunchingRecNo or None,
        raw=_raw(info),
    )


def event_from_record(record, clock_zone):
    if record.nCreateTimeRealUTC:
        occurred_at = datetime.fromtimestamp(record.nCreateTimeRealUTC, UTC)
    else:
        occurred_at = _to_datetime(record.stuTime, clock_zone).astimezone(UTC)
    return AccessEvent(
        occurred_at=occurred_at,
        user_id=_text(record.szUserID),
        card_number=_text(record.szCardNo),
        auth_method=NETSDK_METHODS.get(record.emMethod, AuthMethod.OTHER),
        method_code=record.emMethod,
        success=bool(record.bStatus),
        error_code=record.nErrorCode,
        direction=_direction(record.emAttendanceState, record.emDirection),
        door=record.nDoor,
        record_number=record.nRecNo or None,
        raw=_raw(record),
    )


class NetSDKAdapter(DeviceAdapter):
    supports_push = True

    def connect(self):
        self._sdk = get_sdk()
        self._handle, self._device_info = self._sdk.login(
            self.config.host, self.config.sdk_port, self.config.username, self.config.password
        )

    def disconnect(self):
        self._sdk.stop_listening(self._handle)
        self._sdk.logout(self._handle)

    def is_alive(self):
        return self._sdk.is_connected(self._handle)

    @property
    def _timeout_ms(self):
        return int(self.config.timeout * 1000)

    def get_info(self):
        clock = s.NET_TIME()
        try:
            self._sdk.call(
                "CLIENT_QueryDeviceTime", self._handle, c.byref(clock), self._timeout_ms,
                operation="Reading the device clock",
            )  # fmt: skip
            device_time = _to_datetime(clock, self.config.clock_zone)
        except (DeviceRejected, ValueError):
            device_time = None
        return DeviceInfo(
            serial_number=_text(self._device_info.sSerialNumber), device_time=device_time
        )

    # --- Persons, cards, faces ---------------------------------------------------------------

    def _service(self, service, action, request, reply, operation, ignore=frozenset()):
        """Run one CLIENT_OperateAccess*Service call; returns its NET_EM_FAILCODE (0 = done)."""
        fail_code = c.c_int32(0)
        reply.nMaxRetNum = 1
        reply.pFailCode = c.addressof(fail_code)
        try:
            self._sdk.call(
                f"CLIENT_OperateAccess{service}Service", self._handle, action, c.byref(request),
                c.byref(reply), self._timeout_ms, operation=operation,
            )  # fmt: skip
        except DeviceRejected:
            if not fail_code.value:
                raise
        code = fail_code.value
        if code and code not in ignore:
            reason = s.FAIL_CODES.get(code, "see NET_EM_FAILCODE in dhnetsdk.h")
            raise DeviceRejected(f"{operation}: {reason} (code {code})")
        return code

    def _insert(self, service, info, reply_type, operation, update_action=None):
        request = s.sized(s.NET_IN_ACCESS_SERVICE_INSERT, nInfoNum=1, pInfo=c.addressof(info))
        code = self._service(
            service, s.SERVICE_INSERT, request, s.sized(reply_type), operation,
            ignore=s.ALREADY_THERE if update_action is not None else frozenset(),
        )  # fmt: skip
        if code:  # Already there: this application is the authority, so overwrite.
            self._service(service, update_action, request, s.sized(reply_type), operation)

    def upsert_person(self, person):
        info = s.NET_ACCESS_USER_INFO(
            szUserID=person.user_id.encode(),
            szName=_utf8(person.name, 32),
            szPsw=person.pin.encode(),
            nDoorNum=1,  # nDoors[0] = 0: the only door of a standalone terminal.
            nTimeSectionNum=1,
            stuValidBeginTime=s.NET_TIME(2000, 1, 1, 0, 0, 0),
            stuValidEndTime=s.NET_TIME(2037, 12, 31, 23, 59, 59),
        )
        info.nTimeSectionNo[0] = ALWAYS_VALID_PERIOD
        if len(person.name.encode()) > 31:
            info.bUseNameEx = 1
            info.szNameEx = _utf8(person.name, 128)
        # Per the header this is "insert or update user": an existing person is overwritten.
        self._insert("User", info, s.NET_OUT_ACCESS_USER_SERVICE_INSERT, "Saving the person")

    def set_face(self, user_id, jpeg):
        photo = c.create_string_buffer(jpeg, len(jpeg))
        info = s.NET_ACCESS_FACE_INFO(szUserID=user_id.encode(), nFacePhoto=1)
        info.nInFacePhotoLen[0] = info.nOutFacePhotoLen[0] = len(jpeg)
        info.pFacePhoto[0] = c.addressof(photo)
        self._insert(
            "Face", info, s.NET_OUT_ACCESS_DETAILED_INSERT, "Saving the face", s.FACE_SERVICE_UPDATE
        )

    def capture_face(self, timeout):
        # Dahua documents the capture command for HTTP only, so it needs `http_port` as well.
        from ..cgi.adapter import CGIAdapter

        with CGIAdapter(self.config) as http:
            return http.capture_face(timeout)

    def add_card(self, user_id, card_number):
        info = s.NET_ACCESS_CARD_INFO(szCardNo=card_number.encode(), szUserID=user_id.encode())
        self._insert(
            "Card", info, s.NET_OUT_ACCESS_DETAILED_INSERT, "Saving the card", s.CARD_SERVICE_UPDATE
        )

    def _remove_by_user(self, service, action, user_id, operation):
        request = s.sized(s.NET_IN_ACCESS_ID_REMOVE, nUserNum=1, szUserID=user_id.encode())
        reply = s.sized(s.NET_OUT_ACCESS_ID_REMOVE)
        self._service(service, action, request, reply, operation, ignore=s.NOT_THERE)

    def remove_person(self, user_id):
        self._remove_by_user("User", s.USER_SERVICE_REMOVE, user_id, "Removing the person")

    def remove_face(self, user_id):
        self._remove_by_user("Face", s.FACE_SERVICE_REMOVE, user_id, "Removing the face")

    def remove_card(self, card_number):
        request = s.sized(
            s.NET_IN_ACCESS_CARD_SERVICE_REMOVE, nCardNum=1, szCardNo=card_number.encode()
        )
        reply = s.sized(s.NET_OUT_ACCESS_CARD_SERVICE_REMOVE)
        self._service(
            "Card", s.CARD_SERVICE_REMOVE, request, reply, "Removing the card", ignore=s.NOT_THERE
        )

    # --- Events ------------------------------------------------------------------------------

    def iter_events(self, start, end):
        zone = self.config.clock_zone
        condition = s.sized(
            s.FIND_RECORD_ACCESSCTLCARDREC_CONDITION_EX,
            bTimeEnable=1,
            stStartTime=_to_net_time(start, zone),
            stEndTime=_to_net_time(end, zone),
        )
        request = s.sized(
            s.NET_IN_FIND_RECORD_PARAM,
            emType=s.NET_RECORD_ACCESSCTLCARDREC_EX,
            pQueryCondition=c.addressof(condition),
        )
        reply = s.sized(s.NET_OUT_FIND_RECORD_PARAM)
        try:
            self._sdk.call(
                "CLIENT_FindRecord", self._handle, c.byref(request), c.byref(reply),
                self._timeout_ms, operation="Searching the unlock records",
            )  # fmt: skip
        except NoRecords:
            return
        try:
            while True:
                records = (s.NET_RECORDSET_ACCESS_CTL_CARDREC * RECORDS_PER_FETCH)()
                for record in records:
                    record.dwSize = s.NET_RECORDSET_ACCESS_CTL_CARDREC.SDK_SIZE
                next_request = s.sized(
                    s.NET_IN_FIND_NEXT_RECORD_PARAM,
                    lFindeHandle=reply.lFindeHandle,
                    nFileCount=RECORDS_PER_FETCH,
                )
                next_reply = s.sized(
                    s.NET_OUT_FIND_NEXT_RECORD_PARAM,
                    pRecordList=c.addressof(records),
                    nMaxRecordNum=RECORDS_PER_FETCH,
                )
                try:
                    self._sdk.call(
                        "CLIENT_FindNextRecord", c.byref(next_request), c.byref(next_reply),
                        self._timeout_ms, operation="Reading the unlock records",
                    )  # fmt: skip
                except NoRecords:
                    return
                # Slow devices may return short pages before the end, so only an empty page stops.
                if next_reply.nRetRecordNum <= 0:
                    return
                for record in records[: next_reply.nRetRecordNum]:
                    try:
                        yield event_from_record(record, zone)
                    except ValueError:
                        logger.warning("Skipped record %s: invalid time", record.nRecNo)
        finally:
            self._sdk.close_search(reply.lFindeHandle)

    def subscribe(self, on_event):
        zone = self.config.clock_zone

        def handle(info):
            on_event(event_from_alarm(info, zone))

        self._sdk.listen(self._handle, handle)
