import type { Metadata } from "next";
import { Inter, Outfit } from "next/font/google";
import "./globals.css";

const body = Inter({ variable: "--font-body", subsets: ["latin"] });
const title = Outfit({ variable: "--font-title", subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: "Ledgerly", template: "%s · Ledgerly" },
  description: "A sandbox bank. No real money moves here.",
};

// The security policy has a new nonce for every request, so no page can be built ahead of time
export const dynamic = "force-dynamic";

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en-GB" className={`${body.variable} ${title.variable}`}>
      <body>{children}</body>
    </html>
  );
}
