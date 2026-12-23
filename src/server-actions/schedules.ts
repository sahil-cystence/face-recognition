"use server";

import { changedFields, numberOrNull, runAction, text, textOrNull } from "@/lib/action";
import { api, segment } from "@/lib/api";
import type { WorkSchedule } from "@/utils/types";

const WINDOWS = ["check_in_from", "check_in_until", "check_out_from", "check_out_until"];

export async function saveSchedule(id: number | null, form: FormData) {
  const body = {
    name: text(form, "name"),
    start_time: text(form, "start_time"),
    end_time: text(form, "end_time"),
    day_starts_at: text(form, "day_starts_at") || "00:00",
    late_grace_minutes: numberOrNull(form, "late_grace_minutes") ?? 0,
    work_days: form.getAll("work_days").map(Number),
    ...Object.fromEntries(WINDOWS.map((name) => [name, textOrNull(form, name)])),
  };
  return runAction(
    () =>
      id === null
        ? api<WorkSchedule>("/schedules/", { method: "POST", body })
        : api<WorkSchedule>(`/schedules/${segment(id)}/`, {
            method: "PATCH",
            body: changedFields(form, body),
          }),
    "Schedule saved.",
  );
}

export async function deleteSchedule(id: number) {
  return runAction(
    () => api<void>(`/schedules/${segment(id)}/`, { method: "DELETE" }),
    "Schedule deleted.",
  );
}
