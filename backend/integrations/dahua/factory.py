from .base import DeviceAdapter, DeviceConfig

TRANSPORTS = ("netsdk", "cgi")


def create_adapter(transport: str, config: DeviceConfig) -> DeviceAdapter:
    # Imported lazily: a machine without the native SDK can still run everything else.
    if transport == "netsdk":
        from .netsdk.adapter import NetSDKAdapter

        return NetSDKAdapter(config)
    if transport == "cgi":
        from .cgi.adapter import CGIAdapter

        return CGIAdapter(config)
    raise ValueError(f"Unknown transport: {transport!r}")
