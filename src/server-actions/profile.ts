"use server";

import { runAction, text } from "@/lib/action";
import { api } from "@/lib/api";
import type { Profile } from "@/utils/types";

export async function updateProfile(form: FormData) {
  return runAction(
    () =>
      api<Profile>("/auth/me/", {
        method: "PATCH",
        body: {
          first_name: text(form, "first_name"),
          last_name: text(form, "last_name"),
          email: text(form, "email"),
        },
      }),
    "Profile saved.",
  );
}
