"use client";

import { api, useApi } from "@/lib/api";
import { text, useForm } from "@/lib/form";
import type { User } from "@/lib/types";
import { Button, ButtonLink, Dialog, Field, Problem } from "./ui";

/** Asks for a fresh code before a large payment leaves. */
export function StepUp({
  onConfirmed,
  onClose,
}: {
  onConfirmed: () => Promise<void>;
  onClose: () => void;
}) {
  const me = useApi<User>("identity/me");
  const { busy, error, onSubmit } = useForm(async (form) => {
    await api("identity/auth/step-up", { body: { code: text(form, "code") } });
    await onConfirmed();
  });
  if (me.data && !me.data.mfa_enabled) {
    return (
      <Dialog title="Turn on two-step login first" onClose={onClose}>
        <p className="mb-5 text-muted">
          Payments of £500 or more need a code from an authenticator app. It takes a minute to set
          up.
        </p>
        <ButtonLink href="/settings" className="w-full">
          Set it up
        </ButtonLink>
      </Dialog>
    );
  }
  return (
    <Dialog title="Confirm it's you" onClose={onClose}>
      <form onSubmit={onSubmit} className="space-y-5">
        <Problem error={error} />
        <Field
          label="Code from your authenticator app"
          name="code"
          autoComplete="one-time-code"
          inputMode="numeric"
          hint="We ask for this on payments of £500 or more"
          required
          autoFocus
        />
        <Button type="submit" busy={busy} className="w-full">
          Confirm and send
        </Button>
      </form>
    </Dialog>
  );
}
