"use client";

import { TextField } from "@/components/ui/field";
import { routes } from "@/config/routes";
import { useCloseForm } from "@/context/modal-context";
import { useServerAction } from "@/hooks/use-server-action";
import { syncHistory } from "@/server-actions/devices";
import type { Device } from "@/utils/types";
import { FormFooter } from "./FormFooter";

export function SyncHistoryForm({ device, today }: { device: Device; today: string }) {
  const close = useCloseForm(routes.deviceSyncLogs(device.id));
  const { pending, errors, onSubmit } = useServerAction(
    syncHistory.bind(null, device.id, device.timezone ?? "UTC"),
    close,
  );
  return (
    <form onSubmit={onSubmit} className="grid gap-4 sm:grid-cols-2">
      <p className="text-sm text-muted sm:col-span-2">
        Reads up to 31 days of records stored on {device.name}. Repeating a period is safe, and it
        credits the punches of people who were assigned since.
      </p>
      <TextField label="First day" name="from" type="date" required max={today} />
      <TextField label="Last day" name="to" type="date" required max={today} error={errors.to} />
      <FormFooter pending={pending} label="Fetch history" onCancel={close} />
    </form>
  );
}
