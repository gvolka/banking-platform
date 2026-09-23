"use client";

import { type FormEvent, useState } from "react";
import { AccountSelect } from "@/components/account-select";
import { FAILURES } from "@/components/payment-list";
import { StepUp } from "@/components/step-up";
import {
  Button,
  ButtonLink,
  Card,
  Empty,
  Field,
  Loading,
  Notice,
  PageTitle,
  Problem,
  Select,
} from "@/components/ui";
import { ApiError, useApi } from "@/lib/api";
import { money, sortCode, toMinor } from "@/lib/format";
import { usePayment } from "@/lib/payment";
import type { Account, Payee, Payment } from "@/lib/types";

type Draft = {
  source_account_id: string;
  amount_minor: number;
  reference: string;
  payee_id?: string;
  destination_account_id?: string;
};

export default function PayPage() {
  const accounts = useApi<Account[]>("core/accounts");
  const payees = useApi<Payee[]>("payments/payees");
  const payment = usePayment<Payment>("payments/transfers");
  const [sourceId, setSourceId] = useState("");
  const [amountError, setAmountError] = useState("");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [done, setDone] = useState<Payment | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [busy, setBusy] = useState(false);

  if (accounts.error || payees.error) return <Problem error={accounts.error ?? payees.error} />;
  if (!accounts.data || !payees.data) return <Loading />;

  const source = accounts.data.find((account) => account.id === sourceId) ?? accounts.data[0];
  if (!source) {
    return (
      <Card>
        <Empty title="Open an account first">
          <ButtonLink href="/">Go to accounts</ButtonLink>
        </Empty>
      </Card>
    );
  }
  const people = payees.data.filter((payee) => payee.currency === source.currency);
  const mine = accounts.data.filter(
    (account) => account.currency === source.currency && account.id !== source.id,
  );
  const nameOf = (to: Draft) =>
    people.find((payee) => payee.id === to.payee_id)?.name ??
    mine.find((account) => account.id === to.destination_account_id)?.name ??
    "";

  function review(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const amount = toMinor(String(form.get("amount")));
    setAmountError(amount ? "" : "Enter an amount, like 12.50");
    if (!amount) return;
    const [kind, id] = String(form.get("to")).split(":");
    setError(null);
    setDraft({
      source_account_id: source.id,
      amount_minor: amount,
      reference: String(form.get("reference")).trim(),
      ...(kind === "payee" ? { payee_id: id } : { destination_account_id: id }),
    });
  }

  async function send(details: Draft) {
    setBusy(true);
    setError(null);
    try {
      const result = await payment.send(details);
      if (result) setDone(result);
    } catch (problem) {
      if (!(problem instanceof ApiError)) throw problem;
      setError(problem);
      payment.cancel();
    } finally {
      setBusy(false);
    }
  }

  if (done && draft) {
    return (
      <Card className="mx-auto max-w-lg">
        {["failed", "rejected"].includes(done.status) ? (
          <Notice tone="bad">
            Not sent. {FAILURES[done.failure_code] ?? "It didn't go through."}
          </Notice>
        ) : done.status === "in_review" ? (
          <Notice>
            We&apos;re checking this payment before it leaves. The money is set aside, and
            we&apos;ll email you when it&apos;s done.
          </Notice>
        ) : (
          <Notice tone="good">
            {money(done.amount_minor, done.currency)} is on its way to {nameOf(draft)}.
          </Notice>
        )}
        <div className="mt-5 flex flex-wrap gap-3">
          <Button
            onClick={() => {
              setDone(null);
              setDraft(null);
            }}
          >
            Send another
          </Button>
          <ButtonLink href={`/accounts/${source.id}`} look="quiet">
            See the account
          </ButtonLink>
        </div>
      </Card>
    );
  }

  return (
    <div className="mx-auto max-w-lg">
      <PageTitle title={draft ? "Check and send" : "Send money"} />
      <Card>
        {people.length + mine.length === 0 ? (
          <Empty title={`Nobody to pay in ${source.currency} yet`}>
            <p className="mb-5">Add the person first. We check the name matches the account.</p>
            <ButtonLink href="/payees">Add a payee</ButtonLink>
          </Empty>
        ) : null}
        {/* Kept on the page while checking, so going back keeps what was typed */}
        <form
          onSubmit={review}
          className={draft || people.length + mine.length === 0 ? "hidden" : "space-y-5"}
        >
          <AccountSelect
            label="From"
            accounts={accounts.data}
            value={source.id}
            onChange={(event) => setSourceId(event.target.value)}
          />
          <Select label="To" name="to">
            {people.length > 0 && (
              <optgroup label="Payees">
                {people.map((payee) => (
                  <option key={payee.id} value={`payee:${payee.id}`}>
                    {payee.name} ({sortCode(payee.sort_code)} {payee.account_number})
                  </option>
                ))}
              </optgroup>
            )}
            {mine.length > 0 && (
              <optgroup label="My accounts">
                {mine.map((account) => (
                  <option key={account.id} value={`own:${account.id}`}>
                    {account.name}
                  </option>
                ))}
              </optgroup>
            )}
          </Select>
          <Field
            label={`Amount in ${source.currency}`}
            name="amount"
            inputMode="decimal"
            placeholder="0.00"
            autoComplete="off"
            error={amountError}
            required
          />
          <Field
            label="Reference"
            name="reference"
            maxLength={18}
            hint="Optional. Up to 18 characters."
            autoComplete="off"
          />
          <Button type="submit" className="w-full">
            Continue
          </Button>
        </form>
        {draft && (
          <div className="space-y-5">
            <Problem error={error} />
            <p className="font-display text-5xl font-semibold tracking-tight tabular-nums">
              {money(draft.amount_minor, source.currency)}
            </p>
            <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-2">
              <dt className="text-muted">To</dt>
              <dd className="font-medium">{nameOf(draft)}</dd>
              <dt className="text-muted">From</dt>
              <dd className="font-medium">{source.name}</dd>
              {draft.reference && (
                <>
                  <dt className="text-muted">Reference</dt>
                  <dd className="font-medium">{draft.reference}</dd>
                </>
              )}
            </dl>
            <Button busy={busy} className="w-full" onClick={() => void send(draft)}>
              Send {money(draft.amount_minor, source.currency)}
            </Button>
            <Button look="quiet" className="w-full" disabled={busy} onClick={() => setDraft(null)}>
              Change something
            </Button>
          </div>
        )}
      </Card>
      {payment.waiting && draft && (
        <StepUp onConfirmed={() => send(draft)} onClose={payment.cancel} />
      )}
    </div>
  );
}
