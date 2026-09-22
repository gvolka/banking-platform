"use client";

import { AlertCircle, CheckCircle2, Info, Loader2, X } from "lucide-react";
import Link from "next/link";
import { type ComponentProps, type ReactNode, useEffect, useId, useRef } from "react";
import type { ApiError } from "@/lib/api";

const LOOKS = {
  primary: "bg-pine text-white hover:bg-pine-dark",
  quiet: "bg-white text-ink ring-1 ring-inset ring-line hover:bg-mist",
  danger: "bg-bad text-white hover:brightness-90",
  sun: "bg-sun text-ink hover:brightness-95",
};
const BUTTON =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl px-5 text-[15px] font-medium transition disabled:opacity-60";

type Look = { look?: keyof typeof LOOKS };

export function Button({
  look = "primary",
  busy = false,
  className = "",
  children,
  ...props
}: ComponentProps<"button"> & Look & { busy?: boolean }) {
  return (
    <button
      type="button"
      {...props}
      disabled={busy || props.disabled}
      className={`${BUTTON} ${LOOKS[look]} ${className}`}
    >
      {busy && <Loader2 className="size-4 animate-spin" aria-hidden />}
      {children}
    </button>
  );
}

export function ButtonLink({
  look = "primary",
  className = "",
  ...props
}: ComponentProps<typeof Link> & Look) {
  return <Link {...props} className={`${BUTTON} ${LOOKS[look]} ${className}`} />;
}

const INPUT =
  "min-h-11 w-full rounded-xl border bg-white px-3.5 text-base outline-offset-0 placeholder:text-muted/60";

type FieldProps = { label: string; hint?: string; error?: string };

export function Field({ label, hint, error, ...props }: ComponentProps<"input"> & FieldProps) {
  const id = useId();
  return (
    <Labelled id={id} {...{ label, hint, error }}>
      <input
        id={id}
        aria-invalid={Boolean(error)}
        aria-describedby={hint || error ? `${id}-note` : undefined}
        {...props}
        className={`${INPUT} ${error ? "border-bad" : "border-line"}`}
      />
    </Labelled>
  );
}

export function Select({ label, hint, error, ...props }: ComponentProps<"select"> & FieldProps) {
  const id = useId();
  return (
    <Labelled id={id} {...{ label, hint, error }}>
      <select
        id={id}
        aria-describedby={hint || error ? `${id}-note` : undefined}
        {...props}
        className={`${INPUT} ${error ? "border-bad" : "border-line"}`}
      />
    </Labelled>
  );
}

function Labelled({
  id,
  label,
  hint,
  error,
  children,
}: FieldProps & { id: string; children: ReactNode }) {
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium">
        {label}
      </label>
      {children}
      {(error || hint) && (
        <p id={`${id}-note`} className={`mt-1.5 text-sm ${error ? "text-bad" : "text-muted"}`}>
          {error || hint}
        </p>
      )}
    </div>
  );
}

export function Card({ className = "", ...props }: ComponentProps<"section">) {
  return (
    <section
      {...props}
      className={`min-w-0 rounded-2xl bg-white p-5 ring-1 ring-line sm:p-6 ${className}`}
    />
  );
}

export function PageTitle({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-center justify-between gap-3">
      <h1 className="text-3xl">{title}</h1>
      {children}
    </header>
  );
}

const NOTICES = {
  bad: { box: "bg-bad-soft text-bad", Icon: AlertCircle },
  good: { box: "bg-mist text-pine", Icon: CheckCircle2 },
  info: { box: "bg-warn-soft text-ink", Icon: Info },
};

export function Notice({
  tone = "info",
  children,
}: {
  tone?: keyof typeof NOTICES;
  children: ReactNode;
}) {
  const { box, Icon } = NOTICES[tone];
  return (
    <div
      role={tone === "bad" ? "alert" : "status"}
      className={`flex gap-3 rounded-xl p-3.5 text-[15px] ${box}`}
    >
      <Icon className="mt-0.5 size-5 shrink-0" aria-hidden />
      <div className="min-w-0">{children}</div>
    </div>
  );
}

export function Problem({ error }: { error?: ApiError | null }) {
  return error ? <Notice tone="bad">{error.message}</Notice> : null;
}

const BADGES: Record<string, string> = {
  bad: "bg-bad-soft text-bad",
  warn: "bg-warn-soft text-ink",
  good: "bg-mist text-pine",
};
const TONES: Record<string, string> = {
  failed: "bad",
  rejected: "bad",
  frozen: "bad",
  reversed: "warn",
  in_review: "warn",
  pending: "warn",
  cancelled: "warn",
};

export function Badge({ status, children }: { status: string; children: ReactNode }) {
  return (
    <span
      className={`inline-block rounded-full px-2.5 py-0.5 text-[13px] font-medium whitespace-nowrap ${BADGES[TONES[status] ?? "good"]}`}
    >
      {children}
    </span>
  );
}

export function Loading() {
  return (
    <p className="flex items-center gap-2 py-8 text-muted" role="status">
      <Loader2 className="size-4 animate-spin" aria-hidden /> Loading
    </p>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="py-10 text-center">
      <p className="font-medium">{title}</p>
      {children && <div className="mx-auto mt-1 max-w-sm text-muted">{children}</div>}
    </div>
  );
}

/** The browser's own dialog, which already traps focus and closes on Escape. */
export function Dialog({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => ref.current?.showModal(), []);
  return (
    <dialog
      ref={ref}
      onClose={onClose}
      aria-labelledby={id}
      className="m-auto w-[min(28rem,calc(100vw-2rem))] rounded-2xl bg-white p-6 text-ink backdrop:bg-ink/50"
    >
      <div className="mb-4 flex items-start justify-between gap-4">
        <h2 id={id} className="text-xl">
          {title}
        </h2>
        <button
          type="button"
          aria-label="Close"
          onClick={onClose}
          className="-m-2 grid size-10 place-items-center rounded-full hover:bg-mist"
        >
          <X className="size-5" aria-hidden />
        </button>
      </div>
      {children}
    </dialog>
  );
}

export function Logo({ className = "" }: { className?: string }) {
  return (
    <span className={`flex items-center gap-2 font-display text-xl font-semibold ${className}`}>
      <svg viewBox="0 0 32 32" className="size-7" aria-hidden>
        <path d="M9 4v20h17" fill="none" stroke="currentColor" strokeWidth="5" />
        <circle cx="22" cy="10" r="5" className="fill-sun" />
      </svg>
      Ledgerly
    </span>
  );
}
