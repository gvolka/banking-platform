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
} from "@/components/ui";
import { ApiError, api, useApi } from "@/lib/api";
import { money, toMinor } from "@/lib/format";
import { usePayment } from "@/lib/payment";
import type { Account, Payment, Quote } from "@/lib/types";

export default function ExchangePage() {
  const accounts = useApi<Account[]>("core/accounts");
  const exchange = usePayment<Payment>("payments/fx/exchanges");
  const [sellId, setSellId] = useState("");
  const [quote, setQuote] = useState<Quote | null>(null);
  const [done, setDone] = useState<Quote | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [amountError, setAmountError] = useState("");
  const [busy, setBusy] = useState(false);

  async function attempt(work: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (problem) {
      if (!(problem instanceof ApiError)) throw problem;
      setError(problem);
      setQuote(null);
    } finally {
      setBusy(false);
    }
  }

  function getQuote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const amount = toMinor(String(form.get("amount")));
    setAmountError(amount ? "" : "Enter an amount, like 12.50");
    if (!amount) return;
    void attempt(async () => {
      const body = {
        sell_account_id: form.get("sell"),
        buy_account_id: form.get("buy"),
        sell_minor: amount,
      };
      setQuote(await api<Quote>("payments/fx/quotes", { body }));
    });
  }

  if (accounts.error) return <Problem error={accounts.error} />;
  if (!accounts.data) return <Loading />;
  const sell = accounts.data.find((account) => account.id === sellId) ?? accounts.data[0];
  const others = accounts.data.filter((account) => account.currency !== sell?.currency);

  return (
    <div className="mx-auto max-w-lg">
      <PageTitle title="Exchange" />
      <Card>
        {done ? (
          <div className="space-y-5">
            <Notice tone="good">
              You exchanged {money(done.sell_minor, done.sell_currency)} for{" "}
              {money(done.buy_minor, done.buy_currency)}.
            </Notice>
            <Button onClick={() => setDone(null)}>Exchange more</Button>
          </div>
        ) : others.length === 0 ? (
          <Empty title="You need two currencies">
            <p className="mb-5">Open an account in another currency, then come back.</p>
            <ButtonLink href="/">Go to accounts</ButtonLink>
          </Empty>
        ) : (
          <>
            <Problem error={error} />
            <form onSubmit={getQuote} className={quote ? "hidden" : "mt-1 space-y-5"}>
              <AccountSelect
                label="Sell from"
                name="sell"
                accounts={accounts.data}
                value={sell.id}
                onChange={(event) => setSellId(event.target.value)}
              />
              <AccountSelect label="Buy into" name="buy" accounts={others} />
              <Field
                label={`Amount in ${sell.currency}`}
                name="amount"
                inputMode="decimal"
                placeholder="0.00"
                autoComplete="off"
                error={amountError}
                required
              />
              <Button type="submit" busy={busy} className="w-full">
                Get a rate
              </Button>
            </form>
            {quote && (
              <Offer
                key={quote.id}
                quote={quote}
                busy={busy}
                onBack={() => setQuote(null)}
                onAccept={() =>
                  void attempt(async () => {
                    const payment = await exchange.send({ quote_id: quote.id });
                    if (payment) setDone(quote);
                    setQuote(null);
                  })
                }
              />
            )}
          </>
        )}
      </Card>
    </div>
  );
}

/** A rate is only good for a short while, and says so. */
function Offer({
  quote,
  busy,
  onAccept,
  onBack,
}: {
  quote: Quote;
  busy: boolean;
  onAccept: () => void;
  onBack: () => void;
}) {
  const [left, setLeft] = useState(() => secondsUntil(quote.expires_at));
  useEffect(() => {
    const timer = setInterval(() => setLeft(secondsUntil(quote.expires_at)), 500);
    return () => clearInterval(timer);
  }, [quote.expires_at]);
  return (
    <div className="space-y-5">
      <div>
        <p className="text-muted">
          You sell {money(quote.sell_minor, quote.sell_currency)} and get
        </p>
        <p className="font-display text-5xl font-semibold tracking-tight tabular-nums">
          {money(quote.buy_minor, quote.buy_currency)}
        </p>
        <p className="mt-2 text-muted tabular-nums">
          1 {quote.sell_currency} = {Number(quote.rate)} {quote.buy_currency}
        </p>
      </div>
      {left > 0 ? (
        <Button busy={busy} className="w-full" onClick={onAccept}>
          Exchange now ({left} s)
        </Button>
      ) : (
        <Notice>This rate has run out. Get a new one.</Notice>
      )}
      <Button look="quiet" className="w-full" disabled={busy} onClick={onBack}>
        {left > 0 ? "Change something" : "Get a new rate"}
      </Button>
    </div>
  );
}

const secondsUntil = (iso: string) =>
  Math.max(0, Math.ceil((new Date(iso).getTime() - Date.now()) / 1000));
