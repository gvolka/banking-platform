"use client";

import { api, reload } from "@/lib/api";
import { text, useForm } from "@/lib/form";
import { Button, Dialog, Field, Problem, Select } from "./ui";

export function NewAccount({ onClose }: { onClose: () => void }) {
  const { busy, error, general, onSubmit } = useForm(async (form) => {
    await api("core/accounts", {
      body: { name: text(form, "name"), currency: text(form, "currency") },
    });
    await reload();
    onClose();
  });
  return (
    <Dialog title="Open an account" onClose={onClose}>
      <form onSubmit={onSubmit} className="space-y-5">
        <Problem error={general} />
        <Field
          label="Name"
          name="name"
          defaultValue="Current account"
          error={error?.field("name")}
          required
        />
        <Select label="Currency" name="currency" error={error?.field("currency")}>
          <option value="GBP">Pounds</option>
          <option value="EUR">Euros</option>
          <option value="USD">US dollars</option>
        </Select>
        <Button type="submit" busy={busy} className="w-full">
          Open account
        </Button>
      </form>
    </Dialog>
  );
}
