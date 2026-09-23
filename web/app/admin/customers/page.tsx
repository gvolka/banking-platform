"use client";

import Link from "next/link";
import { useDeferredValue, useState } from "react";
import { Paged, Table } from "@/components/paged";
import { Badge, Card, Field, PageTitle, Select } from "@/components/ui";
import { shortDay, words } from "@/lib/format";
import type { Customer } from "@/lib/types";

export default function CustomersPage() {
  const [email, setEmail] = useState("");
  const [status, setStatus] = useState("");
  const search = useDeferredValue(email);
  const query = new URLSearchParams();
  if (search) query.set("email", search);
  if (status) query.set("kyc_status", status);
  return (
    <>
      <PageTitle title="Customers" />
      <Card>
        <div className="mb-4 grid gap-4 sm:grid-cols-2">
          <Field
            label="Email"
            type="search"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
          <Select
            label="Identity check"
            value={status}
            onChange={(event) => setStatus(event.target.value)}
          >
            <option value="">All</option>
            <option value="in_review">Waiting for review</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
          </Select>
        </div>
        <Paged<Customer> path={`identity/admin/customers?${query}`} empty="Nobody matches">
          {(rows) => (
            <Table head={["Email", "Identity check", "Risk", "Joined"]}>
              {rows.map((customer) => (
                <tr key={customer.id}>
                  <td>
                    <Link
                      href={`/admin/customers/${customer.id}`}
                      className="font-medium text-pine underline underline-offset-4"
                    >
                      {customer.email}
                    </Link>
                  </td>
                  <td>
                    <Badge status={customer.kyc_status ?? "pending"}>
                      {words(customer.kyc_status ?? "not started")}
                    </Badge>
                  </td>
                  <td>{words(customer.risk_rating ?? "")}</td>
                  <td className="whitespace-nowrap">{shortDay(customer.created_at)}</td>
                </tr>
              ))}
            </Table>
          )}
        </Paged>
      </Card>
    </>
  );
}
