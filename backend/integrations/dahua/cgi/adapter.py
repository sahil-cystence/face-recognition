"""Dahua HTTP CGI transport.

Source: "HTTP API" specification 3.26, sections 4.6 (system), 12.1.7 (records) and 12.4 (access
users, cards and faces, V2). Section numbers are quoted next to each call. Not every model or
firmware implements all of them; a refusal surfaces as DeviceRejected or DeviceUnsupported.
"""

import base64
import re
import time
from datetime import UTC, datetime, timedelta

import requests
from requests.auth import HTTPDigestAuth

from ..base import (
    AccessEvent,
    AuthMethod,
    DeviceAdapter,
    DeviceAuthError,
    DeviceInfo,
    DeviceRejected,
    DeviceUnreachable,
    DeviceUnsupported,
    Direction,
)
from ..methods import CGI_METHODS
from ..redact import redact

RECORDS_PER_QUERY = 1000  # The device default maximum is 1024.
CAPTURE_HEARTBEAT = 2  # Seconds; must stay below the connection timeout.
VALID_FROM = "2000-01-01 00:00:00"
VALID_TO = "2037-12-31 23:59:59"


def parse_key_values(text):
    """`a=1` lines to a dict. Values may themselves contain '='."""
    pairs = (line.split("=", 1) for line in text.splitlines() if "=" in line)
    return {key.strip(): value.strip() for key, value in pairs}


def parse_records(text):
    """`records[0].UserID=7` lines to a list of dicts, plus the reported total."""
    values = parse_key_values(text)
    records = {}
    for key, value in values.items():
        match = re.fullmatch(r"records\[(\d+)\]\.(.+)", key)
        if match:
            records.setdefault(int(match[1]), {})[match[2]] = value
    rows = [records[index] for index in sorted(records)]
    return rows, int(values.get("totalCount") or len(rows))


def iter_parts(chunks):
    """Split a multipart/x-mixed-replace stream into (content type, body) as parts arrive."""
    buffer = b""
    for chunk in chunks:
        buffer += chunk
        while (end := buffer.find(b"\r\n\r\n")) >= 0:
            header = buffer[:end].decode("latin-1")
            length = re.search(r"content-length:\s*(\d+)", header, re.IGNORECASE)
            if not length:  # Blank lines between two parts.
                buffer = buffer[end + 4 :]
                continue
            start, size = end + 4, int(length[1])
            if len(buffer) < start + size:
                break
            kind = re.search(r"content-type:\s*([^\s;]+)", header, re.IGNORECASE)
            yield (kind[1].lower() if kind else ""), buffer[start : start + size]
            buffer = buffer[start + size :]


def _to_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def to_event(record):
    method = _to_int(record.get("Method"), -1)
    kind = {"entry": Direction.IN, "exit": Direction.OUT}.get(record.get("Type", "").lower())
    return AccessEvent(
        occurred_at=datetime.fromtimestamp(int(record["CreateTime"]), UTC),
        user_id=record.get("UserID", ""),
        card_number=record.get("CardNo", ""),
        auth_method=CGI_METHODS.get(method, AuthMethod.OTHER),
        method_code=method,
        # "If this param does not exist, that means success" (12.1.7).
        success=_to_int(record.get("Status"), 1) == 1,
        error_code=_to_int(record.get("ErrorCode")),
        direction=kind or Direction.UNSPECIFIED,
        door=_to_int(record.get("Door")),
        record_number=_to_int(record.get("RecNo"), None),
        raw=redact(record),
    )


class CGIAdapter(DeviceAdapter):
    # The AccessControl push event (12.1.9) carries no timestamp, so records are polled instead.
    supports_push = False

    def connect(self):
        scheme = "https" if self.config.use_https else "http"
        host = f"[{self.config.host}]" if ":" in self.config.host else self.config.host
        self._base = f"{scheme}://{host}:{self.config.http_port}/cgi-bin/"
        self._session = requests.Session()
        self._session.trust_env = False  # Never send device traffic through a system proxy.
        self._session.auth = HTTPDigestAuth(self.config.username, self.config.password)
        self._call("magicBox.cgi", action="getDeviceType")  # 4.6.8; proves the login works.

    def disconnect(self):
        self._session.close()

    def _call(self, script, body=None, **params):
        try:
            response = self._session.request(
                "GET" if body is None else "POST",
                self._base + script,
                params=params,
                json=body,
                timeout=self.config.timeout,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise DeviceUnreachable(
                f"Cannot reach {self.config.host}:{self.config.http_port} ({type(exc).__name__})"
            ) from None
        if response.status_code in (401, 403):
            raise DeviceAuthError("The device rejected the user name or password.")
        operation = f"{script} {params.get('action', '')}"
        if response.status_code in (404, 501):
            raise DeviceUnsupported(f"The device does not offer {operation}.")
        if response.status_code >= 500:
            raise DeviceUnreachable(f"The device failed on {operation} ({response.status_code}).")
        text = response.content.decode("utf-8", "replace").strip()
        if response.status_code != 200 or text.lower().startswith("error"):
            reason = " ".join(text.split())[:120] or f"HTTP {response.status_code}"
            raise DeviceRejected(f"The device refused {operation}: {reason}")
        return text

    def _command(self, script, body=None, **params):
        text = self._call(script, body, **params)
        if text != "OK":
            raise DeviceRejected(
                f"Unexpected answer to {script} {params.get('action', '')}: {text[:120]}"
            )

    def get_info(self):
        def read(key, **call):
            try:
                return parse_key_values(self._call(**call)).get(key, "")
            except DeviceRejected:
                return ""

        clock = read("result", script="global.cgi", action="getCurrentTime")  # 4.6.2
        try:
            device_time = datetime.strptime(clock, "%Y-%m-%d %H:%M:%S").replace(
                tzinfo=self.config.clock_zone
            )
        except ValueError:
            device_time = None
        return DeviceInfo(
            serial_number=read("sn", script="magicBox.cgi", action="getSerialNo"),
            model=read("type", script="magicBox.cgi", action="getDeviceType"),
            firmware=read("version", script="magicBox.cgi", action="getSoftwareVersion"),
            device_time=device_time,
        )

    def upsert_person(self, person):
        # 12.4.1 "Update when the current user exists."
        user = {
            "UserID": person.user_id,
            "UserName": person.name,
            "UserType": 0,
            "UserStatus": 0,
            "Authority": 2,
            "Password": person.pin,
            "Doors": [0],
            "TimeSections": [255],  # The always-valid period, as in Dahua's own demo.
            "ValidFrom": VALID_FROM,
            "ValidTo": VALID_TO,
        }
        self._command("AccessUser.cgi", {"UserList": [user]}, action="insertMulti")

    def remove_person(self, user_id):
        # 12.4.4
        self._command("AccessUser.cgi", action="removeMulti", **{"UserIDList[0]": user_id})

    def set_face(self, user_id, jpeg):
        photo = base64.b64encode(jpeg).decode()
        self._insert_or_update(  # 12.4.22, 12.4.23
            "AccessFace.cgi", {"FaceList": [{"UserID": user_id, "PhotoData": [photo]}]}
        )

    def capture_face(self, timeout):
        """12.1.6 and 4.4.3: start the capture, then receive the picture as an event.

        The specification limits the command to ID verification terminals, but the ASI3213A-W
        (firmware 1.000.0000001.0.R, build 2022-07-11) supports it too.
        """
        deadline = time.monotonic() + timeout
        try:
            # Listen first, so the picture of someone already standing there is not missed.
            with self._session.get(
                self._base + "snapManager.cgi",
                params={
                    "action": "attachFileProc",
                    "channel": 1,
                    "heartbeat": CAPTURE_HEARTBEAT,
                    "Flags[0]": "Event",
                    "Events": "[CitizenPictureCompare]",
                },
                stream=True,
                timeout=self.config.timeout,
                allow_redirects=False,
            ) as stream:
                if stream.status_code != 200:
                    raise DeviceUnsupported("The device does not offer face capture.")
                self._command(
                    "accessControl.cgi",
                    action="captureCmd",
                    type=1,  # Face.
                    heartbeat=CAPTURE_HEARTBEAT,
                    timeout=int(timeout),
                )
                # Heartbeats keep this loop turning, so the deadline is checked in time.
                for kind, body in self._until(deadline, stream):
                    if kind == "image/jpeg":
                        return body
        except requests.RequestException as exc:
            if time.monotonic() < deadline:
                raise DeviceUnreachable(
                    f"The connection was lost during the scan ({type(exc).__name__})."
                ) from None
        raise DeviceRejected(
            f"Nobody was scanned within {timeout:g} seconds. Face the device and try again."
        )

    @staticmethod
    def _until(deadline, stream):
        def chunks():
            for chunk in stream.iter_content(1):  # Larger reads would wait for more data.
                yield chunk
                if time.monotonic() > deadline:
                    return

        return iter_parts(chunks())

    def remove_face(self, user_id):
        # 12.4.25
        self._command("AccessFace.cgi", action="removeMulti", **{"UserIDList[0]": user_id})

    def add_card(self, user_id, card_number):
        card = {"CardNo": card_number, "UserID": user_id, "CardType": 0, "CardStatus": 0}
        self._insert_or_update("AccessCard.cgi", {"CardList": [card]})  # 12.4.9, 12.4.10

    def remove_card(self, card_number):
        # 12.4.12
        self._command("AccessCard.cgi", action="removeMulti", **{"CardNoList[0]": card_number})

    def _insert_or_update(self, script, body):
        """CGI errors have no codes, so "already exists" is found out by trying an update."""
        try:
            self._command(script, body, action="insertMulti")
        except DeviceUnsupported:
            raise
        except DeviceRejected as insert_error:
            try:
                self._command(script, body, action="updateMulti")
            except DeviceRejected:
                raise insert_error from None

    def iter_events(self, start, end):
        """12.1.7. A query is capped, so a full window is split until every part fits."""
        text = self._call(
            "recordFinder.cgi",
            action="find",
            name="AccessControlCardRec",
            StartTime=int(start.timestamp()),
            EndTime=int(end.timestamp()),
            count=RECORDS_PER_QUERY,
        )
        rows, total = parse_records(text)
        span = int(end.timestamp()) - int(start.timestamp())
        if max(total, len(rows) + (len(rows) >= RECORDS_PER_QUERY)) > len(rows) and span >= 1:
            middle = start + timedelta(seconds=span // 2)
            yield from self.iter_events(start, middle)
            yield from self.iter_events(middle + timedelta(seconds=1), end)
            return
        for row in rows:
            if _to_int(row.get("CreateTime")):
                yield to_event(row)
