import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { ApiError, getMe, type AuthTokens, type User } from "./api";
import { ACCESS_COOKIE, REFRESH_COOKIE, accessCookieOptions, refreshCookieOptions } from "./cookies";

/** Call from server actions only (cookies can't be set during render). */
export function setSession(tokens: AuthTokens) {
  cookies().set(ACCESS_COOKIE, tokens.access, accessCookieOptions);
  cookies().set(REFRESH_COOKIE, tokens.refresh, refreshCookieOptions);
}

export function clearSession() {
  cookies().delete(ACCESS_COOKIE);
  cookies().delete(REFRESH_COOKIE);
}

/** The logged-in owner/manager, or a redirect to /login. */
export async function requireUser(): Promise<User & { business: NonNullable<User["business"]> }> {
  let me: User;
  try {
    me = await getMe();
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) redirect("/login");
    throw e;
  }
  if (!me.business) redirect("/login");
  return me as User & { business: NonNullable<User["business"]> };
}
