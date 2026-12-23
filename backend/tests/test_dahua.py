"""The CGI adapter against a local HTTP server that answers as the HTTP API 3.26 text describes.

These are mocked tests. They do not show that a physical ASI3213A-W behaves this way.
"""

import base64
import hashlib
import json
import re
import threading
import time
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import TestCase
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from integrations.dahua.base import (
    AuthMethod,
    DeviceAuthError,
    DeviceConfig,
    DeviceRejected,
    DeviceUnreachable,
    DeviceUnsupported,
    Direction,
    Person,
)
from integrations.dahua.factory import create_adapter
from integrations.dahua.methods import CGI_METHODS, NETSDK_METHODS
from integrations.dahua.redact import redact

USER, PASSWORD, REALM = "admin", "pa:ss=1", "Login to 1234"


def _md5(text):
    return hashlib.md5(text.encode()).hexdigest()


class FakeDevice(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _authorized(self):
        header = self.headers.get("Authorization", "")
        given = dict(re.findall(r'(\w+)="?([^",]+)"?', header))
        if not header.startswith("Digest "):
            return False
        secret = _md5(f"{USER}:{REALM}:{PASSWORD}")
        request = _md5(f"{self.command}:{self.path}")
        parts = (secret, "nonce1", given["nc"], given["cnonce"], "auth", request)
        return given["response"] == _md5(":".join(parts))

    def _answer(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if not self._authorized():
            self.send_response(401)
            self.send_header(
                "WWW-Authenticate", f'Digest realm="{REALM}", qop="auth", nonce="nonce1"'
            )
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        url = urlsplit(self.path)
        query = {key: values[0] for key, values in parse_qs(url.query).items()}
        script = url.path.removeprefix("/cgi-bin/")
        self.server.seen.append((script, query, json.loads(body) if body else None))
        if script == "snapManager.cgi" and self.server.parts is not None:
            self._stream(self.server.parts)
            return
        status, text = self.server.reply(script, query)
        self.send_response(status)
        self.send_header("Content-Length", str(len(text.encode())))
        self.end_headers()
        self.wfile.write(text.encode())

    def _stream(self, parts):
        """Heartbeats until the capture command arrives, then `parts`, then heartbeats again."""
        self.send_response(200)
        self.end_headers()
        parts = list(parts)
        for _ in range(200):
            asked = any(query.get("action") == "captureCmd" for _, query, _ in self.server.seen)
            kind, body = parts.pop(0) if asked and parts else ("text/plain", b"Heartbeat")
            head = f"--myboundary\r\nContent-Type: {kind}\r\nContent-Length:{len(body)}\r\n\r\n"
            try:
                self.wfile.write(head.encode() + body + b"\r\n\r\n")
            except OSError:  # The client has what it wanted.
                return
            time.sleep(0.02)

    do_GET = do_POST = _answer


class CGIAdapterTests(TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeDevice)
        self.server.seen, self.server.reply = [], self.reply
        self.server.parts = None
        self.replies = {
            "magicBox.cgi getDeviceType": "type=ASI3213A-W\r\n",
            "magicBox.cgi getSerialNo": "sn=ABC123\r\n",
            "magicBox.cgi getSoftwareVersion": "version=1.000,build:2024-01-01\r\n",
            "global.cgi getCurrentTime": "result=2026-12-23 09:30:15\r\n",
        }
        threading.Thread(target=self.server.serve_forever, args=(0.02,), daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def reply(self, script, query):
        answer = self.replies.get(f"{script} {query.get('action')}", "OK\r\n")
        return answer if isinstance(answer, tuple) else (200, answer)

    def connect(self, password=PASSWORD):
        config = DeviceConfig(
            "127.0.0.1", 37777, self.server.server_port, False, USER, password,
            timezone=ZoneInfo("Asia/Karachi"),
        )  # fmt: skip
        adapter = create_adapter("cgi", config)
        adapter.connect()
        self.addCleanup(adapter.disconnect)
        self.server.seen.clear()
        return adapter

    def test_digest_login_and_device_info(self):
        info = self.connect().get_info()
        self.assertEqual((info.serial_number, info.model), ("ABC123", "ASI3213A-W"))
        self.assertEqual(info.firmware, "1.000,build:2024-01-01")
        self.assertEqual(info.device_time, datetime(2026, 12, 23, 4, 30, 15, tzinfo=UTC))

    def test_wrong_password_and_unreachable_device(self):
        with self.assertRaises(DeviceAuthError):
            self.connect("wrong")
        config = DeviceConfig("127.0.0.1", 1, 1, False, USER, PASSWORD, timezone=UTC, timeout=0.5)
        with self.assertRaises(DeviceUnreachable) as caught:
            create_adapter("cgi", config).connect()
        self.assertNotIn(PASSWORD, str(caught.exception))

    def test_person_and_removals(self):
        adapter = self.connect()
        adapter.upsert_person(Person("E1", "Sara", pin="4829"))
        adapter.remove_person("E1")
        adapter.remove_face("E1")
        adapter.remove_card("FB66983B")
        (_, query, body), *removals = self.server.seen
        self.assertEqual(query, {"action": "insertMulti"})
        user = body["UserList"][0]
        self.assertEqual(
            (user["UserID"], user["UserName"], user["Password"]), ("E1", "Sara", "4829")
        )
        self.assertEqual(
            [(script, query) for script, query, _ in removals],
            [
                ("AccessUser.cgi", {"action": "removeMulti", "UserIDList[0]": "E1"}),
                ("AccessFace.cgi", {"action": "removeMulti", "UserIDList[0]": "E1"}),
                ("AccessCard.cgi", {"action": "removeMulti", "CardNoList[0]": "FB66983B"}),
            ],
        )

    def test_existing_face_is_updated(self):
        adapter = self.connect()
        self.replies["AccessFace.cgi insertMulti"] = (400, "Error\r\nBad Request!\r\n")
        adapter.set_face("E1", b"jpeg-bytes")
        self.assertEqual(
            [query["action"] for _, query, _ in self.server.seen], ["insertMulti", "updateMulti"]
        )
        sent = self.server.seen[1][2]["FaceList"][0]
        self.assertEqual(base64.b64decode(sent["PhotoData"][0]), b"jpeg-bytes")

    def test_face_capture(self):
        # As sent by a real ASI3213A-W. The picture may contain what looks like a header end.
        picture = b"\xff\xd8" + b"--myboundary\r\n\r\n" * 500 + b"\xff\xd9"
        event = b"Events[0].EventBaseInfo.Code=CitizenPictureCompare\r\n"
        adapter = self.connect()
        self.server.parts = [("text/plain", event), ("image/jpeg", picture)]
        self.assertEqual(adapter.capture_face(5), picture)
        calls = [(script, query["action"]) for script, query, _ in self.server.seen]
        self.assertEqual(
            calls, [("snapManager.cgi", "attachFileProc"), ("accessControl.cgi", "captureCmd")]
        )
        self.server.seen.clear()
        self.server.parts = []
        with self.assertRaisesRegex(DeviceRejected, "Nobody was scanned"):
            adapter.capture_face(1)

    def test_face_capture_not_offered(self):
        adapter = self.connect()
        self.replies["snapManager.cgi attachFileProc"] = (501, "Error")
        with self.assertRaises(DeviceUnsupported):
            adapter.capture_face(1)
        self.server.parts = []
        self.replies["accessControl.cgi captureCmd"] = (501, "Error")
        with self.assertRaises(DeviceUnsupported):
            adapter.capture_face(1)

    def test_refusals_are_errors(self):
        adapter = self.connect()
        for answer, error in (
            ((400, "Error\r\nInvalid photo"), DeviceRejected),
            ((200, "Error: no"), DeviceRejected),
            ((200, "something else"), DeviceRejected),
            ((404, ""), DeviceUnsupported),
            ((500, ""), DeviceUnreachable),
        ):
            self.replies["AccessCard.cgi insertMulti"] = answer
            self.replies["AccessCard.cgi updateMulti"] = answer
            with self.assertRaises(error, msg=answer):
                adapter.add_card("E1", "AAAA")

    def test_records(self):
        self.replies["recordFinder.cgi find"] = (
            "totalCount=2\r\nfound=2\r\n"
            "records[0].RecNo=5\r\nrecords[0].CreateTime=1766480000\r\nrecords[0].UserID=E1\r\n"
            "records[0].Method=15\r\nrecords[0].Status=1\r\nrecords[0].Type=Entry\r\n"
            "records[0].Password=4829\r\n"
            "records[1].RecNo=6\r\nrecords[1].CreateTime=1766480060\r\nrecords[1].UserID=\r\n"
            "records[1].CardNo=AA11\r\nrecords[1].Method=1\r\nrecords[1].Status=0\r\n"
            "records[1].ErrorCode=16\r\n"
        )
        start, end = (
            datetime.fromtimestamp(1766480000, UTC),
            datetime.fromtimestamp(1766490000, UTC),
        )
        face, card = self.connect().iter_events(start, end)
        self.assertEqual(self.server.seen[0][1]["StartTime"], "1766480000")
        self.assertEqual((face.occurred_at, face.user_id, face.record_number), (start, "E1", 5))
        self.assertEqual((face.auth_method, face.success), (AuthMethod.FACE, True))
        self.assertEqual(face.direction, Direction.IN)
        self.assertNotIn("4829", repr(face))
        self.assertEqual(
            (card.auth_method, card.success, card.error_code), (AuthMethod.CARD, False, 16)
        )

    def test_long_periods_are_split_without_loss_or_repetition(self):
        times = list(range(1766480000, 1766480000 + 2500))

        def reply(script, query):
            if script != "recordFinder.cgi":
                return self.reply(script, query)
            first, last = int(query["StartTime"]), int(query["EndTime"])
            hits = [t for t in times if first <= t <= last]
            lines = [f"totalCount={len(hits)}"]
            for index, moment in enumerate(hits[: int(query["count"])]):
                lines += [f"records[{index}].CreateTime={moment}", f"records[{index}].Method=15"]
            return 200, "\r\n".join(lines)

        self.server.reply = reply
        span = (
            datetime.fromtimestamp(times[0] - 50, UTC),
            datetime.fromtimestamp(times[-1] + 9, UTC),
        )
        events = self.connect().iter_events(*span)
        self.assertEqual([int(event.occurred_at.timestamp()) for event in events], times)


class MethodTests(TestCase):
    def test_remote_and_button_unlocks_are_not_attendance(self):
        """NetSDK 5 and 6 are remote and button; CGI 4 and 5 are their undocumented neighbours."""
        for table, codes in ((NETSDK_METHODS, (5, 6)), (CGI_METHODS, (4, 5))):
            self.assertFalse(set(codes) & set(table))

    def test_redaction(self):
        raw = {"UserID": "1", "Password": "x", "a": [{"szPwd": "y", "ok": 1}], "szPsw": "z"}
        self.assertEqual(redact(raw), {"UserID": "1", "a": [{"ok": 1}]})
