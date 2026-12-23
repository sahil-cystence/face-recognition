"use server";

import { changedFields, numberOrNull, runAction, text, textOrNull } from "@/lib/action";
import { api, segment } from "@/lib/api";
import type { Employee, Option, Page } from "@/utils/types";

const employeeBody = (form: FormData) => ({
  employee_code: text(form, "employee_code"),
  full_name: text(form, "full_name"),
  email: text(form, "email"),
  phone: text(form, "phone"),
  job_title: text(form, "job_title"),
  department: numberOrNull(form, "department"),
  schedule: numberOrNull(form, "schedule"),
  hire_date: textOrNull(form, "hire_date"),
});

export async function createEmployee(form: FormData) {
  const body = { ...employeeBody(form), face_capture: textOrNull(form, "face_capture") };
  return runAction(
    () => api<Employee>("/employees/", { method: "POST", body }),
    (employee) =>
      `${employee.full_name} added.${body.face_capture ? " The face is sent to the device." : ""}`,
  );
}

export async function updateEmployee(id: number, form: FormData) {
  return runAction(
    () =>
      api<Employee>(`/employees/${segment(id)}/`, {
        method: "PATCH",
        body: changedFields(form, employeeBody(form)),
      }),
    "Employee saved.",
  );
}

export async function setEmployeeActive(id: number, active: boolean) {
  return runAction(
    () =>
      api<Employee>(`/employees/${segment(id)}/${active ? "activate" : "deactivate"}/`, {
        method: "POST",
      }),
    active
      ? "Employee reactivated. Assign devices again to restore access."
      : "Employee deactivated. Access is being removed from every device.",
  );
}

export async function searchEmployees(search: string): Promise<Option[]> {
  const page = await api<Page<Employee>>("/employees/", {
    query: { search, is_active: true, page_size: 20 },
  });
  return page.results.map((employee) => ({
    value: String(employee.id),
    label: `${employee.full_name} (${employee.employee_code})`,
  }));
}
