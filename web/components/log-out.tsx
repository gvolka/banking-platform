"use client";

import { api } from "@/lib/api";

export function LogOut({ className = "" }: { className?: string }) {
  return (
    <button
      type="button"
      className={`min-h-11 text-[15px] font-medium underline-offset-4 hover:underline ${className}`}
      onClick={async () => {
        await api("session", { method: "DELETE" });
        // A full page load also clears whatever this tab still remembers
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination
        window.location.assign("/login");
      }}
    >
      Log out
    </button>
  );
}
