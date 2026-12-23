"""Finds and loads the native NetSDK for the current platform.

Set DAHUA_NETSDK_LIB_DIR to the folder holding the libraries. Without it, an installed official
"NetSDK" Python wheel is used as the source of the libraries (its Python code is not imported).
"""

import ctypes
import importlib.util
import os
import platform
import struct
import sys
from pathlib import Path

from ..base import SDKUnavailable

LIBRARY_NAMES = {"win32": "dhnetsdk.dll", "linux": "libdhnetsdk.so"}


def find_library():
    name = LIBRARY_NAMES.get(sys.platform)
    machine = platform.machine().lower()
    if name is None or struct.calcsize("P") != 8 or machine not in ("amd64", "x86_64"):
        raise SDKUnavailable("Dahua NetSDK needs 64-bit Python on x86-64 Windows or Linux.")
    configured = os.environ.get("DAHUA_NETSDK_LIB_DIR", "").strip()
    if configured:
        path = Path(configured) / name
        if not path.is_file():
            raise SDKUnavailable(f"DAHUA_NETSDK_LIB_DIR is set, but {path} does not exist.")
        return path.resolve()
    spec = importlib.util.find_spec("NetSDK")
    for root in (spec.submodule_search_locations or []) if spec else []:
        for path in Path(root, "Libs").rglob(name):
            return path.resolve()
    raise SDKUnavailable(
        f"Dahua NetSDK is not installed: {name} was not found. Set DAHUA_NETSDK_LIB_DIR "
        "(see docs/DAHUA_INTEGRATION.md), or use the CGI transport."
    )


def load_library():
    path = find_library()
    try:
        return _load_windows(path) if sys.platform == "win32" else _load_linux(path)
    except OSError as exc:
        raise SDKUnavailable(f"Cannot load {path}: {exc}") from exc


def _load_windows(path):
    # Lets Windows resolve the sibling DLLs. The handle must stay referenced to stay in effect.
    global _dll_directory
    _dll_directory = os.add_dll_directory(str(path.parent))
    return ctypes.WinDLL(str(path))


def _load_linux(path):
    # Sibling libraries are resolved by the dynamic linker, so the folder must also be on
    # LD_LIBRARY_PATH (or in ld.so.conf) before Python starts; setting it here is too late.
    return ctypes.CDLL(str(path), mode=ctypes.RTLD_GLOBAL)
