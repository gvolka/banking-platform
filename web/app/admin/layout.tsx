"use client";

import { BookCheck, ReceiptText, ScrollText, Users } from "lucide-react";
import { useRouter } from "next/navigation";
import { type ReactNode, useEffect } from "react";
import { Shell } from "@/components/shell";
import { Loading, Problem } from "@/components/ui";
import { useApi } from "@/lib/api";
import type { User } from "@/lib/types";

const ITEMS = [
  { href: "/admin", label: "Payments", Icon: ReceiptText },
  { href: "/admin/customers", label: "Customers", Icon: Users },
  { href: "/admin/books", label: "The books", Icon: BookCheck },
  { href: "/admin/audit", label: "Audit log", Icon: ScrollText },
];

export default function AdminLayout({ children }: { children: ReactNode }) {
  const router = useRouter();
  const me = useApi<User>("identity/me");
  const role = me.data?.role;
  useEffect(() => {
    if (role === "customer") router.replace("/");
  }, [role, router]);
  return (
    <Shell items={ITEMS} label="Staff">
      <Problem error={me.error} />
      {role === "admin" ? children : !me.error && <Loading />}
    </Shell>
  );
}
