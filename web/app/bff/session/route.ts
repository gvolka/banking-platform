import {
  accessToken,
  callApi,
  clearSession,
  fromOurPages,
  notFromHere,
  postJson,
  refreshToken,
  saveMfaToken,
  saveTokens,
} from "@/lib/server/session";

/** Log in. The tokens go into cookies, and the page only learns whether a code is needed. */
export async function POST(request: Request) {
  if (!(await fromOurPages())) return notFromHere();
  const response = await postJson("identity", "auth/login", await request.json());
  const body = await response.json();
  if (!response.ok) return Response.json(body, { status: response.status });
  if (body.mfa_required) await saveMfaToken(body.mfa_token);
  else await saveTokens(body);
  return Response.json({ mfa_required: body.mfa_required });
}

/** Log out. */
export async function DELETE() {
  if (!(await fromOurPages())) return notFromHere();
  const access = await accessToken().catch(() => null);
  const refresh = await refreshToken();
  await clearSession();
  if (refresh) {
    await callApi("identity", "auth/logout", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${access}` },
      body: JSON.stringify({ refresh }),
    }).catch(() => null);
  }
  return new Response(null, { status: 204 });
}
