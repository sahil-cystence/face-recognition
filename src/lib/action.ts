import "server-only";
import { refresh } from "next/cache";
import type { ActionResult } from "@/utils/types";
import { ApiError } from "./api";

/** Run a mutation inside a Server Action and turn API errors into a result the form can show. */
export async function runAction<T>(
  work: () => Promise<T>,
  message: string | ((data: T) => string),
): Promise<ActionResult<T>> {
  try {
    const data = await work();
    refresh();
    return { ok: true, data, message: typeof message === "string" ? message : message(data) };
  } catch (error) {
    if (!(error instanceof ApiError)) throw error; // Includes the redirect to the login page.
    const details = Object.values(error.errors).flat();
    return {
      ok: false,
      message: details.length ? [...new Set(details)].join(" ") : error.message,
      errors: error.errors,
    };
  }
}

export const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
export const textOrNull = (form: FormData, name: string) => text(form, name) || null;
export const numberOrNull = (form: FormData, name: string) => {
  const value = text(form, name);
  return value ? Number(value) : null;
};
export const checked = (form: FormData, name: string) => form.get(name) === "on";

const comparable = (value: unknown) =>
  JSON.stringify(
    // The API returns times with seconds, time inputs without.
    typeof value === "string" ? value.replace(/^(\d{2}:\d{2}):00$/, "$1") : (value ?? null),
  );

/**
 * Keep only what the user changed. The form posts the record it was opened with as `initial`, so a
 * colleague's edit of another field survives, and a device is not re-checked for a mere rename.
 */
export function changedFields<T extends object>(form: FormData, body: T): Partial<T> {
  const initial = JSON.parse(text(form, "initial") || "{}") as Record<string, unknown>;
  return Object.fromEntries(
    Object.entries(body).filter(([name, value]) => comparable(value) !== comparable(initial[name])),
  ) as Partial<T>;
}
