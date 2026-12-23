import type { components } from "@/lib/api-types";

type Schemas = components["schemas"];
/** The schema marks fields with a default as optional, but responses always contain them. */
type WithStatus<T extends { status?: unknown }> = T & { status: NonNullable<T["status"]> };

export type Profile = Schemas["Profile"];
export type Department = Schemas["Department"];
export type WorkSchedule = Schemas["WorkSchedule"];
// The schema says these names are always strings, but the API sends null when nothing is assigned.
export type Employee = Omit<Schemas["Employee"], "department_name" | "schedule_name"> & {
  department_name: string | null;
  schedule_name: string | null;
};
export type Device = Schemas["Device"];
export type DeviceStatus = Omit<WithStatus<Schemas["DeviceStatus"]>, "last_sync"> & {
  last_sync: SyncLog | null;
};
export type DeviceUser = WithStatus<Schemas["DeviceUser"]>;
export type ConnectionTest = Schemas["ConnectionTest"];
export type DeviceSyncResult = Schemas["DeviceSyncResult"];
export type SyncLog = WithStatus<Schemas["SyncLog"]>;
export type Face = Schemas["Face"];
export type FaceCapture = Schemas["FaceCapture"];
export type Card = Schemas["Card"];
export type PinStatus = Schemas["PinStatus"];
export type Enrollment = WithStatus<Schemas["Enrollment"]>;
export type AttendanceRecord = Schemas["AttendanceRecord"];
export type DailySummary = Schemas["DailySummary"];
export type MonthlySummary = Schemas["MonthlySummary"];
export type DeviceEvent = Schemas["DeviceEvent"];
export type DeviceEventDetail = Schemas["DeviceEventDetail"];
export type AuditLog = Schemas["AuditLog"];

export type Page<T> = {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
};

export type FieldErrors = Record<string, string[]>;

export type ActionResult<T = unknown> =
  | { ok: true; message: string; data: T }
  | { ok: false; message: string; errors: FieldErrors };

export type SearchParams = Promise<Record<string, string | string[] | undefined>>;
export type IdParams = Promise<{ id: string }>;
export type Option = { value: string; label: string };
