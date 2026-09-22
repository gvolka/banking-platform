"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button, Field, Problem } from "@/components/ui";
import { api, forgetAll } from "@/lib/api";
import { text, useForm } from "@/lib/form";

export function SignUpForm() {
  const router = useRouter();
  const { busy, error, general, onSubmit } = useForm(async (form) => {
    const body = { email: text(form, "email"), password: String(form.get("password")) };
    await api("identity/auth/signup", { body });
    await api("session", { body });
    await forgetAll();
    router.replace("/welcome");
  });
  return (
    <form onSubmit={onSubmit} className="space-y-5">
      <h1 className="text-3xl">Open an account</h1>
      <p className="text-muted">
        This is a sandbox. Make up the details, and please don&apos;t use a password you use
        anywhere else.
      </p>
      <Problem error={general} />
      <Field
        label="Email"
        name="email"
        type="email"
        autoComplete="username"
        error={error?.field("email")}
        required
      />
      <Field
        label="Password"
        name="password"
        type="password"
        autoComplete="new-password"
        hint="At least 12 characters. A few random words work well."
        error={error?.field("password")}
        required
      />
      <Button type="submit" busy={busy} className="w-full">
        Continue
      </Button>
      <p className="text-[15px] text-muted">
        Already with us?{" "}
        <Link href="/login" className="font-medium text-pine underline underline-offset-4">
          Log in
        </Link>
      </p>
    </form>
  );
}
