// Shared by middleware (edge) and server code — keep this file dependency-free.
export const ACCESS_COOKIE = "sb_access";
export const REFRESH_COOKIE = "sb_refresh";

const base = {
  httpOnly: true,
  secure: process.env.NODE_ENV === "production",
  sameSite: "lax" as const,
  path: "/",
};

// Mirror Django's SIMPLE_JWT lifetimes.
export const accessCookieOptions = { ...base, maxAge: 60 * 30 };
export const refreshCookieOptions = { ...base, maxAge: 60 * 60 * 24 * 14 };

/** True if the JWT is missing, malformed, or expires within `skewSeconds`. Does not verify the signature — Django does that. */
export function isTokenExpired(token: string | undefined, skewSeconds = 15): boolean {
  if (!token) return true;
  const payload = token.split(".")[1];
  if (!payload) return true;
  try {
    const json = atob(payload.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(payload.length / 4) * 4, "="));
    const exp: unknown = JSON.parse(json).exp;
    return typeof exp !== "number" || exp * 1000 < Date.now() + skewSeconds * 1000;
  } catch {
    return true;
  }
}
