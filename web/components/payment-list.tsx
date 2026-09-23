"use client";

import { money, shortDay, words } from "@/lib/format";
import type { Payment } from "@/lib/types";
import { Badge } from "./ui";

export const STATUS: Record<string, string> = {
  created: "Sending",
  risk_check: "Sending",
  hold_placed: "Sending",
  in_review: "Being checked",
  posted: "Sent",
  failed: "Not sent",
  rejected: "Not sent",
  reversed: "Returned",
};

export const FAILURES: Record<string, string> = {
  insufficient_funds: "There wasn't enough money in the account.",
  daily_limit_reached: "It would have gone over your daily limit.",
  account_not_active: "One of the accounts is frozen.",
  rejected: "Our team didn't approve it.",
};

export function PaymentList({ payments }: { payments: Payment[] }) {
  return (
    <ul className="divide-y divide-line">
      {payments.map((payment) => (
        <li key={payment.id} className="flex items-center justify-between gap-4 py-3">
          <div className="min-w-0">
            <p className="truncate font-medium">{payment.description || words(payment.kind)}</p>
            <p className="text-sm text-muted">
              {shortDay(payment.created_at)}
              {payment.failure_code &&
                ` · ${FAILURES[payment.failure_code] ?? "It didn't go through."}`}
            </p>
          </div>
          <div className="shrink-0 text-right">
            <p className="font-medium tabular-nums">
              {money(payment.amount_minor, payment.currency)}
            </p>
            <Badge status={payment.status}>{STATUS[payment.status] ?? words(payment.status)}</Badge>
          </div>
        </li>
      ))}
    </ul>
  );
}
