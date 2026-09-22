import { fromOurPages, notFromHere, problem, refreshSession } from "@/lib/server/session";

/** Gets a new token on purpose, for example to pick up a finished identity check. */
export async function POST() {
  if (!(await fromOurPages())) return notFromHere();
  return (await refreshSession())
    ? new Response(null, { status: 204 })
    : problem(401, "session_expired", "Log in again.");
}
