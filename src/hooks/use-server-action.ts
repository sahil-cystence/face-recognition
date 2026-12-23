"use client";

import { unstable_rethrow } from "next/navigation";
import { useState, useTransition, type FormEvent } from "react";
import { toast } from "sonner";
import type { ActionResult, FieldErrors } from "@/utils/types";

/** Run a Server Action with a pending state, a toast for the outcome and errors per field. */
export function useServerAction<T>(
  action: (form: FormData) => Promise<ActionResult<T>>,
  onSuccess?: (data: T) => void,
) {
  const [pending, startTransition] = useTransition();
  const [errors, setErrors] = useState<FieldErrors>({});

  const run = (form = new FormData()) =>
    startTransition(async () => {
      try {
        const result = await action(form);
        if (!result) return; // The action redirected.
        if (result.ok) {
          setErrors({});
          toast.success(result.message);
          onSuccess?.(result.data);
        } else {
          setErrors(result.errors);
          toast.error(result.message);
        }
      } catch (error) {
        unstable_rethrow(error);
        toast.error("The request could not be sent. Check your connection and try again.");
      }
    });

  /** Not `<form action>`, because React would empty the form even when saving failed. */
  const onSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    run(new FormData(event.currentTarget));
  };

  return { pending, errors, run, onSubmit };
}
