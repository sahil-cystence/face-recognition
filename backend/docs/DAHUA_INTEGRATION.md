# Dahua integration

Target device: DHI-ASI3213A-W. Its product page states 3,000 users, 3,000 faces, 5,000 cards and
3,000 passwords.

## Status

**Only sign-in, the clock, the history and face capture have been tried on a physical device.** "Mocked" means tested against a fake that follows
Dahua's documentation.

| Capability | NetSDK | CGI |
|---|---|---|
| Sign in, device information, clock | Mocked | Mocked |
| People, PIN | Mocked | Mocked |
| Face enroll and remove | Mocked | Mocked |
| Face capture (scan first, then save) | Over HTTP, so `http_port` must be reachable | Command and picture seen on an ASI3213A-W, firmware 1.000.0000001.0.R (2022-07-11), although the HTTP API specification says access controllers lack it |
| Cards | Mocked | Mocked |
| Stored records (history) | Mocked | Mocked |
| Live events | Mocked | Not available; polled every 10 s |
| Library loads on Windows | **Blocked** on the development PC, see below | Not needed |
| Library loads on Linux | Not tried: no Linux SDK available | Not needed |

The NetSDK binding was checked field by field against Dahua's header 3.060
(`General_NetSDK_Eng_Win64_IS_V3.060`), and run on Linux against a stub compiled with it. The CGI
calls follow "HTTP API" 3.26. Dahua does not state which of its calls this model supports.

## Choosing a transport

- **`netsdk`** delivers events immediately and reports precise errors. It needs Dahua's native library
  on the server and TCP port 37777. This is the preferred one.
- **`cgi`** needs nothing but HTTP(S) on port 80 or 443. Events arrive with up to 10 seconds of delay.
  The device may not offer it, or need it enabled.

Both are chosen per device, so try `cgi` first if the SDK is not available yet.

## Network

The server must reach the device; the device never connects to the server. Three arrangements work:

1. **Same network or VLAN.** Simplest.
2. **Site-to-site VPN**, when the server is elsewhere.
3. **On-site bridge.** If the server cannot reach the device, a program at the site reads it and pushes
   to `POST /api/v1/device-events/ingest/` with an `integration` account. Only the receiving endpoint
   exists; the bridge does not. Enrollment does not work this way.

Never publish the device's ports on the internet.

## Installing the SDK

Get "General NetSDK" from Dahua's support site or your distributor. It is proprietary, so it is never
committed to git. Python and the library must both be 64-bit x86-64.

### Windows

Either install Dahua's Python wheel into the virtual environment (used only as a source of the DLLs):

```powershell
pip install "C:\path\to\the-dahua-wheel.whl"
```

or unpack the Win64 package and set `DAHUA_NETSDK_LIB_DIR` in `.env` to the folder with `dhnetsdk.dll`
and its sibling DLLs. Then check:

```powershell
python manage.py check_netsdk
```

**`[WinError 4551] An Application Control policy has blocked this file`.** Smart App Control blocks
Dahua's DLLs because they are not signed. This happens on the development PC. Options:

- use the `cgi` transport on that PC;
- run NetSDK on the Linux server, or on a PC without Smart App Control;
- turn Smart App Control off in Windows Security > App & browser control. This lowers the protection of
  the whole PC, and turning it back on may require resetting Windows. That is the owner's decision.

### Linux

The Windows wheel does not work on Linux. You need the **Linux64** package of General NetSDK, which was
not available during development.

```bash
sudo mkdir -p /opt/dahua/netsdk
sudo cp /path/to/extracted/libs/*.so /opt/dahua/netsdk/     # must include libdhnetsdk.so
export LD_LIBRARY_PATH=/opt/dahua/netsdk                    # before Python starts
ldd /opt/dahua/netsdk/libdhnetsdk.so                        # must not say "not found"
DAHUA_NETSDK_LIB_DIR=/opt/dahua/netsdk python manage.py check_netsdk
```

Then verify the binding against the header in that package, with the two commands in
`tests/netsdk_abi/check.py`.

## Setting up a device

1. Give the device a fixed address, the right time zone, and NTP. Attendance uses the device's clock.
2. Create a separate account on it for this system, with permission to manage users and read records.
3. `POST /api/v1/devices/`, then `POST /api/v1/devices/{id}/test-connection/`.
4. Check `clock_drift_seconds`. About 0 is right. If it is off by exactly your UTC offset, set
   `clock_is_utc` to `true`.

## Hardware checklist

Work through this once with the real device, for the transport you will use. Use a test employee.

| # | Check | Why |
|---|---|---|
| 1 | `test-connection` returns the right model, and drift near 0 | Login, clock and time zone |
| 2 | Punch by face, card and PIN; each appears once with the right `auth_method` | Method codes per firmware |
| 3 | `POST /attendance/sync/` for the same hour creates no extra events | Live and stored events must match in second, method and door |
| 4 | A wrong PIN and an unknown face create events, but no attendance | Failure reporting |
| 5 | Remote unlock and the exit button create no attendance | CGI codes for these are undocumented |
| 6 | Upload a face, enroll it, open the door with it | Photo requirements of the device |
| 7 | Upload a photo without a face; the status becomes `failed` with a reason | Error reporting |
| 8 | Remove the PIN; the old PIN no longer works | An empty PIN is assumed to clear it |
| 9 | Remove the person; face, card and PIN no longer work | Removal of all credentials |
| 10 | Employee names in your language display correctly | Text encoding |
| 11 | A person enrolled over CGI can open the door at any hour | Time section 255 is assumed to mean "always" |
| 12 | Unplug the network, punch, plug it back in; the punch arrives | Reconnection and catch-up |
| 13 | A PIN of the length you plan to use is accepted | This system allows 4 to 8 digits |
