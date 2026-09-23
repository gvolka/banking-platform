"use client";

import { Plus } from "lucide-react";
import { useState } from "react";
import { AccountSelect } from "@/components/account-select";
import {
  Badge,
  Button,
  Card,
  Dialog,
  Empty,
  Field,
  Loading,
  Notice,
  PageTitle,
  Problem,
  Select,
} from "@/components/ui";
import { ApiError, api, useApi } from "@/lib/api";
import { text, useForm } from "@/lib/form";
import { money, shortDay, toMinor } from "@/lib/format";
import { StepUp } from "@/components/step-up";
import { usePayment } from "@/lib/payment";
import type { Account, Payee, StandingOrder } from "@/lib/types";

export default function StandingOrdersPage() {
  const orders = useApi<StandingOrder[]>("payments/standing-orders");
  const [adding, setAdding] = useState(false);
  const [stopping, setStopping] = useState<StandingOrder | null>(null);
  const active = orders.data?.filter((order) => order.status === "active");
  return (
    <>
      <PageTitle title="Standing orders">
        <Button onClick={() => setAdding(true)}>
          <Plus className="size-4" aria-hidden /> New standing order
        </Button>
      </PageTitle>
      <Card>
        <Problem error={orders.error} />
        {orders.isLoading && <Loading />}
        {active?.length === 0 && (
          <Empty title="Nothing set up">
            Pay rent or fill a savings pot, on the same day every time.
          </Empty>
        )}
        <ul className="divide-y divide-line">
          {active?.map((order) => (
            <li key={order.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3">
              <div className="mr-auto min-w-0">
                <p className="font-medium">{order.payee_name}</p>
                <p className="text-sm text-muted">
                  Next on {shortDay(order.next_date)}
                  {order.reference && ` · ${order.reference}`}
                </p>
              </div>
              <Badge status={order.status}>
                {order.frequency === "weekly" ? "Every week" : "Every month"}
              </Badge>
              <p className="font-medium tabular-nums">
                {money(order.amount_minor, order.currency)}
              </p>
              <Button look="quiet" onClick={() => setStopping(order)}>
                Stop
              </Button>
            </li>
          ))}
        </ul>
      </Card>
      {adding && <NewOrder onClose={() => setAdding(false)} />}
      {stopping && (
        <StopOrder
          order={stopping}
          onClose={() => {
            setStopping(null);
            void orders.mutate();
          }}
        />
      )}
    </>
  );
}

function NewOrder({ onClose }: { onClose: () => void }) {
  const accounts = useApi<Account[]>("core/accounts");
  const payees = useApi<Payee[]>("payments/payees");
  const order = usePayment<StandingOrder>("payments/standing-orders");
  const [sourceId, setSourceId] = useState("");
  const [today] = useState(() => new Date().toLocaleDateString("sv-SE"));
  const { busy, error, general, onSubmit } = useForm(async (form) => {
    const amount = toMinor(text(form, "amount"));
    if (!amount) {
      throw new ApiError(400, "validation_error", "", {
        amount_minor: ["Enter an amount, like 12.50"],
      });
    }
    const made = await order.send({
      source_account_id: text(form, "source"),
      payee_id: text(form, "payee"),
      amount_minor: amount,
      reference: text(form, "reference"),
      frequency: text(form, "frequency"),
      first_date: text(form, "first_date"),
    });
    if (made) onClose();
  });
  const source = accounts.data?.find((account) => account.id === sourceId) ?? accounts.data?.[0];
  const people = payees.data?.filter((payee) => payee.currency === source?.currency) ?? [];

  if (order.waiting) {
    const body = order.waiting;
    return (
      <StepUp
        onClose={order.cancel}
        onConfirmed={async () => {
          if (await order.send(body)) onClose();
        }}
      />
    );
  }
  return (
    <Dialog title="New standing order" onClose={onClose}>
      {!accounts.data || !payees.data ? (
        <Loading />
      ) : people.length === 0 ? (
        <Notice>Add a payee first, then come back to set this up.</Notice>
      ) : (
        <form onSubmit={onSubmit} className="space-y-4">
          <Problem error={general} />
          <AccountSelect
            label="From"
            name="source"
            accounts={accounts.data}
            value={source?.id}
            onChange={(event) => setSourceId(event.target.value)}
          />
          <Select label="To" name="payee">
            {people.map((payee) => (
              <option key={payee.id} value={payee.id}>
                {payee.name}
              </option>
            ))}
          </Select>
          <Field
            label={`Amount in ${source?.currency}`}
            name="amount"
            inputMode="decimal"
            autoComplete="off"
            error={error?.field("amount_minor")}
            required
          />
          <Select label="How often" name="frequency" defaultValue="monthly">
            <option value="weekly">Every week</option>
            <option value="monthly">Every month</option>
          </Select>
          <Field
            label="First payment"
            name="first_date"
            type="date"
            min={today}
            defaultValue={today}
            error={error?.field("first_date")}
            required
          />
          <Field label="Reference" name="reference" maxLength={18} autoComplete="off" />
          <Button type="submit" busy={busy} className="w-full">
            Set it up
          </Button>
        </form>
      )}
    </Dialog>
  );
}

function StopOrder({ order, onClose }: { order: StandingOrder; onClose: () => void }) {
  const { busy, error, onSubmit } = useForm(async () => {
    await api(`payments/standing-orders/${order.id}`, { method: "DELETE" });
    onClose();
  });
  return (
    <Dialog title={`Stop paying ${order.payee_name}?`} onClose={onClose}>
      <form onSubmit={onSubmit} className="space-y-5">
        <Problem error={error} />
        <p className="text-muted">No more payments will leave from this standing order.</p>
        <Button type="submit" look="danger" busy={busy} className="w-full">
          Stop it
        </Button>
      </form>
    </Dialog>
  );
}
