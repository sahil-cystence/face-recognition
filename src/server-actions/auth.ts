"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { routes } from "@/config/routes";
import { text } from "@/lib/action";
import { api, ApiError } from "@/lib/api";
import { ACCESS_COOKIE, REFRESH_COOKIE, setTokenCookie } from "@/utils/cookies";
import type { ActionResult, Profile } from "@/utils/types";

const fail = (message: string): ActionResult<never> => ({ ok: false, message, errors: {} });

export async function login(form: FormData): Promise<ActionResult<never>> {
  try {
    const tokens = await api<{ access: string; refresh: string }>("/auth/login/", {
      method: "POST",
      token: null,
      body: { username: text(form, "username"), password: String(form.get("password") ?? "") },
    });
    const profile = await api<Profile>("/auth/me/", { token: tokens.access });
    if (profile.role === "integration" && !profile.is_superuser) {
      return fail("This account is for machines. Sign in with a personal account.");
    }
    const store = await cookies();
    setTokenCookie(store, ACCESS_COOKIE, tokens.access);
    setTokenCookie(store, REFRESH_COOKIE, tokens.refresh);
  } catch (error) {
    if (!(error instanceof ApiError)) throw error;
    if (error.status === 401) return fail("The user name or password is not correct.");
    return { ok: false, message: error.message, errors: error.errors };
  }
  redirect(safePath(text(form, "next")));
}

/** Only a path on this site, so that a crafted link cannot send people elsewhere after login. */
function safePath(next: string) {
  const base = "http://internal.invalid";
  if (!next.startsWith("/") || !URL.canParse(next, base)) return routes.dashboard;
  const url = new URL(next, base);
  return url.origin === base ? url.pathname + url.search : routes.dashboard;
}

export async function logout() {
  const store = await cookies();
  store.delete(ACCESS_COOKIE);
  store.delete(REFRESH_COOKIE);
  redirect(routes.login);
}
