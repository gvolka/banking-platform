import { Logo } from "@/components/ui";

export default function AuthLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[1.1fr_1fr]">
      <aside className="relative hidden overflow-hidden bg-pine p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <Logo />
        <svg viewBox="0 0 520 420" className="absolute -right-16 bottom-0 w-[92%]" aria-hidden>
          <circle cx="372" cy="112" r="78" className="fill-sun" />
          <g className="fill-white/10">
            <rect x="40" y="250" width="92" height="170" rx="12" />
            <rect x="152" y="196" width="92" height="224" rx="12" />
            <rect x="264" y="228" width="92" height="192" rx="12" />
            <rect x="376" y="150" width="92" height="270" rx="12" />
          </g>
          <g className="fill-white/90">
            <rect x="40" y="330" width="92" height="90" rx="12" />
            <rect x="152" y="290" width="92" height="130" rx="12" />
            <rect x="264" y="306" width="92" height="114" rx="12" />
            <rect x="376" y="236" width="92" height="184" rx="12" />
          </g>
        </svg>
        <div className="relative -order-none mb-auto mt-16 max-w-md">
          <p className="font-display text-5xl leading-[1.05] font-semibold">
            Every penny, accounted for.
          </p>
          <p className="mt-4 text-lg text-white/80">
            A sandbox bank. The money is pretend and the bookkeeping is real.
          </p>
        </div>
      </aside>
      <main className="flex items-center justify-center bg-white px-5 py-12">
        <div className="w-full max-w-sm">
          <Logo className="mb-10 text-pine lg:hidden" />
          {children}
        </div>
      </main>
    </div>
  );
}
