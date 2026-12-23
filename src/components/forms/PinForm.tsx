"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { useServerAction } from "@/hooks/use-server-action";
import { setPin } from "@/server-actions/credentials";

export function PinForm({ employeeId, replace }: { employeeId: number; replace: boolean }) {
  const [saved, setSaved] = useState(0);
  const { pending, errors, onSubmit } = useServerAction(setPin.bind(null, employeeId), () =>
    setSaved(saved + 1),
  );
  return (
    <form key={saved} onSubmit={onSubmit} className="flex flex-wrap items-start gap-3">
      <TextField
        label={replace ? "New PIN" : "PIN"}
        name="pin"
        type="password"
        inputMode="numeric"
        autoComplete="off"
        required
        minLength={4}
        maxLength={8}
        pattern="[0-9]{4,8}"
        title="4 to 8 digits"
        hint="4 to 8 digits."
        className="min-w-40 flex-1"
        error={errors.pin}
      />
      <Button type="submit" variant="secondary" disabled={pending} className="mt-6.5">
        {pending ? "Saving…" : replace ? "Change PIN" : "Set PIN"}
      </Button>
    </form>
  );
}
