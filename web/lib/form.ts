"use client";

import { type FormEvent, useState } from "react";
import { ApiError } from "./api";

/** Runs a form's request, and keeps track of whether it is busy and what went wrong. */
export function useForm(send: (form: FormData) => Promise<void>) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  async function run(form: FormData) {
    setBusy(true);
    setError(null);
    try {
      await send(form);
    } catch (problem) {
      if (!(problem instanceof ApiError)) throw problem;
      setError(problem);
    } finally {
      setBusy(false);
    }
  }

  return {
    busy,
    error,
    setError,
    // A problem with a field is shown next to it, and only the rest at the top
    general: error?.code === "validation_error" && hasFields(error) ? null : error,
    onSubmit: (event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      void run(new FormData(event.currentTarget));
    },
  };
}

const hasFields = (error: ApiError) =>
  Object.keys(error.details).some((name) => name !== "non_field_errors");

export const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
