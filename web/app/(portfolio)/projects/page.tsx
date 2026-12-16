import type { Metadata } from "next";
import Link from "next/link";
import ProjectCard from "@/components/ProjectCard";
import { CASE_STUDIES, PROJECTS } from "@/lib/profile";

export const metadata: Metadata = { title: "Projects" };

export default function ProjectsPage() {
  return (
    <>
      <section className="bg-[#0b1220] text-white">
        <div className="mx-auto max-w-6xl px-4 py-14">
          <p className="text-sm font-semibold uppercase tracking-wider text-teal-300">Projects</p>
          <h1 className="mt-1 text-4xl font-bold">Work you can open and try</h1>
          <p className="mt-3 max-w-2xl text-slate-300">
            Each project has its own page with a live demo and the full code on GitHub.
          </p>
        </div>
      </section>
      <section aria-label="Project list" className="mx-auto max-w-6xl px-4 py-12">
        <div className="grid gap-6">
          {PROJECTS.map((p) => (
            <ProjectCard key={p.slug} project={p} />
          ))}
        </div>
        <div className="mt-10 rounded-2xl border border-dashed border-slate-300 bg-white p-6">
          <h2 className="text-lg font-semibold text-slate-900">Client analytics work</h2>
          <p className="mt-1 text-slate-600">
            {CASE_STUDIES.length} dashboards and studies for HR, pharma, retail and the Indian mining sector. The data is
            private, so they are described on the home page.{" "}
            <Link href="/#work" className="font-semibold text-teal-700 hover:underline">Read them →</Link>
          </p>
        </div>
      </section>
    </>
  );
}
