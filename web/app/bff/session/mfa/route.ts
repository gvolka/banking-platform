import {
  fromOurPages,
  mfaToken,
  notFromHere,
  postJson,
  problem,
  saveTokens,
} from "@/lib/server/session";

/** The second step of logging in: a code from the authenticator app. */
export async function POST(request: Request) {
  if (!(await fromOurPages())) return notFromHere();
  const token = await mfaToken();
  if (!token) return problem(401, "session_expired", "That took too long. Log in again.");
  const { code } = await request.json();
  const response = await postJson("identity", "auth/login/mfa", { mfa_token: token, code });
  const body = await response.json();
  if (!response.ok) return Response.json(body, { status: response.status });
  await saveTokens(body);
  return new Response(null, { status: 204 });
}
