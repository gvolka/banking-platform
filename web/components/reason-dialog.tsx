"use client";

import { api, reload } from "@/lib/api";
import { text, useForm } from "@/lib/form";
import { Button, Dialog, Field, Problem } from "./ui";

export type AdminAction = {
  title: string;
  explain: string;
  path: string;
  label: string;
  danger?: boolean;
};

/** Everything staff do needs a reason, which goes in the audit log next to their name. */
export function ReasonDialog({ action, onClose }: { action: AdminAction; onClose: () => void }) {
  const { busy, error, general, onSubmit } = useForm(async (form) => {
    await api(action.path, { body: { reason: text(form, "reason") } });
    await reload();
    onClose();
  });
  return (
    <Dialog title={action.title} onClose={onClose}>
      <form onSubmit={onSubmit} className="space-y-5">
        <Problem error={general} />
        <p className="text-muted">{action.explain}</p>
        <Field
          label="Reason"
          name="reason"
          hint="Goes in the audit log with your name"
          error={error?.field("reason")}
          autoComplete="off"
          required
        />
        <Button
          type="submit"
          look={action.danger ? "danger" : "primary"}
          busy={busy}
          className="w-full"
        >
          {action.label}
        </Button>
      </form>
    </Dialog>
  );
}
