"use client";

import type { ComponentProps } from "react";
import { money } from "@/lib/format";
import type { Account } from "@/lib/types";
import { Select } from "./ui";

export function AccountSelect({
  accounts,
  ...props
}: Omit<ComponentProps<typeof Select>, "children"> & { accounts: Account[] }) {
  return (
    <Select {...props}>
      {accounts.map((account) => (
        <option key={account.id} value={account.id}>
          {account.name} ({money(account.available_balance, account.currency)})
        </option>
      ))}
    </Select>
  );
}
