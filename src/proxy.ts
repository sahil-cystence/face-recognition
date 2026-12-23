import { NextResponse, type NextRequest } from "next/server";
import { ACCESS_COOKIE, REFRESH_COOKIE, setTokenCookie } from "@/utils/cookies";

const API_URL = (process.env.API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");

/** A new access token, `null` when the session is over, `undefined` when the API is unreachable. */
async function renew(refresh: string) {
  try {
    const response = await fetch(`${API_URL}/api/v1/auth/refresh/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh }),
    });
    if (response.ok) return ((await response.json()) as { access: string }).access;
    return response.status < 500 ? null : undefined;
  } catch {
    return undefined;
  }
}

/**
 * Keeps the session alive: the access token lasts minutes, and only a proxy or an action may set
 * cookies. This is no authorization check; the API verifies the token on every call.
 */
export async function proxy(request: NextRequest) {
  const { pathname, search, searchParams } = request.nextUrl;
  const isLogin = pathname === "/login";
  // Server Actions are POSTs. They handle a lost session themselves and must not be redirected.
  const isPage = request.method === "GET" || request.method === "HEAD";

  const toLogin = () => {
    const url = new URL("/login", request.url);
    if (pathname !== "/") url.searchParams.set("next", pathname + search);
    return NextResponse.redirect(url);
  };
  const clear = (response: NextResponse) => {
    response.cookies.delete(ACCESS_COOKIE);
    response.cookies.delete(REFRESH_COOKIE);
    return response;
  };

  if (isPage && isLogin && searchParams.has("expired")) return clear(NextResponse.next());

  let hasSession = request.cookies.has(ACCESS_COOKIE);
  let renewed: string | null | undefined;
  const refresh = request.cookies.get(REFRESH_COOKIE)?.value;
  if (!hasSession && refresh) {
    renewed = await renew(refresh);
    if (renewed) {
      request.cookies.set(ACCESS_COOKIE, renewed);
      hasSession = true;
    } else if (renewed === null && isPage) {
      return clear(isLogin ? NextResponse.next() : toLogin());
    } else if (renewed === undefined) {
      return NextResponse.next(); // The page reports the outage; the session may still be good.
    }
  }

  let response: NextResponse;
  if (isPage && hasSession && (isLogin || pathname === "/")) {
    response = NextResponse.redirect(new URL("/dashboard", request.url));
  } else if (isPage && !hasSession && !isLogin) {
    response = toLogin();
  } else {
    response = NextResponse.next({ request: { headers: request.headers } });
  }
  if (renewed) setTokenCookie(response.cookies, ACCESS_COOKIE, renewed);
  return response;
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|ico)$).*)"],
};
