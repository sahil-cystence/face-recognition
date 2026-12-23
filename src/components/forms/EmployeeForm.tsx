"use client";

import { useState } from "react";
import { SelectField, TextField } from "@/components/ui/field";
import { routes } from "@/config/routes";
import { useCloseForm, useLeaveForm } from "@/context/modal-context";
import { useServerAction } from "@/hooks/use-server-action";
import { createEmployee, updateEmployee } from "@/server-actions/employees";
import type { Employee, Option } from "@/utils/types";
import { FormFooter } from "./FormFooter";
import { ScanFace } from "./ScanFace";

export function EmployeeForm({
  employee,
  departments,
  schedules,
  scanners = [],
}: {
  employee?: Employee;
  departments: Option[];
  schedules: Option[];
  /** Devices that can photograph a new employee. */
  scanners?: Option[];
}) {
  const [scanning, setScanning] = useState(false);
  const leaveTo = useLeaveForm();
  const close = useCloseForm(employee ? routes.employee(employee.id) : routes.employees);
  const { pending, errors, onSubmit } = useServerAction(
    employee ? updateEmployee.bind(null, employee.id) : createEmployee,
    // A new employee still needs a face, card or PIN, so continue there.
    (saved) => (employee ? close() : leaveTo(routes.employeeCredentials(saved.id))),
  );
  return (
    <form onSubmit={onSubmit} className="grid gap-4 sm:grid-cols-2">
      {employee && <input type="hidden" name="initial" value={JSON.stringify(employee)} />}
      {scanners.length > 0 && (
        <ScanFace devices={scanners} error={errors.face_capture} onScanning={setScanning} />
      )}
      <TextField
        label="Employee code"
        name="employee_code"
        required
        maxLength={30}
        pattern="[A-Za-z0-9_\-]+"
        title="Letters, digits, hyphens and underscores"
        hint="Also the person's ID on new devices."
        defaultValue={employee?.employee_code}
        error={errors.employee_code}
      />
      <TextField
        label="Full name"
        name="full_name"
        required
        maxLength={100}
        defaultValue={employee?.full_name}
        error={errors.full_name}
      />
      <TextField
        label="Email"
        name="email"
        type="email"
        defaultValue={employee?.email}
        error={errors.email}
      />
      <TextField
        label="Phone"
        name="phone"
        type="tel"
        maxLength={32}
        defaultValue={employee?.phone}
        error={errors.phone}
      />
      <TextField
        label="Job title"
        name="job_title"
        maxLength={100}
        defaultValue={employee?.job_title}
        error={errors.job_title}
      />
      <TextField
        label="Hire date"
        name="hire_date"
        type="date"
        defaultValue={employee?.hire_date ?? ""}
        error={errors.hire_date}
      />
      <SelectField
        label="Department"
        name="department"
        options={departments}
        emptyLabel="None"
        defaultValue={employee?.department ?? ""}
        error={errors.department}
      />
      <SelectField
        label="Schedule"
        name="schedule"
        options={schedules}
        emptyLabel="None"
        hint="Without one, every day is expected and nobody is late."
        defaultValue={employee?.schedule ?? ""}
        error={errors.schedule}
      />
      <FormFooter
        pending={pending}
        disabled={scanning}
        label={employee ? "Save changes" : "Add employee"}
        onCancel={close}
      />
    </form>
  );
}
