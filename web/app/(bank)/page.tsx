"use client";

import { ChevronRight, Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { NewAccount } from "@/components/new-account";
import { PaymentList } from "@/components/payment-list";
import {
  Badge,
  Button,
  ButtonLink,
  Card,
  Empty,
  Loading,
  PageTitle,
  Problem,
} from "@/components/ui";
import { useApi } from "@/lib/api";
import { money, sortCode } from "@/lib/format";
import type { Account, Kyc, Page, Payment } from "@/lib/types";

export default function HomePage() {
  const accounts = useApi<Account[]>("core/accounts", 15_000);
  const payments = useApi<Page<Payment>>("payments/payments", 15_000);
  const kyc = useApi<Kyc>("identity/me/kyc");
  const [opening, setOpening] = useState(false);
  const firstName = kyc.data?.full_name.split(" ")[0];

  return (
    <>
      <PageTitle title={firstName ? `Hello, ${firstName}` : "Accounts"}>
        <Button look="quiet" onClick={() => setOpening(true)}>
          <Plus className="size-4" aria-hidden /> New account
        </Button>
      </PageTitle>
      <Problem error={accounts.error} />
      {accounts.isLoading && <Loading />}
      {accounts.data?.length === 0 && (
        <Card>
          <Empty title="You don't have an account yet">
            <p className="mb-5">Open one, and top it up with a test card.</p>
            <Button onClick={() => setOpening(true)}>Open an account</Button>
          </Empty>
        </Card>
      )}
      <ul className="grid gap-4 md:grid-cols-2">
        {accounts.data?.map((account, index) => (
          <li key={account.id} className={index === 0 ? "md:col-span-2" : ""}>
            <AccountTile account={account} big={index === 0} />
          </li>
        ))}
      </ul>
      {accounts.data && accounts.data.length > 0 && (
        <div className="mt-4 flex flex-wrap gap-3">
          <ButtonLink href="/pay">Send money</ButtonLink>
          <ButtonLink href="/top-up" look="quiet">
            Top up
          </ButtonLink>
        </div>
      )}
      {payments.data && payments.data.results.length > 0 && (
        <Card className="mt-8">
          <h2 className="mb-2 text-xl">Latest payments</h2>
          <PaymentList payments={payments.data.results.slice(0, 6)} />
        </Card>
      )}
      {opening && <NewAccount onClose={() => setOpening(false)} />}
    </>
  );
}

function AccountTile({ account, big }: { account: Account; big: boolean }) {
  const held = account.ledger_balance - account.available_balance;
  return (
    <Link
      href={`/accounts/${account.id}`}
      className={`group flex h-full items-end justify-between gap-4 rounded-2xl p-5 sm:p-6 ${
        big ? "bg-pine text-white hover:bg-pine-dark" : "bg-white ring-1 ring-line hover:ring-pine"
      }`}
    >
      <span className="min-w-0">
        <span className="flex items-center gap-2 font-medium">
          {account.name}
          {account.status !== "active" && <Badge status={account.status}>Frozen</Badge>}
        </span>
        <span
          className={`mt-2 block font-display font-semibold tracking-tight tabular-nums ${big ? "text-5xl" : "text-3xl"}`}
        >
          {money(account.available_balance, account.currency)}
        </span>
        <span className={`mt-2 block text-sm tabular-nums ${big ? "text-white/75" : "text-muted"}`}>
          {sortCode(account.sort_code)} · {account.account_number}
          {held > 0 && ` · ${money(held, account.currency)} on hold`}
        </span>
      </span>
      <ChevronRight
        className="size-6 shrink-0 transition group-hover:translate-x-0.5"
        aria-hidden
      />
    </Link>
  );
}
