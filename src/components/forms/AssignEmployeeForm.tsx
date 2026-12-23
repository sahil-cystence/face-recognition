"use client";

import { useEffect, useState } from "react";
import { controlClass, TextField } from "@/components/ui/field";
import { routes } from "@/config/routes";
import { useCloseForm } from "@/context/modal-context";
import { useServerAction } from "@/hooks/use-server-action";
import { assignEmployee } from "@/server-actions/devices";
import { searchEmployees } from "@/server-actions/employees";
import type { Option } from "@/utils/types";
import { FormFooter } from "./FormFooter";

export function AssignEmployeeForm({
  deviceId,
  deviceUserId,
  initialEmployees,
}: {
  deviceId: number;
  deviceUserId?: string;
  initialEmployees: Option[];
}) {
  const close = useCloseForm(routes.devicePeople(deviceId));
  const { pending, errors, onSubmit } = useServerAction(assignEmployee.bind(null, deviceId), close);
  const [search, setSearch] = useState("");
  const [found, setFound] = useState<Option[]>();

  useEffect(() => {
    if (!search.trim()) return;
    let current = true;
    const timer = setTimeout(async () => {
      const result = await searchEmployees(search.trim()).catch(() => []);
      if (current) setFound(result);
    }, 300);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [search]);

  const employees = search.trim() && found ? found : initialEmployees;
  return (
    <form onSubmit={onSubmit} className="grid gap-4">
      <div className="flex flex-col gap-1.5">
        <label htmlFor="employee-search" className="text-sm font-medium">
          Employee
        </label>
        <input
          id="employee-search"
          type="search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search by name, code, email or phone"
          className={controlClass}
        />
        <div
          role="radiogroup"
          aria-label="Employees"
          className="max-h-60 divide-y divide-line overflow-y-auto rounded-lg border border-line"
        >
          {employees.map((employee) => (
            <label
              key={employee.value}
              className="flex items-center gap-2.5 px-3 py-2 text-sm hover:bg-subtle"
            >
              <input
                type="radio"
                name="employee"
                value={employee.value}
                required
                className="accent-brand"
              />
              {employee.label}
            </label>
          ))}
          {!employees.length && (
            <p className="px-3 py-4 text-sm text-muted">No active employee matches.</p>
          )}
        </div>
        {errors.employee && <p className="text-xs text-critical">{errors.employee.join(" ")}</p>}
      </div>
      <TextField
        label="Person ID on the device"
        name="device_user_id"
        maxLength={30}
        defaultValue={deviceUserId}
        placeholder="Same as the employee code"
        hint="Fill it in only when the person already exists on the device."
        error={errors.device_user_id}
      />
      <FormFooter pending={pending} label="Assign to device" onCancel={close} />
    </form>
  );
}
