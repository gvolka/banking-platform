"use client";

import { Download, Search } from "lucide-react";
import { useParams } from "next/navigation";
import { Fragment, useDeferredValue, useState } from "react";
import { Badge, Button, Card, Empty, Loading, Notice, Problem, Select } from "@/components/ui";
import { useApi, usePages } from "@/lib/api";
import { day, money, sortCode, time } from "@/lib/format";
import type { Account, Transaction } from "@/lib/types";

export default function AccountPage() {
  const { id } = useParams<{ id: string }>();
  const account = useApi<Account>(`core/accounts/${id}`, 15_000);
  if (account.error) return <Problem error={account.error} />;
  if (!account.data) return <Loading />;
  const { name, currency, available_balance, ledger_balance, status } = account.data;

  return (
    <>
      <header className="mb-6">
        <h1 className="flex items-center gap-3 text-xl">
          {name} {status !== "active" && <Badge status={status}>Frozen</Badge>}
        </h1>
        <p className="mt-1 font-display text-5xl font-semibold tracking-tight tabular-nums">
          {money(available_balance, currency)}
        </p>
        <p className="mt-2 text-muted tabular-nums">
          Sort code {sortCode(account.data.sort_code)} · Account {account.data.account_number}
          {ledger_balance !== available_balance &&
            ` · ${money(ledger_balance - available_balance, currency)} on hold`}
        </p>
      </header>
      {status !== "active" && (
        <div className="mb-6">
          <Notice>
            We&apos;ve frozen this account while we check something. Your money is safe.
          </Notice>
        </div>
      )}
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_16rem]">
        <Transactions id={id} />
        <Statements id={id} />
      </div>
    </>
  );
}

function Transactions({ id }: { id: string }) {
  const [search, setSearch] = useState("");
  const [direction, setDirection] = useState("");
  const q = useDeferredValue(search);

  const params = new URLSearchParams();
  if (q) params.set("q", q);
  if (direction) params.set("direction", direction);
  const pages = usePages<Transaction>(`core/accounts/${id}/transactions?${params}`);
  const { rows } = pages;

  return (
    <Card>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <h2 className="mr-auto text-xl">Transactions</h2>
        <label className="relative w-full sm:w-56">
          <span className="sr-only">Search transactions</span>
          <Search className="absolute top-3.5 left-3 size-4 text-muted" aria-hidden />
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search"
            className="min-h-11 w-full rounded-xl border border-line pr-3 pl-9 text-base"
          />
        </label>
        <div role="group" aria-label="Show" className="flex rounded-xl bg-mist p-1 text-sm">
          {[
            ["", "All"],
            ["in", "In"],
            ["out", "Out"],
          ].map(([value, label]) => (
            <button
              key={value}
              type="button"
              aria-pressed={direction === value}
              onClick={() => setDirection(value)}
              className="min-h-9 rounded-lg px-3 aria-pressed:bg-white aria-pressed:font-medium aria-pressed:shadow-sm"
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      <Problem error={pages.error} />
      {pages.isLoading && <Loading />}
      {pages.data && rows.length === 0 && (
        <Empty title={q || direction ? "Nothing matches" : "Nothing here yet"}>
          {q || direction ? "Try fewer words." : "Money in and out will show up here."}
        </Empty>
      )}
      <ul>
        {rows.map((row, index) => {
          const date = day(row.created_at);
          const isNewDay = index === 0 || day(rows[index - 1].created_at) !== date;
          return (
            <Fragment key={row.id}>
              {isNewDay && <li className="pt-4 pb-1 text-sm text-muted">{date}</li>}
              <li className="flex items-baseline justify-between gap-4 border-b border-line py-3">
                <span className="min-w-0">
                  <span className="block font-medium break-words">{row.description}</span>
                  <span className="text-sm text-muted">{time(row.created_at)}</span>
                </span>
                <span
                  className={`shrink-0 font-medium tabular-nums ${row.amount_minor > 0 ? "text-pine" : ""}`}
                >
                  {money(row.amount_minor, row.currency, true)}
                </span>
              </li>
            </Fragment>
          );
        })}
      </ul>
      {pages.hasMore && (
        <Button
          look="quiet"
          className="mt-4 w-full"
          busy={pages.isValidating}
          onClick={pages.showMore}
        >
          Show more
        </Button>
      )}
    </Card>
  );
}

function Statements({ id }: { id: string }) {
  const [months] = useState(lastTwelveMonths);
  const [month, setMonth] = useState(months[0].value);
  const link =
    "flex min-h-11 items-center gap-2 font-medium text-pine underline-offset-4 hover:underline";
  return (
    <Card>
      <h2 className="mb-3 text-xl">Statements</h2>
      <Select label="Month" value={month} onChange={(event) => setMonth(event.target.value)}>
        {months.map(({ value, label }) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </Select>
      <div className="mt-3">
        {["pdf", "csv"].map((format) => (
          <a
            key={format}
            className={link}
            href={`/bff/core/accounts/${id}/statements/${month}.${format}`}
            download
          >
            <Download className="size-4" aria-hidden /> Download {format.toUpperCase()}
          </a>
        ))}
      </div>
    </Card>
  );
}

function lastTwelveMonths() {
  const now = new Date();
  return Array.from({ length: 12 }, (_, back) => {
    const first = new Date(Date.UTC(now.getFullYear(), now.getMonth() - back, 1));
    return {
      value: first.toISOString().slice(0, 7),
      label: first.toLocaleDateString("en-GB", { month: "long", year: "numeric", timeZone: "UTC" }),
    };
  });
}
