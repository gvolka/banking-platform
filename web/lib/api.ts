"use client";

import { useEffect } from "react";
import useSWR, { mutate } from "swr";
import useSWRInfinite from "swr/infinite";
import type { Page } from "./types";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: Record<string, unknown> = {},
  ) {
    super(message);
  }

  /** The first thing wrong with one field of a form. */
  field(name: string) {
    const problems = this.details[name];
    return Array.isArray(problems) ? String(problems[0]) : undefined;
  }
}

type Options = { method?: "GET" | "POST" | "DELETE"; body?: unknown; key?: string };

export async function api<T = unknown>(path: string, options: Options = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (options.key) headers["Idempotency-Key"] = options.key;
  let response;
  try {
    response = await fetch(`/bff/${path}`, {
      method: options.method ?? (options.body === undefined ? "GET" : "POST"),
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    throw new ApiError(0, "offline", "You seem to be offline. Check your connection.");
  }
  if (response.ok) return response.status === 204 ? (undefined as T) : readBody<T>(response);

  const body = await response.json().catch(() => null);
  const error = body?.error ?? {};
  // A wrong password or code is also a 401, but the session is fine
  const over = response.status === 401 && !["login_failed", "wrong_code"].includes(error.code);
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- drops what this tab remembers
  if (over && window.location.pathname !== "/login") window.location.assign("/login?expired=1");
  throw new ApiError(
    response.status,
    error.code ?? "unknown",
    error.message ?? "Something went wrong on our side. Try again.",
    error.details,
  );
}

async function readBody<T>(response: Response) {
  const text = await response.text();
  return (text ? JSON.parse(text) : undefined) as T;
}

export function useApi<T>(path: string | null, refreshInterval = 0) {
  return useSWR<T, ApiError>(path, (url: string) => api<T>(url), {
    refreshInterval,
    shouldRetryOnError: (error: ApiError) => error.status === 0 || error.status >= 500,
  });
}

/** A list that comes one page at a time. */
export function usePages<T>(path: string) {
  const pages = useSWRInfinite<Page<T>, ApiError>(
    (index, previous) => {
      if (!index) return path;
      const cursor = previous?.next && new URL(previous.next).searchParams.get("cursor");
      if (!cursor) return null;
      return `${path}${path.includes("?") ? "&" : "?"}cursor=${encodeURIComponent(cursor)}`;
    },
    (url: string) => api<Page<T>>(url),
    { keepPreviousData: true },
  );
  const again = pages.mutate;
  useEffect(() => {
    lists.add(again);
    return () => void lists.delete(again);
  }, [again]);
  return {
    ...pages,
    rows: pages.data?.flatMap((page) => page.results) ?? [],
    hasMore: Boolean(pages.data?.at(-1)?.next),
    showMore: () => void pages.setSize(pages.size + 1),
  };
}

// SWR leaves paged lists out when it loads everything again, so keep track of them here
const lists = new Set<() => Promise<unknown>>();

/** Loads everything on the page again, after something changed the balances. */
export const reload = () => Promise.all([mutate(() => true), ...[...lists].map((load) => load())]);

/** Forgets everything, so the next person to log in here never sees it. */
export const forgetAll = () => mutate(() => true, undefined, { revalidate: false });
