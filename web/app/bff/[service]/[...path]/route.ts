import {
  accessToken,
  callApi,
  clearSession,
  fromOurPages,
  notFromHere,
  problem,
  saveTokens,
} from "@/lib/server/session";

const SERVICES = ["identity", "core", "payments"];
// These answer with tokens, or take one. The session routes call them instead.
const HIDDEN = /^(auth\/(login|login\/mfa|refresh|logout)|webhooks\/.*)$/;
// These answer with a new access token, which stays on the server
const GIVES_TOKEN = ["auth/step-up", "me/mfa/confirm"];
const PUBLIC = /^auth\/(signup|password\/(forgot|reset))$/;

type Context = RouteContext<"/bff/[service]/[...path]">;

async function forward(request: Request, { params }: Context) {
  const { service, path: segments } = await params;
  const path = segments.join("/");
  if (
    !SERVICES.includes(service) ||
    HIDDEN.test(path) ||
    segments.some((segment) => !/^[\w-][\w.-]*$/.test(segment))
  ) {
    return problem(404, "not_found", "Not found.");
  }
  if (request.method !== "GET" && !(await fromOurPages())) return notFromHere();

  const headers = new Headers();
  for (const name of ["content-type", "idempotency-key"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  let loggedIn = false;
  if (!PUBLIC.test(path)) {
    let token;
    try {
      token = await accessToken();
    } catch {
      return problem(503, "try_again_later", "We can't reach your bank right now. Try again soon.");
    }
    if (!token) return problem(401, "session_expired", "Log in again.");
    headers.set("authorization", `Bearer ${token}`);
    loggedIn = true;
  }

  const body = request.method === "GET" ? undefined : await request.arrayBuffer();
  const response = await callApi(service, path + new URL(request.url).search, {
    method: request.method,
    headers,
    body: body?.byteLength ? body : undefined,
  }).catch(() => null);
  if (!response) {
    return problem(503, "try_again_later", "We can't reach your bank right now. Try again soon.");
  }

  if (response.ok && GIVES_TOKEN.includes(path)) {
    const { access, ...rest } = await response.json();
    await saveTokens({ access });
    return Response.json(rest);
  }
  if (response.status === 401 && loggedIn && (await isSessionOver(response.clone()))) {
    await clearSession();
  }

  const answer = new Headers({ "Cache-Control": "no-store" });
  for (const name of ["content-type", "content-disposition", "retry-after", "x-request-id"]) {
    const value = response.headers.get(name);
    if (value) answer.set(name, value);
  }
  return new Response(response.body, { status: response.status, headers: answer });
}

/** A wrong password on the settings page is also a 401, but doesn't end the session. */
async function isSessionOver(response: Response) {
  const body = await response.json().catch(() => null);
  return !["login_failed", "wrong_code"].includes(body?.error?.code);
}

export { forward as DELETE, forward as GET, forward as POST };
