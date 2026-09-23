"use client";

import type { LucideIcon } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { LogOut } from "./log-out";
import { Logo } from "./ui";

export type NavItem = { href: string; label: string; Icon: LucideIcon };

export function Shell({
  items,
  label,
  children,
}: {
  items: NavItem[];
  label?: string;
  children: ReactNode;
}) {
  const path = usePathname();
  const home = items[0].href;
  const isCurrent = (href: string) =>
    href === home ? path === home || path.startsWith("/accounts") : path.startsWith(href);
  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[15rem_minmax(0,1fr)]">
      <header className="bg-pine text-white lg:sticky lg:top-0 lg:flex lg:h-dvh lg:flex-col lg:p-5">
        <div className="flex items-center justify-between px-4 pt-3 lg:px-2 lg:pt-1">
          <Link href={home} className="rounded-lg">
            <Logo />
          </Link>
          <LogOut className="lg:hidden" />
        </div>
        {label && <p className="px-4 pt-1 text-sm text-white/70 lg:px-2">{label}</p>}
        <nav
          aria-label="Main"
          className="flex gap-1 overflow-x-auto px-2 py-2 lg:mt-8 lg:flex-col lg:px-0"
        >
          {items.map(({ href, label, Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={isCurrent(href) ? "page" : undefined}
              className="flex min-h-11 shrink-0 items-center gap-3 rounded-xl px-3 text-[15px] text-white/85 hover:bg-white/10 aria-[current=page]:bg-white aria-[current=page]:font-medium aria-[current=page]:text-pine"
            >
              <Icon className="size-5" aria-hidden />
              {label}
            </Link>
          ))}
        </nav>
        <LogOut className="mt-auto hidden px-3 text-left lg:block" />
      </header>
      <main className="mx-auto w-full max-w-5xl px-4 py-6 sm:px-8 sm:py-10">{children}</main>
    </div>
  );
}
