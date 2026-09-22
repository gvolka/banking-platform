import "server-only";
import { cookies, headers } from "next/headers";
import { ACCESS_COOKIE, MFA_COOKIE, REFRESH_COOKIE } from "./cookies";

/*
 * The browser never sees a token. They live in cookies that scripts can't read, and this server
 * adds them to each request on the way to the API.
 */

const GATEWAY = process.env.GATEWAY_URL ?? "http://localhost:8080";
const SECURE = process.env.COOKIE_SECURE !== "false";
const DAY = 24 * 60 * 60;

type Tokens = { access: string; refresh: string };

const options = { httpOnly: true, secure: SECURE, sameSite: "strict", path: "/" } as const;

export async function saveTokens(tokens: { access: string; refresh?: string }) {
  const jar = await cookies();
  jar.set(ACCESS_COOKIE, tokens.access, { ...options, maxAge: DAY });
  if (tokens.refresh) jar.set(REFRESH_COOKIE, tokens.refresh, { ...options, maxAge: 30 * DAY });
  jar.delete(MFA_COOKIE);
}

export async function saveMfaToken(token: string) {
  (await cookies()).set(MFA_COOKIE, token, { ...options, maxAge: 5 * 60 });
}

export async function mfaToken() {
  return (await cookies()).get(MFA_COOKIE)?.value;
}

export async function refreshToken() {
  return (await cookies()).get(REFRESH_COOKIE)?.value;
}

export async function clearSession() {
  const jar = await cookies();
  for (const name of [ACCESS_COOKIE, REFRESH_COOKIE, MFA_COOKIE]) jar.delete(name);
}

/** Calls a service through the gateway, passing on who the visitor is for its rate limits. */
export async function callApi(service: string, path: string, init: RequestInit = {}) {
  const incoming = await headers();
  const outgoing = new Headers(init.headers);
  const visitor = incoming.get("x-forwarded-for");
  if (visitor) outgoing.set("x-forwarded-for", visitor);
  return fetch(`${GATEWAY}/api/${service}/v1/${path}`, {
    ...init,
    headers: outgoing,
    cache: "no-store",
    redirect: "manual",
  });
}

export function postJson(service: string, path: string, body: unknown) {
  return callApi(service, path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

/*
 * A refresh token works once, and using it twice looks like theft and logs the customer out
 * everywhere. A page sends several requests at the same moment, so they share one refresh, and
 * the answer is kept for a minute for requests that left with the old cookie.
 */
const refreshes = new Map<string, Promise<Tokens | null>>();

export async function refreshSession(): Promise<string | null> {
  const old = await refreshToken();
  if (!old) return null;
  let refresh = refreshes.get(old);
  if (!refresh) {
    refresh = postJson("identity", "auth/refresh", { refresh: old }).then(async (response) => {
      if (response.ok) return (await response.json()) as Tokens;
      if (response.status === 401) return null;
      throw new Error(`refresh answered ${response.status}`);
    });
    refreshes.set(old, refresh);
    const forget = () => refreshes.delete(old);
    refresh.then(() => setTimeout(forget, 60_000).unref(), forget);
  }
  const tokens = await refresh;
  if (tokens) await saveTokens(tokens);
  else await clearSession();
  return tokens?.access ?? null;
}

/** An access token that is good for at least another few seconds, or null when logged out. */
export async function accessToken(): Promise<string | null> {
  const token = (await cookies()).get(ACCESS_COOKIE)?.value;
  return token && expiresAt(token) > Date.now() + 10_000 ? token : refreshSession();
}

function expiresAt(token: string) {
  try {
    const claims = JSON.parse(Buffer.from(token.split(".")[1], "base64url").toString());
    return Number(claims.exp) * 1000;
  } catch {
    return 0;
  }
}

/** Browsers say where a request came from. Other sites don't get to use the session. */
export async function fromOurPages() {
  const incoming = await headers();
  const origin = incoming.get("origin");
  return origin !== null && new URL(origin).host === incoming.get("host");
}

export function problem(status: number, code: string, message: string) {
  return Response.json({ error: { code, message, details: {} } }, { status });
}

export const notFromHere = () =>
  problem(403, "wrong_origin", "This request came from another site.");
