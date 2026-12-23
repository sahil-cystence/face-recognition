"use client";

import { CheckboxField, SelectField, TextField } from "@/components/ui/field";
import { routes } from "@/config/routes";
import { useCloseForm, useLeaveForm } from "@/context/modal-context";
import { useServerAction } from "@/hooks/use-server-action";
import { saveDevice } from "@/server-actions/devices";
import { TIME_ZONE } from "@/utils/date";
import { directionModes, toOptions } from "@/utils/labels";
import type { Device } from "@/utils/types";
import { FormFooter } from "./FormFooter";

export function DeviceForm({ device }: { device?: Device }) {
  const leaveTo = useLeaveForm();
  const close = useCloseForm(device ? routes.device(device.id) : routes.devices);
  const { pending, errors, onSubmit } = useServerAction(
    saveDevice.bind(null, device?.id ?? null),
    (saved) => (device ? close() : leaveTo(routes.device(saved.id))),
  );
  const port = { type: "number", min: 1, max: 65535, required: true };
  return (
    <form onSubmit={onSubmit} className="grid gap-4 sm:grid-cols-2">
      {device && <input type="hidden" name="initial" value={JSON.stringify(device)} />}
      <TextField
        label="Name"
        name="name"
        required
        maxLength={100}
        defaultValue={device?.name}
        error={errors.name}
      />
      <TextField
        label="Location"
        name="location"
        maxLength={200}
        defaultValue={device?.location}
        error={errors.location}
      />
      <TextField
        label="IP address or host name"
        name="host"
        required
        maxLength={253}
        placeholder="192.168.1.108"
        defaultValue={device?.host}
        error={errors.host}
      />
      <SelectField
        label="Connection"
        name="transport"
        options={toOptions("netsdk", "cgi")}
        defaultValue={device?.transport}
        hint="NetSDK needs Dahua's library on the server."
        error={errors.transport}
      />
      <TextField
        label="NetSDK port"
        name="sdk_port"
        {...port}
        defaultValue={device?.sdk_port ?? 37777}
        error={errors.sdk_port}
      />
      <TextField
        label="HTTP port"
        name="http_port"
        {...port}
        defaultValue={device?.http_port ?? 80}
        error={errors.http_port}
      />
      <TextField
        label="Device user name"
        name="username"
        required
        maxLength={63}
        autoComplete="off"
        defaultValue={device?.username}
        error={errors.username}
      />
      <TextField
        label="Device password"
        name="password"
        type="password"
        required={!device}
        maxLength={63}
        autoComplete="new-password"
        hint={device && "Leave empty to keep it. Needed when the host or user name changes."}
        error={errors.password}
      />
      <SelectField
        label="Direction of punches"
        name="direction_mode"
        options={directionModes}
        defaultValue={device?.direction_mode}
        error={errors.direction_mode}
      />
      <TextField
        label="Time zone of the device clock"
        name="timezone"
        required
        placeholder="Asia/Karachi"
        defaultValue={device?.timezone ?? TIME_ZONE}
        error={errors.timezone}
      />
      <CheckboxField label="Use HTTPS" name="use_https" defaultChecked={device?.use_https} />
      <CheckboxField
        label="Device reports times in UTC"
        name="clock_is_utc"
        defaultChecked={device?.clock_is_utc}
      />
      <FormFooter
        pending={pending}
        label={device ? "Save changes" : "Add device"}
        onCancel={close}
      />
    </form>
  );
}
