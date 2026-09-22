import type { Metadata } from "next";
import { LoginForm } from "./login-form";

export const metadata: Metadata = { title: "Log in" };

export default async function LoginPage({ searchParams }: PageProps<"/login">) {
  const { expired, reset } = await searchParams;
  return (
    <LoginForm
      notice={
        expired
          ? "You were logged out. Log in to carry on."
          : reset
            ? "Your password is changed. Log in with the new one."
            : undefined
      }
    />
  );
}
