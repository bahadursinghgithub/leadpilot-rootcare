import Link from "next/link";
import { PROFILE } from "@/lib/profile";

function Header() {
  const link = "rounded-md px-3 py-2 text-slate-300 hover:bg-white/10 hover:text-white";
  return (
    <header className="sticky top-0 z-30 border-b border-white/10 bg-[#0b1220]/85 backdrop-blur">
      <nav aria-label="Main" className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-3">
        <Link href="/" className="flex items-center gap-2 font-semibold text-white">
          <span aria-hidden className="grid h-8 w-8 place-items-center rounded-lg bg-gradient-to-br from-teal-400 to-amber-400 text-sm font-bold text-[#0b1220]">
            BS
          </span>
          {PROFILE.name}
        </Link>
        <div className="flex flex-wrap gap-1 text-[15px]">
          <Link href="/projects" className={link}>Projects</Link>
          <Link href="/#work" className={link}>Client work</Link>
          <Link href="/#experience" className={link}>Experience</Link>
          <Link href="/#contact" className={link}>Contact</Link>
        </div>
      </nav>
    </header>
  );
}

function Footer() {
  return (
    <footer className="border-t border-white/10 bg-[#0b1220] text-sm text-slate-400">
      <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-8 md:flex-row md:justify-between">
        <p>© {PROFILE.name} · {PROFILE.title} · {PROFILE.location}</p>
        <p>
          Project 01 uses RootCare, a fictional brand. Unofficial concept, not affiliated with Waidon.
        </p>
      </div>
    </footer>
  );
}

export default function PortfolioLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-800">
      <Header />
      <main id="main" className="flex-1">
        {children}
      </main>
      <Footer />
    </div>
  );
}
