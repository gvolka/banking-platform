"use client";

import { Badge, Button, Card, Empty, Loading, Notice, PageTitle, Problem } from "@/components/ui";
import { Table } from "@/components/paged";
import { api, useApi } from "@/lib/api";
import { useForm } from "@/lib/form";
import { dateTime } from "@/lib/format";
import type { Reconciliation } from "@/lib/types";

export default function BooksPage() {
  const runs = useApi<Reconciliation[]>("core/admin/reconciliation");
  const check = useForm(async () => {
    await api("core/admin/reconciliation", { method: "POST" });
    await runs.mutate();
  });
  const latest = runs.data?.[0];
  return (
    <>
      <PageTitle title="The books">
        <form onSubmit={check.onSubmit}>
          <Button type="submit" busy={check.busy}>
            Check them now
          </Button>
        </form>
      </PageTitle>
      <div className="space-y-5">
        <Problem error={runs.error ?? check.error} />
        {runs.isLoading && <Loading />}
        {latest && (
          <Notice tone={latest.ok ? "good" : "bad"}>
            {latest.ok
              ? `Everything adds up across ${latest.postings_checked.toLocaleString("en-GB")} entries.`
              : `${latest.problems.length} problems found. Stop payments and look into it now.`}
          </Notice>
        )}
        {latest && !latest.ok && (
          <pre className="overflow-x-auto rounded-xl bg-white p-4 text-sm ring-1 ring-line">
            {JSON.stringify(latest.problems, null, 2)}
          </pre>
        )}
        <Card>
          <p className="mb-3 max-w-prose text-muted">
            Every night this adds up all the entries again from the start, and compares the answer
            with the balances customers see.
          </p>
          {runs.data?.length === 0 && <Empty title="Not checked yet" />}
          {runs.data && runs.data.length > 0 && (
            <Table head={["When", "Entries", "Result"]}>
              {runs.data.map((run) => (
                <tr key={run.id}>
                  <td className="whitespace-nowrap">{dateTime(run.ran_at)}</td>
                  <td className="tabular-nums">{run.postings_checked.toLocaleString("en-GB")}</td>
                  <td>
                    <Badge status={run.ok ? "ok" : "failed"}>
                      {run.ok ? "Balanced" : "Problems"}
                    </Badge>
                  </td>
                </tr>
              ))}
            </Table>
          )}
        </Card>
      </div>
    </>
  );
}
