export const ACCESS_COOKIE = "access_token";
export const REFRESH_COOKIE = "refresh_token";

type CookieWriter = {
  set(
    name: string,
    value: string,
    options: {
      httpOnly: boolean;
      sameSite: "lax";
      secure: boolean;
      path: string;
      maxAge: number;
    },
  ): unknown;
};

/** Store a JWT in a cookie that disappears shortly before the token itself expires. */
export function setTokenCookie(store: CookieWriter, name: string, token: string) {
  const { exp } = JSON.parse(Buffer.from(token.split(".")[1], "base64url").toString()) as {
    exp: number;
  };
  store.set(name, token, {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production" && process.env.COOKIE_SECURE !== "false",
    path: "/",
    maxAge: Math.max(0, exp - Math.floor(Date.now() / 1000) - 30),
  });
}
