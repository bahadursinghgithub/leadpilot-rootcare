import type { Metadata } from "next";
import { Geist } from "next/font/google";
import Link from "next/link";
import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "LeadPilot for RootCare — AI lead assistant demo",
  description:
    "An AI assistant that turns hair-test sign-ups into consultations, orders and refills. Unofficial concept, not affiliated with Waidon.",
};

const AUTHOR = process.env.NEXT_PUBLIC_AUTHOR_NAME || "";

function Header() {
  const link = "rounded-md px-3 py-2 text-brand-800 hover:bg-brand-50";
  return (
    <header className="border-b border-brand-100 bg-white">
      <nav aria-label="Main" className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-3">
        <Link href="/" className="flex items-center gap-2 font-semibold text-brand-700">
          <span aria-hidden className="grid h-8 w-8 place-items-center rounded-full bg-brand-700 text-sm text-white">
            LP
          </span>
          LeadPilot <span className="font-normal text-slate-500">for RootCare</span>
        </Link>
        <div className="flex gap-1 text-[15px]">
          <Link href="/" className={link}>Overview</Link>
          <Link href="/try" className={link}>Live demo</Link>
          <Link href="/dashboard" className={link}>Dashboard</Link>
        </div>
      </nav>
    </header>
  );
}

function Footer() {
  return (
    <footer className="mt-auto border-t border-brand-100 bg-brand-50">
      <p className="mx-auto max-w-6xl px-4 py-6 text-sm text-slate-600">
        RootCare is a fictional brand. Unofficial concept, not affiliated with Waidon. Portfolio project
        {AUTHOR ? ` by ${AUTHOR}` : ""}.
      </p>
    </footer>
  );
}

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${geistSans.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:bg-white focus:p-2">
          Skip to content
        </a>
        <Header />
        <main id="main" className="flex-1">
          {children}
        </main>
        <Footer />
      </body>
    </html>
  );
}
