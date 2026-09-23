"use client";

import { useState } from "react";
import { AdminPayments } from "@/components/admin-payments";
import { Card, PageTitle, Select } from "@/components/ui";

export default function AdminPaymentsPage() {
  const [status, setStatus] = useState("");
  return (
    <>
      <PageTitle title="Payments">
        <div className="w-56">
          <Select label="Show" value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">All payments</option>
            <option value="in_review">Waiting for review</option>
            <option value="posted">Posted</option>
            <option value="failed">Failed</option>
            <option value="rejected">Rejected</option>
            <option value="reversed">Reversed</option>
          </Select>
        </div>
      </PageTitle>
      <Card>
        <AdminPayments query={status && `status=${status}`} showCustomer />
      </Card>
    </>
  );
}
