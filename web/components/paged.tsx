"use client";

import type { ReactNode } from "react";
import { usePages } from "@/lib/api";
import { Button, Empty, Loading, Problem } from "./ui";

/** A list that loads one page at a time, newest first. */
export function Paged<T>({
  path,
  empty,
  children,
}: {
  path: string;
  empty: string;
  children: (rows: T[]) => ReactNode;
}) {
  const pages = usePages<T>(path);
  const { rows } = pages;
  if (pages.error) return <Problem error={pages.error} />;
  if (pages.isLoading) return <Loading />;
  if (rows.length === 0) return <Empty title={empty} />;
  return (
    <>
      <div className="overflow-x-auto">{children(rows)}</div>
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
    </>
  );
}

export function Table({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <table className="w-full text-left text-[15px]">
      <thead className="border-b border-line text-sm text-muted">
        <tr>
          {head.map((title) => (
            <th key={title} scope="col" className="py-2 pr-4 font-normal whitespace-nowrap">
              {title}
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="divide-y divide-line [&_td]:py-3 [&_td]:pr-4 [&_td]:align-top">
        {children}
      </tbody>
    </table>
  );
}
