import "server-only";
import { notFound } from "next/navigation";
import { cache } from "react";
import { PAGE_SIZE } from "@/components/common/Pagination";
import type {
  AttendanceRecord,
  AuditLog,
  Card,
  DailySummary,
  Department,
  Device,
  DeviceEvent,
  DeviceEventDetail,
  DeviceStatus,
  DeviceUser,
  Employee,
  Enrollment,
  Face,
  MonthlySummary,
  Option,
  Page,
  PinStatus,
  Profile,
  SearchParams,
  SyncLog,
  WorkSchedule,
} from "@/utils/types";
import { api, apiAll, ApiError, segment, type Query } from "./api";

type Id = string | number;

async function found<T>(request: Promise<T>): Promise<T> {
  try {
    return await request;
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    throw error;
  }
}

/** One page of a list. A filter the API rejects, such as a future date, is shown, not thrown. */
async function list<T>(path: string, query: Query): Promise<Page<T> & { error?: string }> {
  try {
    return await api<Page<T>>(path, { query: { page_size: PAGE_SIZE, ...query } });
  } catch (error) {
    if (!(error instanceof ApiError) || ![400, 404].includes(error.status)) throw error;
    const details = Object.values(error.errors).flat().join(" ");
    return { count: 0, next: null, previous: null, results: [], error: details || error.message };
  }
}

/** Flatten a page's search parameters; a repeated one counts once. */
export async function readParams(searchParams: SearchParams): Promise<Record<string, string>> {
  return Object.fromEntries(
    Object.entries(await searchParams).flatMap(([name, value]) => {
      const single = Array.isArray(value) ? value[0] : value;
      return single ? [[name, single]] : [];
    }),
  );
}

/** The signed-in user. Permissions only decide what is shown; the API enforces them. */
export const getMe = cache(async () => {
  const profile = await api<Profile>("/auth/me/");
  const isAdmin = profile.is_superuser || profile.role === "admin";
  return {
    ...profile,
    isAdmin,
    canManage: isAdmin || profile.role === "hr",
    displayName: [profile.first_name, profile.last_name].filter(Boolean).join(" ") || profile.username,
  };
});

export const getEmployee = cache((id: Id) => found(api<Employee>(`/employees/${segment(id)}/`)));
export const getDepartment = (id: Id) => found(api<Department>(`/departments/${segment(id)}/`));
export const getSchedule = (id: Id) => found(api<WorkSchedule>(`/schedules/${segment(id)}/`));
export const getDevice = cache((id: Id) => found(api<Device>(`/devices/${segment(id)}/`)));
export const getDeviceStatus = cache((id: Id) =>
  found(api<DeviceStatus>(`/devices/${segment(id)}/status/`)),
);
export const getDeviceEvent = (id: Id) =>
  found(api<DeviceEventDetail>(`/device-events/${segment(id)}/`));

export const listEmployees = (query: Query) => list<Employee>("/employees/", query);
export const listDepartments = (query: Query) => list<Department>("/departments/", query);
export const listSchedules = (query: Query) => list<WorkSchedule>("/schedules/", query);
export const listDevices = (query: Query) => list<Device>("/devices/", query);
export const listDevicePeople = (id: Id, query: Query) =>
  list<DeviceUser>(`/devices/${segment(id)}/users/`, query);
export const listSyncLogs = (query: Query) => list<SyncLog>("/sync-logs/", query);
export const listDeviceEvents = (query: Query) => list<DeviceEvent>("/device-events/", query);
export const listAuditLogs = (query: Query) => list<AuditLog>("/audit-logs/", query);
export const listRecords = (query: Query) => list<AttendanceRecord>("/attendance/records/", query);
export const listEmployeeRecords = (id: Id, query: Query) =>
  list<AttendanceRecord>(`/employees/${segment(id)}/attendance/`, query);
export const listDaily = (query: Query) => list<DailySummary>("/attendance/summary/daily/", query);
export const listMonthly = (query: Query) =>
  list<MonthlySummary>("/attendance/summary/monthly/", query);

export const allDevices = cache(() => apiAll<Device>("/devices/"));
export const allDailyToday = () => apiAll<DailySummary>("/attendance/summary/daily/");

const options = (rows: { id: number; name: string }[]): Option[] =>
  rows.map(({ id, name }) => ({ value: String(id), label: name }));
export const departmentOptions = async () => options(await apiAll<Department>("/departments/"));
export const scheduleOptions = async () => options(await apiAll<WorkSchedule>("/schedules/"));
export const deviceOptions = async () => options(await allDevices());
export const activeDeviceOptions = async () =>
  options((await allDevices()).filter((device) => device.is_active));

/** `null` when no photo is stored. */
export async function getFace(employeeId: Id) {
  try {
    return await api<Face>(`/employees/${segment(employeeId)}/face/`);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}
export const getCards = (id: Id) => apiAll<Card>(`/employees/${segment(id)}/cards/`);
export const getPinStatus = (id: Id) => api<PinStatus>(`/employees/${segment(id)}/pin/`);
export const getEnrollments = (id: Id) =>
  apiAll<Enrollment>(`/employees/${segment(id)}/enrollments/`);

/** The API lists people per device only, so ask every device for this employee. */
export async function getEmployeeDevices(employee: Employee): Promise<DeviceUser[]> {
  const devices = await allDevices();
  const matches = await Promise.all(
    devices.map((device) =>
      apiAll<DeviceUser>(`/devices/${device.id}/users/`, { search: employee.employee_code }),
    ),
  );
  return matches.flat().filter((person) => person.employee === employee.id);
}
