"use client";

import Link from "next/link";
import { useState } from "react";
import { Button, Field, Notice, Problem } from "@/components/ui";
import { api } from "@/lib/api";
import { text, useForm } from "@/lib/form";

export default function ForgotPasswordPage() {
  const [sent, setSent] = useState(false);
  const { busy, error, onSubmit } = useForm(async (form) => {
    await api("identity/auth/password/forgot", { body: { email: text(form, "email") } });
    setSent(true);
  });
  return (
    <form onSubmit={onSubmit} className="space-y-5">
      <h1 className="text-3xl">Reset your password</h1>
      <Problem error={error} />
      {sent ? (
        <Notice tone="good">
          If there is an account with that email, a link is on its way to it.
        </Notice>
      ) : (
        <>
          <Field label="Email" name="email" type="email" autoComplete="username" required />
          <Button type="submit" busy={busy} className="w-full">
            Email me a link
          </Button>
        </>
      )}
      <Link href="/login" className="inline-block text-pine underline underline-offset-4">
        Back to log in
      </Link>
    </form>
  );
}
