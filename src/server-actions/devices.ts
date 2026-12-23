"use server";

import { changedFields, checked, numberOrNull, runAction, text } from "@/lib/action";
import { api, segment } from "@/lib/api";
import { addDays, isDay, startOfDay } from "@/utils/date";
import type {
  ActionResult,
  ConnectionTest,
  Device,
  DeviceSyncResult,
  DeviceUser,
  FaceCapture,
  SyncLog,
} from "@/utils/types";

const path = (id: number, rest = "") => `/devices/${segment(id)}/${rest}`;

export async function saveDevice(id: number | null, form: FormData) {
  const body = {
    name: text(form, "name"),
    location: text(form, "location"),
    transport: text(form, "transport"),
    host: text(form, "host"),
    sdk_port: numberOrNull(form, "sdk_port"),
    http_port: numberOrNull(form, "http_port"),
    use_https: checked(form, "use_https"),
    username: text(form, "username"),
    timezone: text(form, "timezone"),
    clock_is_utc: checked(form, "clock_is_utc"),
    direction_mode: text(form, "direction_mode"),
  };
  const password = String(form.get("password") ?? ""); // Spaces may belong to it.
  return runAction(
    () =>
      id === null
        ? api<Device>("/devices/", { method: "POST", body: { ...body, password } })
        : api<Device>(path(id), {
            method: "PATCH",
            body: { ...changedFields(form, body), ...(password && { password }) },
          }),
    "Device saved.",
  );
}

export async function setDeviceActive(id: number, active: boolean) {
  return runAction(
    () => api<Device>(path(id), { method: "PATCH", body: { is_active: active } }),
    active ? "Device is in use again." : "Device retired.",
  );
}

export async function testConnection(id: number): Promise<ActionResult<ConnectionTest>> {
  const result = await runAction(
    () => api<ConnectionTest>(path(id, "test-connection/"), { method: "POST" }),
    ({ clock_drift_seconds: drift }) =>
      `Connected.${drift ? ` The device clock is off by ${Math.abs(drift)} seconds.` : ""}`,
  );
  // The API answers 200 even when the device cannot be used.
  if (result.ok && !result.data.ok) return { ok: false, message: result.data.error, errors: {} };
  return result;
}

/** Waits up to 20 seconds for someone to face the device. */
export async function captureFace(form: FormData) {
  return runAction(
    () => api<FaceCapture>(path(Number(form.get("device")), "capture-face/"), { method: "POST" }),
    "Person scanned. Fill in the details, then save.",
  );
}

export async function syncDevice(id: number) {
  return runAction(
    () => api<DeviceSyncResult>(path(id, "sync/"), { method: "POST" }),
    ({ queued_people: people }) =>
      `Synchronization started${people ? ` for ${people} ${people === 1 ? "person" : "people"}` : ""}.`,
  );
}

export async function assignEmployee(deviceId: number, form: FormData) {
  const deviceUserId = text(form, "device_user_id");
  return runAction(
    () =>
      api<DeviceUser>(path(deviceId, "users/"), {
        method: "POST",
        body: {
          employee: numberOrNull(form, "employee"),
          ...(deviceUserId && { device_user_id: deviceUserId }),
        },
      }),
    (person) => `${person.employee_name} is assigned to ${person.device_name}.`,
  );
}

export async function assignDevice(employeeId: number, form: FormData) {
  form.set("employee", String(employeeId));
  return assignEmployee(Number(form.get("device")), form);
}

export async function unassignEmployee(deviceId: number, employeeId: number) {
  return runAction(
    () => api<DeviceUser>(path(deviceId, `users/${segment(employeeId)}/`), { method: "DELETE" }),
    (person) => `Removing ${person.employee_name} from ${person.device_name}.`,
  );
}

export async function syncHistory(
  deviceId: number,
  timeZone: string,
  form: FormData,
): Promise<ActionResult<SyncLog>> {
  const [from, to] = [text(form, "from"), text(form, "to")];
  if (!isDay(from) || !isDay(to)) {
    return { ok: false, message: "Choose the first and the last day.", errors: {} };
  }
  const result = await runAction(
    () =>
      api<SyncLog>("/attendance/sync/", {
        method: "POST",
        body: {
          device: deviceId,
          start: startOfDay(from, timeZone),
          end: startOfDay(addDays(to, 1), timeZone),
        },
      }),
    "Reading the device's history. The sync history shows the outcome.",
  );
  if (!result.ok && result.errors.end) return { ...result, errors: { to: result.errors.end } };
  return result;
}
