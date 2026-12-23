"use client";

import { TextField } from "@/components/ui/field";
import { routes } from "@/config/routes";
import { useCloseForm } from "@/context/modal-context";
import { useServerAction } from "@/hooks/use-server-action";
import { saveDepartment } from "@/server-actions/departments";
import type { Department } from "@/utils/types";
import { FormFooter } from "./FormFooter";

export function DepartmentForm({ department }: { department?: Department }) {
  const close = useCloseForm(routes.departments);
  const { pending, errors, onSubmit } = useServerAction(
    saveDepartment.bind(null, department?.id ?? null),
    close,
  );
  return (
    <form onSubmit={onSubmit} className="grid gap-4">
      <TextField
        label="Name"
        name="name"
        required
        maxLength={100}
        defaultValue={department?.name}
        error={errors.name}
      />
      <FormFooter pending={pending} label="Save department" onCancel={close} />
    </form>
  );
}
