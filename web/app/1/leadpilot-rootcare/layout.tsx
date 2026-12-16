import type { Metadata } from "next";
import Link from "next/link";
import { LEADPILOT, LEADPILOT_DASHBOARD, LEADPILOT_TRY } from "@/lib/routes";
import { PROFILE } from "@/lib/profile";

export const metadata: Metadata = {
  title: "LeadPilot for RootCare — AI lead assistant demo",
  description:
    "An AI assistant that turns hair-test sign-ups into consultations, orders and refills. Unofficial concept, not affiliated with Waidon.",
};

function Header() {
  const link = "rounded-md px-3 py-2 text-brand-800 hover:bg-brand-50";
  return (
    <header className="border-b border-brand-100 bg-white">
      <div className="bg-slate-900 text-[13px] text-slate-300">
        <div className="mx-auto max-w-6xl px-4 py-1.5">
          <Link href="/" className="hover:text-white">← {PROFILE.name} · Portfolio</Link>
          <span aria-hidden> / </span>
          <Link href="/projects" className="hover:text-white">Projects</Link>
          <span aria-hidden> / </span>
          <span className="text-white">01 · LeadPilot</span>
        </div>
      </div>
      <nav aria-label="Project" className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-3">
        <Link href={LEADPILOT} className="flex items-center gap-2 font-semibold text-brand-700">
          <span aria-hidden className="grid h-8 w-8 place-items-center rounded-full bg-brand-700 text-sm text-white">
            LP
          </span>
          LeadPilot <span className="font-normal text-slate-500">for RootCare</span>
        </Link>
        <div className="flex gap-1 text-[15px]">
          <Link href={LEADPILOT} className={link}>Overview</Link>
          <Link href={LEADPILOT_TRY} className={link}>Live demo</Link>
          <Link href={LEADPILOT_DASHBOARD} className={link}>Dashboard</Link>
        </div>
      </nav>
    </header>
  );
}

function Footer() {
  return (
    <footer className="mt-auto border-t border-brand-100 bg-brand-50">
      <p className="mx-auto max-w-6xl px-4 py-6 text-sm text-slate-600">
        RootCare is a fictional brand. Unofficial concept, not affiliated with Waidon. Portfolio project by{" "}
        <Link href="/" className="underline hover:text-brand-800">{PROFILE.name}</Link>.
      </p>
    </footer>
  );
}

export default function LeadPilotLayout({ children }: LayoutProps<"/1/leadpilot-rootcare">) {
  return (
    <div className="flex min-h-screen flex-col bg-white text-[#12343b]">
      <Header />
      <main id="main" className="flex-1">
        {children}
      </main>
      <Footer />
    </div>
  );
}
