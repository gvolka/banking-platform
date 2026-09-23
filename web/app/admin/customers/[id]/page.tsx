"use client";

import { useParams } from "next/navigation";
import { useState } from "react";
import { AdminPayments } from "@/components/admin-payments";
import { type AdminAction, ReasonDialog } from "@/components/reason-dialog";
import { Badge, Button, Card, Empty, Loading, PageTitle, Problem } from "@/components/ui";
import { useApi } from "@/lib/api";
import { dateTime, money, shortDay, sortCode, words } from "@/lib/format";
import type { Account, CustomerDetail } from "@/lib/types";

export default function CustomerPage() {
  const { id } = useParams<{ id: string }>();
  const customer = useApi<CustomerDetail>(`identity/admin/customers/${id}`);
  const accounts = useApi<Account[]>(`core/admin/accounts?customer_id=${id}`);
  const [action, setAction] = useState<AdminAction | null>(null);

  if (customer.error) return <Problem error={customer.error} />;
  if (!customer.data) return <Loading />;
  const { data } = customer;
  const review = (verb: "approve" | "reject") => `identity/admin/customers/${id}/${verb}`;

  return (
    <>
      <PageTitle title={data.full_name || data.email}>
        {data.kyc_status === "in_review" && (
          <div className="flex gap-3">
            <Button
              onClick={() =>
                setAction({
                  title: "Approve this customer?",
                  explain: "They can open accounts and move money right away.",
                  path: review("approve"),
                  label: "Approve",
                })
              }
            >
              Approve
            </Button>
            <Button
              look="quiet"
              onClick={() =>
                setAction({
                  title: "Reject this customer?",
                  explain: "They won't be able to open an account.",
                  path: review("reject"),
                  label: "Reject",
                  danger: true,
                })
              }
            >
              Reject
            </Button>
          </div>
        )}
      </PageTitle>
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 flex items-center gap-3 text-xl">
            Identity
            <Badge status={data.kyc_status ?? "pending"}>
              {words(data.kyc_status ?? "not started")}
            </Badge>
          </h2>
          <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-2 text-[15px]">
            <dt className="text-muted">Email</dt>
            <dd className="break-words">{data.email}</dd>
            <dt className="text-muted">Born</dt>
            <dd>{data.date_of_birth ? shortDay(data.date_of_birth) : "Not given"}</dd>
            <dt className="text-muted">Address</dt>
            <dd>{data.address || "Not given"}</dd>
            <dt className="text-muted">Risk</dt>
            <dd>{words(data.risk_rating ?? "not rated")}</dd>
          </dl>
          <ul className="mt-4 space-y-1 border-t border-line pt-4 text-sm text-muted">
            {data.checks.map((check) => (
              <li key={check.provider_reference + check.created_at}>
                {dateTime(check.created_at)}: {words(check.outcome)}
                {check.reasons.length > 0 && ` (${check.reasons.map(words).join(", ")})`}
              </li>
            ))}
          </ul>
        </Card>
        <Card>
          <h2 className="mb-1 text-xl">Accounts</h2>
          <Problem error={accounts.error} />
          {accounts.data?.length === 0 && <Empty title="No accounts" />}
          <ul className="divide-y divide-line">
            {accounts.data?.map((account) => {
              const frozen = account.status === "frozen";
              return (
                <li key={account.id} className="flex items-center justify-between gap-4 py-3">
                  <div className="min-w-0">
                    <p className="flex items-center gap-2 font-medium">
                      {account.name} {frozen && <Badge status="frozen">Frozen</Badge>}
                    </p>
                    <p className="text-sm text-muted tabular-nums">
                      {sortCode(account.sort_code)} {account.account_number} ·{" "}
                      {money(account.ledger_balance, account.currency)}
                    </p>
                  </div>
                  <Button
                    look="quiet"
                    onClick={() =>
                      setAction({
                        title: `${frozen ? "Unfreeze" : "Freeze"} ${account.name}?`,
                        explain: frozen
                          ? "Money can move in and out again."
                          : "No money can move in or out until someone unfreezes it.",
                        path: `core/admin/accounts/${account.id}/${frozen ? "unfreeze" : "freeze"}`,
                        label: frozen ? "Unfreeze" : "Freeze",
                        danger: !frozen,
                      })
                    }
                  >
                    {frozen ? "Unfreeze" : "Freeze"}
                  </Button>
                </li>
              );
            })}
          </ul>
        </Card>
        <Card className="lg:col-span-2">
          <h2 className="mb-2 text-xl">Payments</h2>
          <AdminPayments query={`customer_id=${id}`} />
        </Card>
      </div>
      {action && <ReasonDialog action={action} onClose={() => setAction(null)} />}
    </>
  );
}
