"use client";

import { TextField } from "@/components/ui/field";
import { routes } from "@/config/routes";
import { useCloseForm } from "@/context/modal-context";
import { useServerAction } from "@/hooks/use-server-action";
import { saveSchedule } from "@/server-actions/schedules";
import { weekDays } from "@/utils/labels";
import type { WorkSchedule } from "@/utils/types";
import { FormFooter } from "./FormFooter";

type TimeName =
  | "start_time"
  | "end_time"
  | "day_starts_at"
  | "check_in_from"
  | "check_in_until"
  | "check_out_from"
  | "check_out_until";

export function ScheduleForm({ schedule }: { schedule?: WorkSchedule }) {
  const close = useCloseForm(routes.schedules);
  const { pending, errors, onSubmit } = useServerAction(
    saveSchedule.bind(null, schedule?.id ?? null),
    close,
  );
  const workDays = schedule?.work_days ?? [0, 1, 2, 3, 4];
  const time = (name: TimeName, label: string, extra?: { required?: boolean; hint?: string }) => (
    <TextField
      label={label}
      name={name}
      type="time"
      defaultValue={schedule?.[name]?.slice(0, 5) ?? (name === "day_starts_at" ? "00:00" : "")}
      error={errors[name]}
      {...extra}
    />
  );
  return (
    <form onSubmit={onSubmit} className="grid gap-4 sm:grid-cols-2">
      {schedule && <input type="hidden" name="initial" value={JSON.stringify(schedule)} />}
      <TextField
        label="Name"
        name="name"
        required
        maxLength={100}
        defaultValue={schedule?.name}
        error={errors.name}
      />
      <TextField
        label="Late after (minutes)"
        name="late_grace_minutes"
        type="number"
        min={0}
        max={32767}
        defaultValue={schedule?.late_grace_minutes ?? 0}
        hint="Grace period after the start."
        error={errors.late_grace_minutes}
      />
      {time("start_time", "Start", { required: true })}
      {time("end_time", "End", {
        required: true,
        hint: "Before the start means a night shift.",
      })}
      <fieldset className="sm:col-span-2">
        <legend className="mb-1.5 text-sm font-medium">Work days</legend>
        <div className="flex flex-wrap gap-2">
          {weekDays.map((day, index) => (
            <label
              key={day}
              className="cursor-pointer rounded-lg border border-line px-3 py-2 text-sm has-checked:border-brand has-checked:bg-brand-soft has-checked:text-brand has-focus-visible:outline-2 has-focus-visible:outline-brand"
            >
              <input
                type="checkbox"
                name="work_days"
                value={index}
                defaultChecked={workDays.includes(index)}
                className="sr-only"
              />
              {day}
            </label>
          ))}
        </div>
      </fieldset>
      <details className="sm:col-span-2" open={Object.keys(errors).some((k) => k.includes("_"))}>
        <summary className="cursor-pointer text-sm font-medium text-brand">
          Night shifts and check-in windows
        </summary>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            {time("day_starts_at", "Working day starts at", {
              hint: "Earlier punches count for the previous day. Use 12:00 for a 22:00–06:00 shift.",
            })}
          </div>
          <p className="text-sm text-muted sm:col-span-2">
            Windows decide the direction of a punch on devices that use schedule windows.
          </p>
          {time("check_in_from", "Check-in from")}
          {time("check_in_until", "Check-in until")}
          {time("check_out_from", "Check-out from")}
          {time("check_out_until", "Check-out until")}
        </div>
      </details>
      <FormFooter pending={pending} label="Save schedule" onCancel={close} />
    </form>
  );
}
