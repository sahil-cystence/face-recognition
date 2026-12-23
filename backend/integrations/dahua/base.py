"""Transport-independent contract between the application and a Dahua access controller.

Nothing in `integrations` imports Django, so business logic never leaks into device code.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import datetime, tzinfo
from enum import StrEnum


class AuthMethod(StrEnum):
    FACE = "face"
    CARD = "card"
    PIN = "pin"
    MIXED = "mixed"  # The device accepted "face or card or PIN" without saying which.
    OTHER = "other"  # Remote unlock, exit button, fingerprint, temporary code, ...


class Direction(StrEnum):
    IN = "in"
    OUT = "out"
    UNSPECIFIED = "unspecified"


class DahuaError(Exception):
    """Base class. `str(exc)` is always safe to show: it never contains credentials."""


class SDKUnavailable(DahuaError):
    """The native NetSDK library is missing or cannot be loaded on this machine."""


class DeviceUnreachable(DahuaError):
    """Network failure or timeout; retrying later can succeed."""


class DeviceAuthError(DahuaError):
    """Bad credentials or a locked account. Do not retry: devices lock out after a few tries."""


class DeviceRejected(DahuaError):
    """The device answered and refused the operation (bad photo, duplicate card, ...)."""


class DeviceUnsupported(DeviceRejected):
    """This model or firmware does not offer the operation over the chosen transport."""


@dataclass(frozen=True)
class DeviceConfig:
    host: str
    sdk_port: int
    http_port: int
    use_https: bool
    username: str
    password: str = field(repr=False)
    timezone: tzinfo
    # Firmware differs on whether zone-less timestamps are local time or UTC.
    clock_is_utc: bool = False
    timeout: float = 5.0

    @property
    def clock_zone(self) -> tzinfo:
        from datetime import UTC

        return UTC if self.clock_is_utc else self.timezone


@dataclass(frozen=True)
class DeviceInfo:
    serial_number: str = ""
    model: str = ""
    firmware: str = ""
    device_time: datetime | None = None


@dataclass(frozen=True)
class Person:
    user_id: str
    name: str
    pin: str = field(default="", repr=False)


@dataclass(frozen=True)
class AccessEvent:
    """One unlock attempt. `occurred_at` is timezone-aware."""

    occurred_at: datetime
    user_id: str
    card_number: str
    auth_method: AuthMethod
    method_code: int
    success: bool
    error_code: int
    direction: Direction
    door: int
    record_number: int | None
    raw: dict  # Every decoded device field except passwords.


class DeviceAdapter(ABC):
    """Use as a context manager: entering connects, leaving disconnects."""

    #: True when `subscribe` delivers events; otherwise callers must poll `iter_events`.
    supports_push = False

    def __init__(self, config: DeviceConfig):
        self.config = config

    @abstractmethod
    def connect(self) -> None: ...

    @abstractmethod
    def disconnect(self) -> None: ...

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *exc_info):
        self.disconnect()

    @abstractmethod
    def get_info(self) -> DeviceInfo: ...

    @abstractmethod
    def upsert_person(self, person: Person) -> None:
        """Create or replace the person, including the PIN (an empty PIN clears it)."""

    @abstractmethod
    def remove_person(self, user_id: str) -> None: ...

    @abstractmethod
    def set_face(self, user_id: str, jpeg: bytes) -> None: ...

    @abstractmethod
    def remove_face(self, user_id: str) -> None: ...

    @abstractmethod
    def add_card(self, user_id: str, card_number: str) -> None: ...

    @abstractmethod
    def remove_card(self, card_number: str) -> None: ...

    @abstractmethod
    def iter_events(self, start: datetime, end: datetime) -> Iterator[AccessEvent]:
        """Stored unlock records with start <= occurred_at <= end, in no particular order."""

    def capture_face(self, timeout: float) -> bytes:
        """Photograph the next person who faces the device; returns the picture as JPEG."""
        raise DeviceUnsupported("This transport cannot take a face photo.")

    def subscribe(self, on_event: Callable[[AccessEvent], None]) -> None:
        raise DeviceUnsupported("This transport has no usable event push; poll iter_events.")

    def is_alive(self) -> bool:
        return True
