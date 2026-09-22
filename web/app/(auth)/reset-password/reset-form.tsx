"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { Button, Field, Notice, Problem } from "@/components/ui";
import { api } from "@/lib/api";
import { useForm } from "@/lib/form";

export function ResetForm({ uid, token }: { uid: string; token: string }) {
  const router = useRouter();
  // The link works once, but there's still no reason to leave it in the history
  useEffect(() => window.history.replaceState(null, "", "/reset-password"), []);

  const { busy, error, general, onSubmit } = useForm(async (form) => {
    await api("identity/auth/password/reset", {
      body: { uid, token, new_password: String(form.get("password")) },
    });
    router.replace("/login?reset=1");
  });
  if (!uid || !token) {
    return <Notice tone="bad">This link is not complete. Ask for a new one.</Notice>;
  }
  return (
    <form onSubmit={onSubmit} className="space-y-5">
      <h1 className="text-3xl">Choose a new password</h1>
      <Problem error={general} />
      <Field
        label="New password"
        name="password"
        type="password"
        autoComplete="new-password"
        hint="At least 12 characters"
        error={error?.field("new_password")}
        required
      />
      <Button type="submit" busy={busy} className="w-full">
        Save password
      </Button>
    </form>
  );
}
