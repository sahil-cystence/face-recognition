"use server";

import { runAction, text } from "@/lib/action";
import { api, segment } from "@/lib/api";
import type { Department } from "@/utils/types";

export async function saveDepartment(id: number | null, form: FormData) {
  return runAction(
    () =>
      api<Department>(id === null ? "/departments/" : `/departments/${segment(id)}/`, {
        method: id === null ? "POST" : "PATCH",
        body: { name: text(form, "name") },
      }),
    "Department saved.",
  );
}

export async function deleteDepartment(id: number) {
  return runAction(
    () => api<void>(`/departments/${segment(id)}/`, { method: "DELETE" }),
    "Department deleted.",
  );
}
