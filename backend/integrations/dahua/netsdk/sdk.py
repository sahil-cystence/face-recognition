"""Process-wide NetSDK runtime: one initialization, one event callback, typed functions.

The native library is loaded on first use, so Django starts without it. Celery and gunicorn fork
before that first use, which keeps native threads out of the parent process.
"""

import atexit
import ctypes as c
import logging
import threading

from ..base import (
    DahuaError,
    DeviceAuthError,
    DeviceRejected,
    DeviceUnreachable,
    DeviceUnsupported,
    SDKUnavailable,
)
from . import structs as s
from .loader import load_library

logger = logging.getLogger(__name__)

# 64-bit Windows and Linux both use the plain C calling convention.
DISCONNECT_CALLBACK = c.CFUNCTYPE(None, c.c_int64, c.c_char_p, c.c_int32, c.c_int64)
MESSAGE_CALLBACK = c.CFUNCTYPE(
    c.c_int32, c.c_int32, c.c_int64, c.c_void_p, c.c_uint32, c.c_char_p, c.c_int32, c.c_int32,
    c.c_int32, c.c_int64,
)  # fmt: skip

_HANDLE, _PTR, _INT, _BOOL = c.c_int64, c.c_void_p, c.c_int32, c.c_int32
_SIGNATURES = {
    "CLIENT_InitEx": (_BOOL, [DISCONNECT_CALLBACK, c.c_int64, _PTR]),
    "CLIENT_Cleanup": (None, []),
    "CLIENT_GetSDKVersion": (c.c_uint32, []),
    "CLIENT_GetLastError": (c.c_uint32, []),
    "CLIENT_SetConnectTime": (None, [_INT, _INT]),
    "CLIENT_LoginWithHighLevelSecurity": (_HANDLE, [_PTR, _PTR]),
    "CLIENT_Logout": (_BOOL, [_HANDLE]),
    "CLIENT_SetDVRMessCallBackEx1": (None, [MESSAGE_CALLBACK, c.c_int64]),
    "CLIENT_StartListenEx": (_BOOL, [_HANDLE]),
    "CLIENT_StopListen": (_BOOL, [_HANDLE]),
    "CLIENT_QueryDeviceTime": (_BOOL, [_HANDLE, _PTR, _INT]),
    "CLIENT_OperateAccessUserService": (_BOOL, [_HANDLE, _INT, _PTR, _PTR, _INT]),
    "CLIENT_OperateAccessCardService": (_BOOL, [_HANDLE, _INT, _PTR, _PTR, _INT]),
    "CLIENT_OperateAccessFaceService": (_BOOL, [_HANDLE, _INT, _PTR, _PTR, _INT]),
    "CLIENT_FindRecord": (_BOOL, [_HANDLE, _PTR, _PTR, _INT]),
    "CLIENT_FindNextRecord": (_BOOL, [_PTR, _PTR, _INT]),
    "CLIENT_FindRecordClose": (_BOOL, [_HANDLE]),
}

_AUTH = {
    99: "the password has expired",
    100: "wrong password",
    101: "unknown user name",
    104: "the account is locked",
    105: "the account is blocked",
    113: "this server's IP address is not allowed to log in",
    117: "wrong user name or password",
    118: "the device has not been initialized yet",
    119: "login is restricted for this account",
}
_NETWORK = {
    2: "network error or timeout",
    102: "login timed out",
    106: "the device is busy",
    107: "connection timed out",
    108: "network connection failed",
    110: "the device's connection limit is reached",
}


class NoRecords(DeviceRejected):
    """The search is over; not every firmware reports that as an empty success."""


def error_from_code(raw, operation):
    code = raw & 0x7FFFFFFF
    suffix = f" (NetSDK error 0x{raw:08X})"
    if code in _AUTH:
        return DeviceAuthError(f"Login refused: {_AUTH[code]}{suffix}")
    if code in _NETWORK:
        return DeviceUnreachable(f"{operation}: {_NETWORK[code]}{suffix}")
    if code in (23, 79):
        return DeviceUnsupported(f"{operation} is not supported by this device{suffix}")
    if code in (0, 24):
        return NoRecords(f"{operation}: nothing found{suffix}")
    return DeviceRejected(f"{operation} failed{suffix}")


class NetSDK:
    def __init__(self):
        self._library = load_library()
        for name, (restype, argtypes) in _SIGNATURES.items():
            function = getattr(self._library, name, None)
            if function is None:
                raise SDKUnavailable(f"The installed NetSDK lacks {name}; use a newer version.")
            function.restype, function.argtypes = restype, argtypes
        self._listeners = {}
        self._disconnected = set()
        # The SDK keeps these pointers; a collected callback would crash the process.
        self._on_disconnect_ref = DISCONNECT_CALLBACK(self._on_disconnect)
        self._on_message_ref = MESSAGE_CALLBACK(self._on_message)
        if not self._library.CLIENT_InitEx(self._on_disconnect_ref, 0, None):
            raise SDKUnavailable("CLIENT_InitEx failed.")
        atexit.register(self._library.CLIENT_Cleanup)
        self._library.CLIENT_SetConnectTime(5000, 1)
        self._library.CLIENT_SetDVRMessCallBackEx1(self._on_message_ref, 0)

    @property
    def version(self):
        return self._library.CLIENT_GetSDKVersion()

    def call(self, name, *args, operation):
        """Call a function whose zero result means failure."""
        result = getattr(self._library, name)(*args)
        if not result:
            raise error_from_code(self._library.CLIENT_GetLastError(), operation)
        return result

    def login(self, host, port, username, password):
        request = s.sized(
            s.NET_IN_LOGIN_WITH_HIGHLEVEL_SECURITY,
            szIP=host.encode(),
            nPort=port,
            szUserName=username.encode(),
            szPassword=password.encode(),
            emSpecCap=s.EM_LOGIN_SPEC_CAP_TCP,
        )
        reply = s.sized(s.NET_OUT_LOGIN_WITH_HIGHLEVEL_SECURITY)
        handle = self.call(
            "CLIENT_LoginWithHighLevelSecurity",
            c.byref(request),
            c.byref(reply),
            operation=f"Login to {host}:{port}",
        )
        self._disconnected.discard(handle)
        return handle, reply.stuDeviceInfo

    def logout(self, handle):
        self._listeners.pop(handle, None)
        self._library.CLIENT_Logout(handle)
        self._disconnected.discard(handle)

    def is_connected(self, handle):
        return handle not in self._disconnected

    def listen(self, handle, on_event):
        self._listeners[handle] = on_event  # Before subscribing, so the first event is not lost.
        try:
            self.call("CLIENT_StartListenEx", handle, operation="Event subscription")
        except DahuaError:
            self._listeners.pop(handle, None)
            raise

    def stop_listening(self, handle):
        if self._listeners.pop(handle, None):
            self._library.CLIENT_StopListen(handle)

    def close_search(self, handle):
        self._library.CLIENT_FindRecordClose(handle)

    # Both callbacks run on native SDK threads: they must return fast and never raise.
    def _on_disconnect(self, handle, _ip, _port, _user):
        self._disconnected.add(handle)

    def _on_message(self, command, handle, buffer, length, _ip, _port, _ack, _event_id, _user):
        try:
            on_event = self._listeners.get(handle)
            if on_event and command == s.DH_ALARM_ACCESS_CTL_EVENT and buffer:
                size = c.sizeof(s.ALARM_ACCESS_CTL_EVENT_INFO)
                data = c.string_at(buffer, min(length, size)).ljust(size, b"\0")
                on_event(s.ALARM_ACCESS_CTL_EVENT_INFO.from_buffer_copy(data))
        except Exception:
            logger.exception("Could not take over a device event")
        return 1


_lock = threading.Lock()
_instance = None


def get_sdk():
    global _instance
    with _lock:
        if _instance is None:
            _instance = NetSDK()
        return _instance
