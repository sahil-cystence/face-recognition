"use client";

import { TextField } from "@/components/ui/field";
import { useServerAction } from "@/hooks/use-server-action";
import { updateProfile } from "@/server-actions/profile";
import type { Profile } from "@/utils/types";
import { FormFooter } from "./FormFooter";

export function ProfileForm({ profile }: { profile: Profile }) {
  const { pending, errors, onSubmit } = useServerAction(updateProfile);
  return (
    <form onSubmit={onSubmit} className="grid gap-4 sm:grid-cols-2">
      <TextField
        label="First name"
        name="first_name"
        maxLength={150}
        autoComplete="given-name"
        defaultValue={profile.first_name}
        error={errors.first_name}
      />
      <TextField
        label="Last name"
        name="last_name"
        maxLength={150}
        autoComplete="family-name"
        defaultValue={profile.last_name}
        error={errors.last_name}
      />
      <TextField
        label="Email"
        name="email"
        type="email"
        autoComplete="email"
        className="sm:col-span-2"
        defaultValue={profile.email}
        error={errors.email}
      />
      <FormFooter pending={pending} label="Save profile" />
    </form>
  );
}
