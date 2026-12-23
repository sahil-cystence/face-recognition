import "server-only";
import { cookies, headers } from "next/headers";
import { redirect, unstable_rethrow } from "next/navigation";
import { ACCESS_COOKIE } from "@/utils/cookies";
import type { FieldErrors, Page } from "@/utils/types";

export const API_BASE = `${(process.env.API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "")}/api/v1`;

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly errors: FieldErrors = {},
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export type Query = Record<string, string | number | boolean | null | undefined>;
type Options = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  query?: Query;
  /** A plain object is sent as JSON, a FormData as multipart. */
  body?: unknown;
  /** Defaults to the signed-in user's token. `null` sends none. */
  token?: string | null;
};

/** Call the Django API. A rejected session goes to the login page; other failures throw ApiError. */
export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const { method = "GET", query = {}, body } = options;
  const token =
    options.token === undefined ? (await cookies()).get(ACCESS_COOKIE)?.value : options.token;
  // Lets the backend log and throttle the real client; it trusts this only when NUM_PROXIES is set.
  const forwardedFor = (await headers()).get("x-forwarded-for");

  const params = new URLSearchParams();
  for (const [name, value] of Object.entries(query)) {
    if (value != null && value !== "") params.set(name, String(value));
  }
  const isForm = body instanceof FormData;

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}${params.size ? `?${params}` : ""}`, {
      method,
      headers: {
        Accept: "application/json",
        ...(token && { Authorization: `Bearer ${token}` }),
        ...(forwardedFor && { "X-Forwarded-For": forwardedFor }),
        ...(body !== undefined && !isForm && { "Content-Type": "application/json" }),
      },
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
    });
  } catch (error) {
    // Next.js aborts requests when a render ends early; that is no outage.
    unstable_rethrow(error);
    if (error instanceof Error && error.name === "AbortError") throw error;
    console.error(`API unreachable: ${method} ${path}`, error);
    throw new ApiError(0, "The attendance server cannot be reached. Try again in a moment.");
  }

  if (response.status === 401 && options.token === undefined) redirect("/login?expired=1");
  if (!response.ok) {
    const problem = await response.json().catch(() => null);
    throw new ApiError(
      response.status,
      problem?.message || `The server answered with an error (${response.status}).`,
      problem?.errors,
    );
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export const segment = (value: string | number) => encodeURIComponent(String(value));

/** Every row of a list, for select boxes and totals. */
export async function apiAll<T>(path: string, query: Query = {}): Promise<T[]> {
  const load = (page: number) =>
    api<Page<T>>(path, { query: { ...query, page, page_size: 200 } });
  const first = await load(1);
  const rest = await Promise.all(
    Array.from({ length: Math.ceil(first.count / 200) - 1 }, (_, index) => load(index + 2)),
  );
  return [first, ...rest].flatMap((page) => page.results);
}
