import type { Metadata } from "next";
import { ResetForm } from "./reset-form";

export const metadata: Metadata = { title: "Choose a new password" };

export default async function ResetPasswordPage({ searchParams }: PageProps<"/reset-password">) {
  const { uid, token } = await searchParams;
  return <ResetForm uid={String(uid ?? "")} token={String(token ?? "")} />;
}
