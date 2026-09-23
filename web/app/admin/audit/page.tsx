"use client";

import { useState } from "react";
import { Paged, Table } from "@/components/paged";
import { Card, PageTitle, Select } from "@/components/ui";
import { dateTime, words } from "@/lib/format";
import type { AuditEntry } from "@/lib/types";

export default function AuditPage() {
  const [service, setService] = useState("identity");
  return (
    <>
      <PageTitle title="Audit log">
        <div className="w-56">
          <Select
            label="About"
            value={service}
            onChange={(event) => setService(event.target.value)}
          >
            <option value="identity">Customers</option>
            <option value="core">Accounts</option>
            <option value="payments">Payments</option>
          </Select>
        </div>
      </PageTitle>
      <Card>
        <p className="mb-3 max-w-prose text-muted">
          Everything staff look at or change. Nobody can edit or delete it, not even us.
        </p>
        <Paged<AuditEntry> key={service} path={`${service}/admin/audit`} empty="Nothing yet">
          {(rows) => (
            <Table head={["When", "What", "Why", "Who", "Where from"]}>
              {rows.map((entry) => (
                <tr key={entry.id}>
                  <td className="whitespace-nowrap">{dateTime(entry.at)}</td>
                  <td>
                    {words(entry.action.replaceAll(".", " "))}
                    <span className="block font-mono text-[13px] text-muted">
                      {entry.target_id.slice(0, 8)}
                    </span>
                  </td>
                  <td>{entry.reason}</td>
                  <td className="font-mono text-[13px]">{entry.actor_id.slice(0, 8)}</td>
                  <td className="font-mono text-[13px]">{entry.ip_address}</td>
                </tr>
              ))}
            </Table>
          )}
        </Paged>
      </Card>
    </>
  );
}
