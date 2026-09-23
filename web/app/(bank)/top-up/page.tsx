"use client";

import { type FormEvent, useEffect, useState } from "react";
import { AccountSelect } from "@/components/account-select";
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
import { ApiError, reload, useApi } from "@/lib/api";
import { toMinor } from "@/lib/format";
import { usePayment } from "@/lib/payment";
import type { Account, TopUp } from "@/lib/types";

export default function TopUpPage() {
  const accounts = useApi<Account[]>("core/accounts");
  const topups = usePayment<TopUp>("payments/topups");
  const [started, setStarted] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  // The card company tells the bank when it's paid, so keep asking until then
  const topup = useApi<TopUp>(started && `payments/topups/${started}`, done ? 0 : 1000);
  const [error, setError] = useState<ApiError | null>(null);
  const [amountError, setAmountError] = useState("");
  const [busy, setBusy] = useState(false);
  const status = started ? (topup.data?.status ?? "pending") : null;

  if (!done && status && status !== "pending") setDone(true);
  useEffect(() => {
    if (done) void reload();
  }, [done]);

  async function start(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const amount = toMinor(String(form.get("amount")));
    if (!amount || amount < 100 || amount > 200_000) {
      setAmountError("Enter an amount from £1 to £2,000");
      return;
    }
    setAmountError("");
    setBusy(true);
    setError(null);
    try {
      const made = await topups.send({
        account_id: form.get("account"),
        amount_minor: amount,
        card: form.get("card"),
      });
      if (made) {
        setDone(false);
        setStarted(made.id);
      }
    } catch (problem) {
      if (!(problem instanceof ApiError)) throw problem;
      setError(problem);
    } finally {
      setBusy(false);
    }
  }

  const pounds = accounts.data?.filter((account) => account.currency === "GBP");
  return (
    <div className="mx-auto max-w-lg">
      <PageTitle title="Top up" />
      <Card>
        <Problem error={accounts.error ?? error ?? topup.error} />
        {accounts.isLoading && <Loading />}
        {pounds?.length === 0 && (
          <Empty title="Open an account in pounds first">
            <ButtonLink href="/">Go to accounts</ButtonLink>
          </Empty>
        )}
        {status === "pending" && <Notice>Waiting for the card company.</Notice>}
        {status === "succeeded" && <Notice tone="good">Done. The money is in your account.</Notice>}
        {status === "failed" && (
          <Notice tone="bad">The card was declined, so nothing was taken.</Notice>
        )}
        {status && status !== "pending" && (
          <div className="mt-5 flex flex-wrap gap-3">
            <Button onClick={() => setStarted(null)}>Top up again</Button>
            <ButtonLink href="/" look="quiet">
              See my accounts
            </ButtonLink>
          </div>
        )}
        {!started && pounds && pounds.length > 0 && (
          <form onSubmit={start} className="space-y-5">
            <AccountSelect label="Into" name="account" accounts={pounds} />
            <Field
              label="Amount in GBP"
              name="amount"
              inputMode="decimal"
              placeholder="0.00"
              autoComplete="off"
              error={amountError}
              required
            />
            <Select label="Card" name="card" hint="Test cards. No real money is taken.">
              <option value="works">Visa ending 4242, works</option>
              <option value="declined">Visa ending 0002, gets declined</option>
            </Select>
            <Button type="submit" busy={busy} className="w-full">
              Top up
            </Button>
          </form>
        )}
      </Card>
    </div>
  );
}
