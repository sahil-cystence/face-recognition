"use client";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { login } from "@/server-actions/auth";
import { useActionState } from "react";
import type { ActionResult } from "@/utils/types";

export function LoginForm({ next }: { next: string }) {
  const [state, action, pending] = useActionState(
    async (_: { result: ActionResult; username: string } | null, form: FormData) => ({
      result: await login(form),
      username: String(form.get("username")),
    }),
    null,
  );
  return (
    <form action={action} className="flex flex-col gap-4">
      {state?.result && !state.result.ok && <Alert tone="critical">{state.result.message}</Alert>}
      <input type="hidden" name="next" value={next} />
      <TextField
        label="User name"
        name="username"
        autoComplete="username"
        autoCapitalize="none"
        required
        defaultValue={state?.username}
      />
      <TextField
        label="Password"
        name="password"
        type="password"
        autoComplete="current-password"
        required
      />
      <Button type="submit" disabled={pending} className="mt-2">
        {pending ? "Signing in…" : "Sign in"}
      </Button>
    </form>
  );
}
