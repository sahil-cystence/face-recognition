type Id = number | string;

export const routes = {
  login: "/login",
  dashboard: "/dashboard",
  employees: "/employees",
  employee: (id: Id) => `/employees/${id}`,
  employeeCredentials: (id: Id) => `/employees/${id}/credentials`,
  employeeDevices: (id: Id) => `/employees/${id}/devices`,
  employeeAttendance: (id: Id) => `/employees/${id}/attendance`,
  departments: "/departments",
  schedules: "/schedules",
  attendance: "/attendance",
  attendanceMonthly: "/attendance/monthly",
  attendanceRecords: "/attendance/records",
  devices: "/devices",
  device: (id: Id) => `/devices/${id}`,
  devicePeople: (id: Id) => `/devices/${id}/people`,
  deviceSyncLogs: (id: Id) => `/devices/${id}/sync-logs`,
  deviceEvents: "/device-events",
  syncLogs: "/sync-logs",
  auditLogs: "/audit-logs",
  profile: "/profile",
  modal: {
    addEmployee: "/modal/add-employee",
    editEmployee: (id: Id) => `/modal/edit-employee/${id}`,
    addDepartment: "/modal/add-department",
    editDepartment: (id: Id) => `/modal/edit-department/${id}`,
    addSchedule: "/modal/add-schedule",
    editSchedule: (id: Id) => `/modal/edit-schedule/${id}`,
    addDevice: "/modal/add-device",
    editDevice: (id: Id) => `/modal/edit-device/${id}`,
    assignEmployee: (deviceId: Id, deviceUserId?: string) =>
      `/modal/assign-employee/${deviceId}` +
      (deviceUserId ? `?device_user_id=${encodeURIComponent(deviceUserId)}` : ""),
    syncHistory: (deviceId: Id) => `/modal/sync-history/${deviceId}`,
    deviceEvent: (id: Id) => `/modal/device-event/${id}`,
  },
};
