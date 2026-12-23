"use client";

import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/field";
import { useServerAction } from "@/hooks/use-server-action";
import { assignDevice } from "@/server-actions/devices";
import type { Option } from "@/utils/types";

export function AssignDeviceForm({
  employeeId,
  devices,
}: {
  employeeId: number;
  devices: Option[];
}) {
  const { pending, errors, onSubmit } = useServerAction(assignDevice.bind(null, employeeId));
  return (
    <form onSubmit={onSubmit} className="flex flex-wrap items-end gap-3">
      <SelectField
        label="Assign to a device"
        name="device"
        options={devices}
        required
        className="w-full sm:w-64"
        error={errors.device_user_id ?? errors.employee}
      />
      <Button type="submit" variant="secondary" disabled={pending}>
        {pending ? "Assigning…" : "Assign"}
      </Button>
    </form>
  );
}
