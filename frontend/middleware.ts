import { NextResponse, type NextRequest } from "next/server";
import { ACCESS_COOKIE, REFRESH_COOKIE, accessCookieOptions, isTokenExpired, refreshCookieOptions } from "./lib/cookies";

const API_URL = (process.env.API_URL ?? "http://localhost:8000").replace(/\/$/, "");

// Keeps dashboard sessions alive: swaps an expired access token for a fresh one
// before the page renders, so server components always see a valid token.
export async function middleware(req: NextRequest) {
  // Website deployed before the backend: there's no app to show yet.
  if (!process.env.API_URL) return NextResponse.redirect(new URL("/login", req.url));
  const access = req.cookies.get(ACCESS_COOKIE)?.value;
  if (!isTokenExpired(access)) return NextResponse.next();

  const refresh = req.cookies.get(REFRESH_COOKIE)?.value;
  if (!refresh) return toLogin(req);

  let tokens: { access: string; refresh?: string };
  try {
    const res = await fetch(`${API_URL}/api/auth/refresh/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh }),
      cache: "no-store",
    });
    // Only a rejected token means "log in again"; a server hiccup (e.g. mid-deploy) shouldn't log people out.
    if (res.status === 400 || res.status === 401) return toLogin(req);
    if (!res.ok) return NextResponse.next();
    tokens = await res.json();
  } catch {
    // API unreachable: let the page render and show its own error rather than logging the user out.
    return NextResponse.next();
  }

  // Make the new tokens visible to this request's server components…
  req.cookies.set(ACCESS_COOKIE, tokens.access);
  if (tokens.refresh) req.cookies.set(REFRESH_COOKIE, tokens.refresh);
  const res = NextResponse.next({ request: { headers: req.headers } });
  // …and to the browser for subsequent requests.
  res.cookies.set(ACCESS_COOKIE, tokens.access, accessCookieOptions);
  if (tokens.refresh) res.cookies.set(REFRESH_COOKIE, tokens.refresh, refreshCookieOptions);
  return res;
}

function toLogin(req: NextRequest) {
  const res = NextResponse.redirect(new URL("/login", req.url));
  res.cookies.delete(ACCESS_COOKIE);
  res.cookies.delete(REFRESH_COOKIE);
  return res;
}

// Owner dashboard routes. Add new dashboard sections here.
export const config = { matcher: ["/schedule/:path*", "/availability/:path*", "/staff/:path*", "/settings/:path*", "/demand/:path*", "/print/:path*"] };
