import { notFound } from "next/navigation";
import { AssignEmployeeForm } from "@/components/forms/AssignEmployeeForm";
import { DepartmentForm } from "@/components/forms/DepartmentForm";
import { DeviceForm } from "@/components/forms/DeviceForm";
import { EmployeeForm } from "@/components/forms/EmployeeForm";
import { ScheduleForm } from "@/components/forms/ScheduleForm";
import { SyncHistoryForm } from "@/components/forms/SyncHistoryForm";
import { StatusBadge } from "@/components/ui/badge";
import { DescriptionList } from "@/components/ui/card";
import {
  activeDeviceOptions,
  departmentOptions,
  getDepartment,
  getDevice,
  getDeviceEvent,
  getEmployee,
  getMe,
  getSchedule,
  readParams,
  scheduleOptions,
} from "@/lib/queries";
import { searchEmployees } from "@/server-actions/employees";
import { formatDateTime, today } from "@/utils/date";
import { labelOf } from "@/utils/labels";
import type { IdParams, SearchParams } from "@/utils/types";

type WithId = { params: IdParams };

async function requireRole(role: "canManage" | "isAdmin") {
  if (!(await getMe())[role]) notFound();
}

export async function AddEmployee() {
  await requireRole("canManage");
  const [departments, schedules, devices] = await Promise.all([
    departmentOptions(),
    scheduleOptions(),
    activeDeviceOptions(),
  ]);
  return <EmployeeForm departments={departments} schedules={schedules} scanners={devices} />;
}

export async function EditEmployee({ params }: WithId) {
  await requireRole("canManage");
  const [employee, departments, schedules] = await Promise.all([
    getEmployee((await params).id),
    departmentOptions(),
    scheduleOptions(),
  ]);
  return <EmployeeForm employee={employee} departments={departments} schedules={schedules} />;
}

export async function AddDepartment() {
  await requireRole("canManage");
  return <DepartmentForm />;
}

export async function EditDepartment({ params }: WithId) {
  await requireRole("canManage");
  return <DepartmentForm department={await getDepartment((await params).id)} />;
}

export async function AddSchedule() {
  await requireRole("canManage");
  return <ScheduleForm />;
}

export async function EditSchedule({ params }: WithId) {
  await requireRole("canManage");
  return <ScheduleForm schedule={await getSchedule((await params).id)} />;
}

export async function AddDevice() {
  await requireRole("isAdmin");
  return <DeviceForm />;
}

export async function EditDevice({ params }: WithId) {
  await requireRole("isAdmin");
  return <DeviceForm device={await getDevice((await params).id)} />;
}

export async function AssignEmployee({
  params,
  searchParams,
}: WithId & { searchParams: SearchParams }) {
  await requireRole("canManage");
  const { device_user_id } = await readParams(searchParams);
  const [device, employees] = await Promise.all([
    getDevice((await params).id),
    searchEmployees(""),
  ]);
  return (
    <>
      <p className="mb-4 text-sm text-muted">
        {device_user_id
          ? `Choose who has ID ${device_user_id} on ${device.name}. An administrator can then fetch older attendance to credit past punches.`
          : `The person, with any face, cards and PIN, is written to ${device.name}.`}
      </p>
      <AssignEmployeeForm
        deviceId={device.id}
        deviceUserId={device_user_id}
        initialEmployees={employees}
      />
    </>
  );
}

export async function SyncHistory({ params }: WithId) {
  await requireRole("isAdmin");
  return <SyncHistoryForm device={await getDevice((await params).id)} today={today()} />;
}

export async function DeviceEventDetails({ params }: WithId) {
  const event = await getDeviceEvent((await params).id);
  return (
    <>
      <DescriptionList
        items={[
          ["Outcome", <StatusBadge key="outcome" status={event.processing} />],
          ["Employee", event.employee_name],
          ["Happened", formatDateTime(event.occurred_at)],
          ["Received", formatDateTime(event.received_at)],
          ["Device", event.device_name],
          ["Door", String(event.door)],
          ["Person ID", event.device_user_id],
          ["Card number", event.card_number],
          ["Method", `${labelOf(event.auth_method)} (code ${event.method_code})`],
          ["Direction", labelOf(event.direction ?? "unspecified")],
          ["Error code", String(event.error_code)],
          ["Source", labelOf(event.source)],
        ]}
      />
      <h3 className="mt-6 mb-2 text-sm font-medium">Original device data</h3>
      <pre className="max-h-64 overflow-auto rounded-lg bg-subtle p-3 text-xs">
        {JSON.stringify(event.raw, null, 2)}
      </pre>
    </>
  );
}
