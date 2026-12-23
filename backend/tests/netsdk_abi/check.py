"""Checks the NetSDK binding against Dahua's real header, without a device. Linux only.

    cd backend
    g++ -w -fpermissive -shared -fPIC -I <SDK>/Include/Common -o /tmp/stub/libdhnetsdk.so \
        tests/netsdk_abi/stub.cpp
    DAHUA_NETSDK_LIB_DIR=/tmp/stub python3 tests/netsdk_abi/check.py
"""

import ctypes
import queue
import sys
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from integrations.dahua.base import AuthMethod, DeviceConfig, DeviceRejected, Direction, Person
from integrations.dahua.netsdk.adapter import NetSDKAdapter
from integrations.dahua.netsdk.sdk import get_sdk

config = DeviceConfig(
    "10.0.0.5", 37777, 80, False, "admin", "pw", timezone=ZoneInfo("Asia/Karachi")
)
adapter = NetSDKAdapter(config)
adapter.connect()
info = adapter.get_info()
assert info.serial_number == "SERIAL-1"
assert info.device_time.astimezone(UTC) == datetime(2026, 12, 23, 4, 30, 15, tzinfo=UTC)

long_name = "Müller-" + "x" * 40
adapter.upsert_person(Person("EMP-1", "Sara Khan", pin="4829"))
adapter.upsert_person(Person("EMP-2", long_name))
adapter.add_card("EMP-1", "FB66983B")
photo = bytes(range(256)) * 300
try:
    adapter.set_face("EMP-1", photo)
    raise AssertionError("the stub rejects every face")
except DeviceRejected as exc:
    assert "no face was found" in str(exc), exc
adapter.remove_face("EMP-1")
adapter.remove_card("FB66983B")
adapter.remove_person("EMP-1")  # "Unknown user" counts as removed.

start = datetime(2026, 12, 22, 20, 0, tzinfo=UTC)
face, card = adapter.iter_events(start, datetime(2026, 12, 23, 20, 0, tzinfo=UTC))
assert (face.occurred_at, face.auth_method, face.success, face.record_number, face.direction) == (
    datetime(2026, 12, 23, 4, 30, tzinfo=UTC), AuthMethod.FACE, True, 100, Direction.OUT,
), face  # fmt: skip
assert (card.occurred_at, card.auth_method, card.success, card.error_code, card.direction) == (
    datetime.fromtimestamp(1766480000, UTC), AuthMethod.CARD, False, 0x10, Direction.IN,
), card  # fmt: skip

received = queue.Queue()
adapter.subscribe(received.put)
live = received.get(timeout=5)
assert (live.occurred_at, live.auth_method, live.user_id, live.direction, live.door) == (
    datetime(2026, 12, 23, 4, 30, 9, tzinfo=UTC), AuthMethod.PIN, "EMP-1", Direction.OUT, 3,
), live  # fmt: skip
assert live.record_number == 77
assert "SECRET" not in repr((face, card, live))
adapter.disconnect()

library = get_sdk()._library
library.stub_seen.restype = ctypes.c_char_p
expected = f"""\
login size=1 ip=10.0.0.5 port=37777 user=admin password=pw cap=0
user size=1/1 n=1 id=EMP-1 name=Sara Khan pin=4829 doors=1:0 periods=1:255 \
valid=2000-2037 type=0 ex=0:
user size=1/1 n=1 id=EMP-2 name={long_name.encode()[:31].decode()} pin= doors=1:0 periods=1:255 \
valid=2000-2037 type=0 ex=1:{long_name}
card type=0 size=1/1 no=FB66983B id=EMP-1 kind=0
card type=2 size=1/1 no=FB66983B id=EMP-1 kind=0
face type=0 size=1/1 id=EMP-1 photos=1 length={len(photo)}/{len(photo)} sum={sum(photo)}
face-remove size=1/1 n=1 id=EMP-1
card-remove size=1/1 n=1 no=FB66983B
user-remove type=2 size=1/1 n=1 id=EMP-1
find size=1/1/1 type=1 by_time=1 by_card=0 from=2026-12-23 1:0 to=2026-12-24 1:0
"""
seen = library.stub_seen().decode()
assert seen == expected, f"--- expected\n{expected}\n--- seen by the C side\n{seen}"
print("NetSDK binding matches the header.")
