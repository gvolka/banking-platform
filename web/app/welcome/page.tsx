"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { Button, Card, Field, Loading, Logo, Notice, Problem } from "@/components/ui";
import { LogOut } from "@/components/log-out";
import { api, reload, useApi } from "@/lib/api";
import { text, useForm } from "@/lib/form";
import type { Kyc } from "@/lib/types";

/** The identity check every bank has to do before it opens an account. */
export default function WelcomePage() {
  const router = useRouter();
  const kyc = useApi<Kyc>("identity/me/kyc", 5000);
  const status = kyc.data?.kyc_status;

  useEffect(() => {
    // The token says whether the check is done, so get a new one before going in
    if (status === "approved") {
      void api("session/refresh", { method: "POST" }).then(() => router.replace("/"));
    }
  }, [status, router]);

  const { busy, error, general, onSubmit } = useForm(async (form) => {
    const body = Object.fromEntries(
      ["full_name", "date_of_birth", "address"].map((name) => [name, text(form, name)]),
    );
    await api("identity/me/kyc", { body });
    await reload();
  });

  return (
    <main className="mx-auto max-w-lg px-4 py-8 sm:py-14">
      <div className="mb-8 flex items-center justify-between text-pine">
        <Logo />
        <LogOut />
      </div>
      <Card>
        {status === "in_review" ? (
          <>
            <h1 className="mb-3 text-3xl">We&apos;re checking your details</h1>
            <p className="text-muted">
              Someone on our team is having a look. We&apos;ll email you, and this page moves on by
              itself.
            </p>
          </>
        ) : status === "rejected" ? (
          <Notice tone="bad">
            We couldn&apos;t confirm who you are, so we can&apos;t open an account for you.
          </Notice>
        ) : status === "approved" || kyc.isLoading ? (
          <Loading />
        ) : kyc.error && kyc.error.status !== 404 ? (
          <Problem error={kyc.error} />
        ) : (
          <form onSubmit={onSubmit} className="space-y-5">
            <div>
              <h1 className="text-3xl">Who are you?</h1>
              <p className="mt-2 text-muted">
                Banks have to check this by law. Here the check is pretend: made-up details pass,
                and the surname &ldquo;Review&rdquo; sends you to a person.
              </p>
            </div>
            <Problem error={general} />
            <Field
              label="Full name"
              name="full_name"
              autoComplete="name"
              error={error?.field("full_name")}
              required
            />
            <Field
              label="Date of birth"
              name="date_of_birth"
              type="date"
              autoComplete="bday"
              error={error?.field("date_of_birth")}
              required
            />
            <Field
              label="Home address"
              name="address"
              autoComplete="street-address"
              error={error?.field("address")}
              required
            />
            <Button type="submit" busy={busy} className="w-full">
              Check my details
            </Button>
          </form>
        )}
      </Card>
    </main>
  );
}
