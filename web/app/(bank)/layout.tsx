"use client";

import {
  ArrowLeftRight,
  CalendarClock,
  CreditCard,
  Home,
  Send,
  ShieldCheck,
  Users,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { type ReactNode, useEffect } from "react";
import { Shell } from "@/components/shell";
import { Loading, Problem } from "@/components/ui";
import { useApi } from "@/lib/api";
import type { Kyc, User } from "@/lib/types";

const ITEMS = [
  { href: "/", label: "Accounts", Icon: Home },
  { href: "/pay", label: "Send money", Icon: Send },
  { href: "/payees", label: "Payees", Icon: Users },
  { href: "/standing-orders", label: "Standing orders", Icon: CalendarClock },
  { href: "/top-up", label: "Top up", Icon: CreditCard },
  { href: "/exchange", label: "Exchange", Icon: ArrowLeftRight },
  { href: "/settings", label: "Security", Icon: ShieldCheck },
];

export default function BankLayout({ children }: { children: ReactNode }) {
  const router = useRouter();
  const me = useApi<User>("identity/me");
  const isCustomer = me.data?.role === "customer";
  const kyc = useApi<Kyc>(isCustomer ? "identity/me/kyc" : null);
  const goTo =
    me.data?.role === "admin"
      ? "/admin"
      : kyc.error?.status === 404 || (kyc.data && kyc.data.kyc_status !== "approved")
        ? "/welcome"
        : null;

  useEffect(() => {
    if (goTo) router.replace(goTo);
  }, [goTo, router]);

  return (
    <Shell items={ITEMS}>
      {kyc.data?.kyc_status === "approved" ? (
        children
      ) : (
        <>
          <Problem error={me.error ?? (kyc.error?.status === 404 ? null : kyc.error)} />
          {!me.error && <Loading />}
        </>
      )}
    </Shell>
  );
}
