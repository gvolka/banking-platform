"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button, Field, Notice, Problem } from "@/components/ui";
import { api, forgetAll } from "@/lib/api";
import { text, useForm } from "@/lib/form";
import type { User } from "@/lib/types";

export function LoginForm({ notice }: { notice?: string }) {
  const router = useRouter();
  const [needsCode, setNeedsCode] = useState(false);

  async function enter() {
    await forgetAll();
    const me = await api<User>("identity/me");
    router.replace(me.role === "admin" ? "/admin" : "/");
  }

  const login = useForm(async (form) => {
    const body = { email: text(form, "email"), password: String(form.get("password")) };
    const { mfa_required } = await api<{ mfa_required: boolean }>("session", { body });
    if (mfa_required) setNeedsCode(true);
    else await enter();
  });
  const mfa = useForm(async (form) => {
    await api("session/mfa", { body: { code: text(form, "code") } });
    await enter();
  });

  if (needsCode) {
    return (
      <form onSubmit={mfa.onSubmit} className="space-y-5" key="code">
        <h1 className="text-3xl">Enter your code</h1>
        <Problem error={mfa.error} />
        <Field
          label="Code"
          name="code"
          autoComplete="one-time-code"
          inputMode="numeric"
          hint="Six digits from your authenticator app, or a backup code"
          required
          autoFocus
        />
        <Button type="submit" busy={mfa.busy} className="w-full">
          Continue
        </Button>
        <Button look="quiet" className="w-full" onClick={() => setNeedsCode(false)}>
          Back
        </Button>
      </form>
    );
  }
  return (
    <form onSubmit={login.onSubmit} className="space-y-5" key="password">
      <h1 className="text-3xl">Log in</h1>
      {notice && !login.error && <Notice>{notice}</Notice>}
      <Problem error={login.general} />
      <Field
        label="Email"
        name="email"
        type="email"
        autoComplete="username"
        error={login.error?.field("email")}
        required
      />
      <Field
        label="Password"
        name="password"
        type="password"
        autoComplete="current-password"
        required
      />
      <Button type="submit" busy={login.busy} className="w-full">
        Log in
      </Button>
      <p className="flex justify-between text-[15px]">
        <Link href="/signup" className="font-medium text-pine underline underline-offset-4">
          Open an account
        </Link>
        <Link href="/forgot-password" className="text-muted underline underline-offset-4">
          Forgot password?
        </Link>
      </p>
    </form>
  );
}
