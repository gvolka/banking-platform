"use client";

import Link from "next/link";
import { useState } from "react";
import { dateTime, money, words } from "@/lib/format";
import type { AdminPayment } from "@/lib/types";
import { Paged, Table } from "./paged";
import { type AdminAction, ReasonDialog } from "./reason-dialog";
import { Badge, Button } from "./ui";

const actionsFor = (payment: AdminPayment): AdminAction[] => {
  const path = (verb: string) => `payments/admin/payments/${payment.id}/${verb}`;
  const amount = money(payment.amount_minor, payment.currency);
  if (payment.status === "in_review") {
    return [
      {
        title: `Approve ${amount}?`,
        explain: "The money leaves right away.",
        path: path("approve"),
        label: "Approve",
      },
      {
        title: `Reject ${amount}?`,
        explain: "The hold goes away and the customer gets the money back.",
        path: path("reject"),
        label: "Reject",
        danger: true,
      },
    ];
  }
  if (payment.status === "posted") {
    return [
      {
        title: `Reverse ${amount}?`,
        explain: "This adds a new entry that undoes the old one. Nothing is deleted.",
        path: path("reverse"),
        label: "Reverse",
        danger: true,
      },
    ];
  }
  return [];
};

export function AdminPayments({ query, showCustomer }: { query: string; showCustomer?: boolean }) {
  const [action, setAction] = useState<AdminAction | null>(null);
  return (
    <>
      <Paged<AdminPayment> path={`payments/admin/payments?${query}`} empty="No payments here">
        {(rows) => (
          <Table head={["When", "Payment", "Amount", "Status", "What to do"]}>
            {rows.map((payment) => (
              <tr key={payment.id}>
                <td className="whitespace-nowrap">{dateTime(payment.created_at)}</td>
                <td>
                  <p>{payment.description || words(payment.kind)}</p>
                  {showCustomer && (
                    <Link
                      href={`/admin/customers/${payment.customer_id}`}
                      className="text-sm text-pine underline underline-offset-4"
                    >
                      See the customer
                    </Link>
                  )}
                  <details className="text-sm text-muted">
                    <summary className="py-1">History</summary>
                    <ol className="space-y-1">
                      {payment.events.map((event) => (
                        <li key={event.to_status}>
                          {words(event.to_status)}, {dateTime(event.at)}
                          {event.reason && `: ${event.reason}`}
                        </li>
                      ))}
                    </ol>
                  </details>
                </td>
                <td className="font-medium tabular-nums">
                  {money(payment.amount_minor, payment.currency)}
                </td>
                <td>
                  <Badge status={payment.status}>{words(payment.status)}</Badge>
                </td>
                <td>
                  <div className="flex gap-2">
                    {actionsFor(payment).map((item) => (
                      <Button key={item.label} look="quiet" onClick={() => setAction(item)}>
                        {item.label}
                      </Button>
                    ))}
                  </div>
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Paged>
      {action && <ReasonDialog action={action} onClose={() => setAction(null)} />}
    </>
  );
}
