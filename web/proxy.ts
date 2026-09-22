import { type NextRequest, NextResponse } from "next/server";
import { REFRESH_COOKIE } from "@/lib/server/cookies";

const PUBLIC = ["/login", "/signup", "/forgot-password", "/reset-password"];

/** Sends people without a session to the login page and sets a strict security policy. */
export function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  if (!PUBLIC.includes(pathname) && !request.cookies.has(REFRESH_COOKIE)) {
    // Only decides which page to show. The services check the token on every request.
    const login = request.nextUrl.clone();
    login.pathname = "/login";
    login.search = "";
    return NextResponse.redirect(login);
  }

  const nonce = btoa(crypto.randomUUID());
  const dev = process.env.NODE_ENV === "development";
  const policy = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${dev ? " 'unsafe-eval'" : ""}`,
    `style-src 'self' ${dev ? "'unsafe-inline'" : `'nonce-${nonce}'`}`,
    "img-src 'self' data:",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");

  const headers = new Headers(request.headers);
  headers.set("Content-Security-Policy", policy);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", policy);
  return response;
}

export const config = { matcher: ["/((?!bff|_next/static|_next/image|icon.svg|healthz).*)"] };
