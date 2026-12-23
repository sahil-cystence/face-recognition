"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { TextField } from "@/components/ui/field";
import { useServerAction } from "@/hooks/use-server-action";
import { addCard } from "@/server-actions/credentials";

export function CardForm({ employeeId }: { employeeId: number }) {
  const [added, setAdded] = useState(0);
  const { pending, errors, onSubmit } = useServerAction(addCard.bind(null, employeeId), () =>
    setAdded(added + 1),
  );
  return (
    // A new key empties the form for the next card.
    <form key={added} onSubmit={onSubmit} className="flex flex-wrap items-start gap-3">
      <TextField
        label="Card number"
        name="card_number"
        required
        minLength={4}
        maxLength={31}
        pattern="[0-9A-Fa-f]+"
        title="Digits 0–9 and letters A–F"
        placeholder="FB66983B"
        className="min-w-40 flex-1"
        error={errors.card_number}
      />
      <TextField
        label="Label"
        name="label"
        maxLength={100}
        placeholder="White card"
        className="min-w-40 flex-1"
        error={errors.label}
      />
      <Button type="submit" variant="secondary" disabled={pending} className="mt-6.5">
        {pending ? "Adding…" : "Add card"}
      </Button>
    </form>
  );
}
