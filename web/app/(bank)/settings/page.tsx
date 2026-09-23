"use client";

import { Download } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { useState } from "react";
import {
  Badge,
  Button,
  Card,
  Dialog,
  Field,
  Loading,
  Notice,
  PageTitle,
  Problem,
} from "@/components/ui";
import { api, useApi } from "@/lib/api";
import { text, useForm } from "@/lib/form";
import type { User } from "@/lib/types";

export default function SettingsPage() {
  const me = useApi<User>("identity/me");
  if (me.error) return <Problem error={me.error} />;
  if (!me.data) return <Loading />;
  return (
    <>
      <PageTitle title="Security" />
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <TwoStep on={me.data.mfa_enabled} onChange={() => void me.mutate()} />
        <Password />
        <Card>
          <h2 className="mb-2 text-xl">Your data</h2>
          <p className="mb-5 text-muted">
            Everything we hold about you, your accounts and your payments, in one file.
          </p>
          <a
            href="/bff/identity/me/export"
            download
            className="inline-flex min-h-11 items-center gap-2 font-medium text-pine underline-offset-4 hover:underline"
          >
            <Download className="size-4" aria-hidden /> Download my data
          </a>
        </Card>
      </div>
    </>
  );
}

function TwoStep({ on, onChange }: { on: boolean; onChange: () => void }) {
  const [open, setOpen] = useState(false);
  return (
    <Card>
      <h2 className="mb-2 flex items-center gap-3 text-xl">
        Two-step login <Badge status={on ? "active" : "pending"}>{on ? "On" : "Off"}</Badge>
      </h2>
      <p className="mb-5 text-muted">
        A code from an app on your phone, on top of your password. You need it to send £500 or more.
      </p>
      <Button look={on ? "quiet" : "primary"} onClick={() => setOpen(true)}>
        {on ? "Turn off" : "Turn on"}
      </Button>
      {open &&
        (on ? (
          <TurnOff
            onClose={() => {
              setOpen(false);
              onChange();
            }}
          />
        ) : (
          <TurnOn
            onClose={() => {
              setOpen(false);
              onChange();
            }}
          />
        ))}
    </Card>
  );
}

type Enrolment = { secret: string; otpauth_url: string };

function TurnOn({ onClose }: { onClose: () => void }) {
  const [enrolment, setEnrolment] = useState<Enrolment | null>(null);
  const [backupCodes, setBackupCodes] = useState<string[] | null>(null);
  const start = useForm(async () => {
    setEnrolment(await api<Enrolment>("identity/me/mfa/enrol", { method: "POST" }));
  });
  const confirm = useForm(async (form) => {
    const body = { code: text(form, "code") };
    const answer = await api<{ backup_codes: string[] }>("identity/me/mfa/confirm", { body });
    setBackupCodes(answer.backup_codes);
  });

  if (backupCodes) {
    return (
      <Dialog title="Save your backup codes" onClose={onClose}>
        <p className="mb-4 text-muted">
          Each one works once, for when you don&apos;t have your phone. We won&apos;t show them
          again.
        </p>
        <ul className="mb-5 grid grid-cols-2 gap-2 rounded-xl bg-mist p-4 font-mono text-[15px]">
          {backupCodes.map((code) => (
            <li key={code}>{code}</li>
          ))}
        </ul>
        <Button className="w-full" onClick={onClose}>
          I&apos;ve saved them
        </Button>
      </Dialog>
    );
  }
  return (
    <Dialog title="Turn on two-step login" onClose={onClose}>
      {enrolment ? (
        <form onSubmit={confirm.onSubmit} className="space-y-5">
          <p className="text-muted">Scan this with an authenticator app, then type the code.</p>
          <QRCodeSVG value={enrolment.otpauth_url} size={176} className="mx-auto" />
          <p className="text-center text-sm text-muted">
            Or type this in:{" "}
            <span className="font-mono break-all text-ink">{enrolment.secret}</span>
          </p>
          <Problem error={confirm.error} />
          <Field
            label="Code"
            name="code"
            autoComplete="one-time-code"
            inputMode="numeric"
            required
            autoFocus
          />
          <Button type="submit" busy={confirm.busy} className="w-full">
            Turn on
          </Button>
        </form>
      ) : (
        <form onSubmit={start.onSubmit} className="space-y-5">
          <Problem error={start.error} />
          <p className="text-muted">
            You need an authenticator app, such as Google Authenticator or 1Password.
          </p>
          <Button type="submit" busy={start.busy} className="w-full">
            I have one
          </Button>
        </form>
      )}
    </Dialog>
  );
}

function TurnOff({ onClose }: { onClose: () => void }) {
  const { busy, error, onSubmit } = useForm(async (form) => {
    await api("identity/me/mfa/disable", {
      body: { password: String(form.get("password")), code: text(form, "code") },
    });
    onClose();
  });
  return (
    <Dialog title="Turn off two-step login" onClose={onClose}>
      <form onSubmit={onSubmit} className="space-y-5">
        <Problem error={error} />
        <Field
          label="Password"
          name="password"
          type="password"
          autoComplete="current-password"
          required
        />
        <Field label="Code" name="code" autoComplete="one-time-code" inputMode="numeric" required />
        <Button type="submit" look="danger" busy={busy} className="w-full">
          Turn off
        </Button>
      </form>
    </Dialog>
  );
}

function Password() {
  const [changed, setChanged] = useState(false);
  const { busy, error, general, onSubmit } = useForm(async (form) => {
    const body = {
      current_password: String(form.get("current")),
      new_password: String(form.get("new")),
    };
    await api("identity/auth/password/change", { body });
    setChanged(true);
  });
  return (
    <Card>
      <h2 className="mb-4 text-xl">Password</h2>
      {changed ? (
        <Notice tone="good">
          Changed. You&apos;ll need to log in again soon, on every device.
        </Notice>
      ) : (
        <form onSubmit={onSubmit} className="space-y-4">
          <Problem error={general} />
          <Field
            label="Current password"
            name="current"
            type="password"
            autoComplete="current-password"
            required
          />
          <Field
            label="New password"
            name="new"
            type="password"
            autoComplete="new-password"
            hint="At least 12 characters"
            error={error?.field("new_password")}
            required
          />
          <Button type="submit" look="quiet" busy={busy}>
            Change password
          </Button>
        </form>
      )}
    </Card>
  );
}
