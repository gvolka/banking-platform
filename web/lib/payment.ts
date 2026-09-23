"use client";

import { useRef, useState } from "react";
import { ApiError, api, reload } from "./api";

/**
 * Sends a payment that is safe to try again. The same details keep the same key, so pressing the
 * button twice, or trying again after the connection dropped, can never pay twice.
 */
export function usePayment<T>(path: string) {
  const attempt = useRef({ details: "", key: "" });
  const [waiting, setWaiting] = useState<object | null>(null);

  async function send(body: object): Promise<T | null> {
    const details = JSON.stringify(body);
    if (attempt.current.details !== details) {
      attempt.current = { details, key: crypto.randomUUID() };
    }
    try {
      const result = await api<T>(path, { body, key: attempt.current.key });
      attempt.current = { details: "", key: "" };
      setWaiting(null);
      await reload();
      return result;
    } catch (error) {
      if (error instanceof ApiError && error.code === "step_up_needed") {
        setWaiting(body);
        return null;
      }
      // The bank gave a final answer, so the next try is a new payment
      if (error instanceof ApiError && error.status >= 400 && error.status < 500) {
        if (!["still_working", "throttled"].includes(error.code)) {
          attempt.current = { details: "", key: "" };
        }
      }
      throw error;
    }
  }

  return { send, waiting, cancel: () => setWaiting(null) };
}
