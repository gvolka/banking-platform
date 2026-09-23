"use client";

import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import {
  Button,
  Card,
  Dialog,
  Empty,
  Field,
  Loading,
  Notice,
  PageTitle,
  Problem,
} from "@/components/ui";
import { ApiError, api, useApi } from "@/lib/api";
import { useForm } from "@/lib/form";
import { sortCode } from "@/lib/format";
import type { Payee } from "@/lib/types";

export default function PayeesPage() {
  const payees = useApi<Payee[]>("payments/payees");
  const [adding, setAdding] = useState(false);
  const [removing, setRemoving] = useState<Payee | null>(null);
  return (
    <>
      <PageTitle title="Payees">
        <Button onClick={() => setAdding(true)}>
          <Plus className="size-4" aria-hidden /> Add a payee
        </Button>
      </PageTitle>
      <Card>
        <Problem error={payees.error} />
        {payees.isLoading && <Loading />}
        {payees.data?.length === 0 && (
          <Empty title="No payees yet">Add someone, and you can send them money.</Empty>
        )}
        <ul className="divide-y divide-line">
          {payees.data?.map((payee) => (
            <li key={payee.id} className="flex items-center justify-between gap-4 py-3">
              <div className="min-w-0">
                <p className="font-medium">{payee.name}</p>
                <p className="text-sm text-muted tabular-nums">
                  {sortCode(payee.sort_code)} · {payee.account_number} · {payee.currency}
                </p>
                {payee.name_check !== "match" && (
                  <p className="text-sm text-bad">The name didn&apos;t match this account.</p>
                )}
              </div>
              <button
                type="button"
                aria-label={`Remove ${payee.name}`}
                onClick={() => setRemoving(payee)}
                className="grid size-11 shrink-0 place-items-center rounded-full text-muted hover:bg-mist hover:text-bad"
              >
                <Trash2 className="size-5" aria-hidden />
              </button>
            </li>
          ))}
        </ul>
      </Card>
      {adding && (
        <AddPayee
          onClose={() => {
            setAdding(false);
            void payees.mutate();
          }}
        />
      )}
      {removing && (
        <RemovePayee
          payee={removing}
          onClose={() => {
            setRemoving(null);
            void payees.mutate();
          }}
        />
      )}
    </>
  );
}

type Details = { name: string; sort_code: string; account_number: string };

/** Adding someone checks the name against the account, like UK banks do. */
function AddPayee({ onClose }: { onClose: () => void }) {
  const [details, setDetails] = useState<Details>({ name: "", sort_code: "", account_number: "" });
  const [mismatch, setMismatch] = useState<ApiError | null>(null);

  const { busy, error, general, onSubmit, setError } = useForm(async () => {
    try {
      await api("payments/payees", {
        body: {
          name: details.name.trim(),
          sort_code: details.sort_code.replace(/\D/g, ""),
          account_number: details.account_number.replace(/\D/g, ""),
          accept_mismatch: mismatch !== null,
        },
      });
      onClose();
    } catch (problem) {
      if (!(problem instanceof ApiError) || problem.code !== "name_mismatch") throw problem;
      setMismatch(problem);
    }
  });
  function change(changes: Partial<Details>) {
    setDetails({ ...details, ...changes });
    // Saying yes to one mismatch doesn't count for other details
    setMismatch(null);
    setError(null);
  }
  const input = (name: keyof Details) => ({
    name,
    value: details[name],
    error: error?.field(name),
    required: true,
    autoComplete: "off",
    onChange: (event: { target: { value: string } }) => change({ [name]: event.target.value }),
  });
  const suggested = String(mismatch?.details.suggested_name ?? "");

  return (
    <Dialog title="Add a payee" onClose={onClose}>
      <form onSubmit={onSubmit} className="space-y-5">
        {mismatch ? (
          <Notice tone="bad">
            {suggested ? (
              <>
                The name on this account is <strong>{suggested}</strong>.
              </>
            ) : mismatch?.details.name_check === "unavailable" ? (
              "We couldn't check the name on this account."
            ) : (
              "The name on this account is different."
            )}{" "}
            Make sure you know who you&apos;re paying. If it&apos;s a scam, we may not be able to
            get your money back.
          </Notice>
        ) : (
          <Problem error={general} />
        )}
        <Field label="Full name" {...input("name")} />
        <Field
          label="Sort code"
          inputMode="numeric"
          placeholder="00-00-00"
          {...input("sort_code")}
        />
        <Field label="Account number" inputMode="numeric" {...input("account_number")} />
        {suggested && (
          <Button className="w-full" onClick={() => change({ name: suggested })}>
            Use {suggested}
          </Button>
        )}
        <Button type="submit" look={mismatch ? "quiet" : "primary"} busy={busy} className="w-full">
          {mismatch ? "Add anyway" : "Check and add"}
        </Button>
      </form>
    </Dialog>
  );
}

function RemovePayee({ payee, onClose }: { payee: Payee; onClose: () => void }) {
  const { busy, error, onSubmit } = useForm(async () => {
    await api(`payments/payees/${payee.id}`, { method: "DELETE" });
    onClose();
  });
  return (
    <Dialog title={`Remove ${payee.name}?`} onClose={onClose}>
      <form onSubmit={onSubmit} className="space-y-5">
        <Problem error={error} />
        <p className="text-muted">Payments you already sent stay in your history.</p>
        <Button type="submit" look="danger" busy={busy} className="w-full">
          Remove
        </Button>
      </form>
    </Dialog>
  );
}
