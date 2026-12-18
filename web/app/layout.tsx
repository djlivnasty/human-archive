import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "The Human Archive",
  description:
    "Macro-scale AI archaeology over a 3.5M-token corpus of Mediterranean and Near Eastern antiquity.",
  openGraph: {
    title: "The Human Archive",
    description:
      "Long-context document intelligence on Mediterranean and Near Eastern antiquity, with a counterfactual control and a dual-model citation gate.",
    type: "website",
  },
};

const NAV = [
  { href: "/", label: "Overview" },
  { href: "/city", label: "The City" },
  { href: "/lab", label: "Lost Library Lab" },
  { href: "/workbench", label: "Workbench" },
  { href: "/hypotheses", label: "Hypotheses" },
  { href: "/discoveries", label: "Discoveries" },
  { href: "/coverage", label: "Coverage" },
];

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">
        <header className="border-b border-zinc-800/80">
          <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
            <Link
              href="/"
              className="text-sm font-semibold uppercase tracking-widest text-emerald-300"
            >
              The Human Archive
            </Link>
            <nav className="flex gap-6 text-sm text-zinc-400">
              {NAV.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  className="transition hover:text-zinc-100"
                >
                  {item.label}
                </Link>
              ))}
            </nav>
          </div>
        </header>
        <main className="mx-auto max-w-6xl px-6 py-10">{children}</main>
        <footer className="mx-auto max-w-6xl px-6 py-10 text-xs text-zinc-500">
          SubQ competition build · 3.5M-token archive · citations audited by
          Snap 1.3
        </footer>
      </body>
    </html>
  );
}
